"""
Document processing and parallel embedding utilities.

Provides file-type extractors and embedding helpers that can be reused by any
knowledge-base ingestion handler (data hub, research agent, etc.).

Supported file types:
    Text (.txt), HTML (.html/.htm), PDF (.pdf), Word (.docx/.doc),
    Images (.png, .jpg, .jpeg, .gif, .webp, .bmp, .tiff)

Embedding strategy:
    text / HTML / DOCX  → chunk text if > TEXT_CHUNK_SIZE chars
    PDF                 → chunk extracted text + image embedding for image-only pages
                          (image-only = page with < IMAGE_PAGE_TEXT_THRESHOLD chars)
    standalone image    → single image embedding
    embedded DOCX image → one image embedding per embedded image
"""

import asyncio
import base64
import boto3
import concurrent.futures
import io
import json
import logging
import re
import threading
from collections import defaultdict
from dataclasses import dataclass
from typing import List, Optional, Tuple

from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from botocore.exceptions import ClientError

from common.llm.util_bedrock_embed import BedrockEmbedderConfig

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# File-type sets
# ──────────────────────────────────────────────────────────────────────────────

TEXT_TYPES  = {'txt'}
HTML_TYPES  = {'html', 'htm'}
DOCX_TYPES  = {'docx', 'doc'}
PDF_TYPES   = {'pdf'}
IMAGE_TYPES = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'tiff', 'tif'}
SUPPORTED_TYPES = TEXT_TYPES | HTML_TYPES | DOCX_TYPES | PDF_TYPES | IMAGE_TYPES

# ──────────────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────────────

# PDF pages with fewer chars than this are treated as image-only
IMAGE_PAGE_TEXT_THRESHOLD = 50

# Text chunking — keep well under the Bedrock 30k-char limit
TEXT_CHUNK_SIZE    = 4_000    # ~1000 tokens — retrieval-quality chunks
TEXT_CHUNK_OVERLAP = 200      # ~50 tokens — enough to preserve sentence context
MIN_SECTION_CHARS  = 1200      # sections shorter than this are merged with the next

# Parallel Bedrock workers
EMBED_WORKERS = 10

# Module-level lazy-initialized client for image description (avoids per-call overhead)
_describe_client = None

# Shared process-level thread pool for Nova Lite vision calls — caps concurrent Bedrock
# calls process-wide regardless of how many documents are processed concurrently.
_DESCRIBE_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=EMBED_WORKERS)

# Shared process-level thread pool for embedding calls — same rationale as _DESCRIBE_POOL.
_EMBED_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=EMBED_WORKERS)

# Module-level cached docling converter.
# Constructed once per process so the heavy pipeline/model initialisation cost
# is paid exactly once regardless of how many documents are ingested.
# Set DOCLING_ARTIFACTS_PATH to point at pre-downloaded model artifacts baked
# into the Docker image (avoids HuggingFace hub network calls at runtime).
_docling_converter = None
_docling_converter_lock = threading.Lock()


def _get_docling_converter():
    """Return the process-wide DocumentConverter, initialising on first call."""
    global _docling_converter
    if _docling_converter is not None:
        return _docling_converter
    with _docling_converter_lock:
        if _docling_converter is not None:  # double-checked
            return _docling_converter
        import os
        from docling.document_converter import DocumentConverter, PdfFormatOption
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.datamodel.base_models import InputFormat

        pdf_opts = PdfPipelineOptions()
        pdf_opts.generate_picture_images = True
        pdf_opts.images_scale             = 2.0

        artifacts_path = os.environ.get("DOCLING_ARTIFACTS_PATH")
        if artifacts_path:
            pdf_opts.artifacts_path = artifacts_path
            logger.info("docling: using pre-cached artifacts at %s", artifacts_path)
        else:
            logger.info("docling: DOCLING_ARTIFACTS_PATH not set — models will be downloaded/cached by docling")

        _docling_converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_opts)}
        )
        return _docling_converter


def _get_describe_client():
    global _describe_client
    if _describe_client is None:
        _describe_client = boto3.client("bedrock-runtime", region_name="us-east-1")
    return _describe_client


# ──────────────────────────────────────────────────────────────────────────────
# EmbeddingItem
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class EmbeddingItem:
    """
    One unit to embed — either a text chunk or a rendered image.

    embedding_type values:
        'text_chunk'     – a chunk of extracted document text
        'page_image'     – a rendered PDF page (image-only page)
        'full_image'     – a standalone image file
        'embedded_image' – an image embedded inside a DOCX
    """
    embedding_type: str
    text_content:   str                    # text to embed, or descriptive label for images
    image_bytes:    Optional[bytes] = None # PNG bytes; None for text items
    image_format:   str             = 'png'
    chunk_index:    Optional[int]   = None
    chunk_metadata: Optional[dict]  = None # section provenance for docling chunks


# ──────────────────────────────────────────────────────────────────────────────
# Text chunking
# ──────────────────────────────────────────────────────────────────────────────

def chunk_text(
    text: str,
    chunk_size: int = TEXT_CHUNK_SIZE,
    overlap: int    = TEXT_CHUNK_OVERLAP,
) -> List[str]:
    """
    Split text into overlapping chunks, preferring paragraph breaks.
    Returns a single-element list when text fits in one chunk.
    """
    assert overlap < chunk_size, f"overlap ({overlap}) must be less than chunk_size ({chunk_size})"
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        if end >= len(text):
            chunks.append(text[start:])
            break

        # Prefer breaking at a paragraph boundary near the chunk end.
        # Require split_pos > start + overlap so the chunk is never tiny and
        # start always strictly advances (avoids the start+1 runaway loop).
        min_split = start + overlap + 1
        split_pos = text.rfind('\n\n', start, end)
        if split_pos < min_split:
            split_pos = text.rfind('\n', start, end)
        if split_pos < min_split:
            split_pos = end  # hard cut

        chunks.append(text[start:split_pos].strip())
        start = split_pos - overlap

    return [c for c in chunks if c.strip()]


def text_to_embedding_items(
    text: str,
    embedding_type: str = 'text_chunk',
) -> List[EmbeddingItem]:
    """
    Convert (possibly long) text into a list of EmbeddingItems.
    Single-chunk texts get chunk_index=None; multi-chunk texts are indexed 0,1,2…
    """
    chunks = chunk_text(text)
    if len(chunks) == 1:
        return [EmbeddingItem(embedding_type, chunks[0], chunk_index=None)]
    return [EmbeddingItem(embedding_type, chunk, chunk_index=i) for i, chunk in enumerate(chunks)]


# ──────────────────────────────────────────────────────────────────────────────
# File-type processors
# ──────────────────────────────────────────────────────────────────────────────

def process_text_file(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """Extract and chunk plain text."""
    text = file_bytes.decode('utf-8', errors='replace')
    return text, text_to_embedding_items(text)


def process_html_file(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """Strip HTML tags, then extract and chunk the visible text."""
    from html.parser import HTMLParser

    class _Stripper(HTMLParser):
        def __init__(self):
            super().__init__()
            self._parts: List[str] = []

        def handle_data(self, data: str):
            s = data.strip()
            if s:
                self._parts.append(s)

        def get_text(self) -> str:
            return ' '.join(self._parts)

    stripper = _Stripper()
    stripper.feed(file_bytes.decode('utf-8', errors='replace'))
    text = stripper.get_text()
    return text, text_to_embedding_items(text)


def process_image_file(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """Normalise image to PNG and return a single image EmbeddingItem."""
    from PIL import Image as PILImage

    img = PILImage.open(io.BytesIO(file_bytes)).convert('RGB')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    label = f"[Image: {filename}]"
    return label, [EmbeddingItem('full_image', label, buf.getvalue(), 'png')]


# ──────────────────────────────────────────────────────────────────────────────
# Docling multimodal processor (PDF + DOCX)
# ──────────────────────────────────────────────────────────────────────────────

_HEADING_RE = re.compile(r'^(#{1,6})\s+(.+)$', re.MULTILINE)


def split_by_headings(markdown: str) -> List[Tuple[List[str], str]]:
    """
    Split a markdown string into (section_path, body) tuples.
    section_path is the ancestor heading stack, e.g. ["3. Methods", "3.2 PK Analysis"].
    Returns [([], full_text)] for docs with no headings.
    """
    headings = [(m.start(), len(m.group(1)), m.group(2).strip())
                for m in _HEADING_RE.finditer(markdown)]

    if not headings:
        return [([], markdown.strip())]

    sections: List[Tuple[List[str], str]] = []
    stack: List[Tuple[int, str]] = []

    for i, (pos, level, heading_text) in enumerate(headings):
        stack = [(l, t) for l, t in stack if l < level]
        stack.append((level, heading_text))

        body_start = pos + len(_HEADING_RE.search(markdown[pos:]).group(0))
        body_end   = headings[i + 1][0] if i + 1 < len(headings) else len(markdown)
        body       = markdown[body_start:body_end].strip()

        if body:
            sections.append(([t for _, t in stack], body))

    if headings and headings[0][0] > 0:
        preamble = markdown[:headings[0][0]].strip()
        if preamble:
            sections.insert(0, ([], preamble))

    return sections


def _pil_to_png_bytes(pil_image) -> bytes:
    """Convert a PIL Image to PNG bytes for Bedrock."""
    buf = io.BytesIO()
    pil_image.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def describe_image_bedrock(png_bytes: bytes, section_path: List[str]) -> str:
    """
    Call Bedrock Nova Lite with the PNG image and return a structured description
    capturing all numerical values, axis labels, legends, and tabular data.
    Falls back to a placeholder string on any error.
    """
    @retry(
        wait=wait_exponential(min=1, max=30),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(ClientError),
        reraise=True,
    )
    def _invoke(body_json: str):
        client = _get_describe_client()
        response = client.invoke_model(
            modelId     = BedrockEmbedderConfig.IMAGE_DESCRIBE_MODEL_ID,
            contentType = "application/json",
            accept      = "application/json",
            body        = body_json,
        )
        return json.loads(response["body"].read())
    section_hint = " > ".join(section_path) if section_path else "unknown section"
    b64 = base64.b64encode(png_bytes).decode("utf-8")

    prompt = f"""You are extracting structured information from a figure in a clinical regulatory document.
Section context: {section_hint}

Analyse this figure carefully and respond with ALL of the following that apply:

1. FIGURE TYPE: State what kind of figure this is (bar chart, line graph, scatter plot, Kaplan-Meier curve, flowchart, table, diagram, etc.)

2. TITLE: The exact title or heading of the figure if visible.

3. AXES: For charts and graphs, state:
   - X-axis label and its units
   - Y-axis label and its units
   - The exact range and tick values on each axis

4. DATA VALUES: List every data point, bar height, or curve value you can read precisely.
   - For bar charts: each group name and its exact value
   - For line graphs: key inflection points and their coordinates
   - For Kaplan-Meier: survival probabilities at key time points
   - Include confidence intervals or error bars if shown

5. LEGEND: List all series, groups, or colours and what they represent.

6. TABLE REPRESENTATION: If the data could be expressed as a table, write it out in markdown table format with all values you can read.

7. KEY FINDINGS: Any p-values, statistical annotations, or highlighted results shown on the figure.

Be precise with numbers — do not round or approximate. If a value is not clearly readable, say so explicitly."""

    body = {
        "schemaVersion": "messages-v1",
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "image": {
                            "format": "png",
                            "source": {"bytes": b64},
                        }
                    },
                    {"text": prompt},
                ],
            }
        ],
        "inferenceConfig": {"maxTokens": 1024},
    }

    try:
        resp_body = _invoke(json.dumps(body))
        return resp_body["output"]["message"]["content"][0]["text"].strip()
    except Exception as e:
        logger.warning("describe_image_bedrock failed: %s", e)
        return f"[Figure — description unavailable: {e}]"


def _merge_short_sections(
    sections: List[Tuple[List[str], str]],
    min_chars: int = MIN_SECTION_CHARS,
) -> List[Tuple[List[str], str]]:
    """
    Merge consecutive short sections so tiny bullet lists don't become
    isolated retrieval chunks. A pending short section absorbs the next
    section's body (labelled inline) until the combined body reaches
    min_chars, then flushes. The first section's path is kept as the
    canonical section_path of the merged chunk.
    """
    merged: List[Tuple[List[str], str]] = []
    pending_path: Optional[List[str]] = None
    pending_body: Optional[str] = None

    for section_path, body in sections:
        if pending_body is not None:
            label = f"[Section: {' > '.join(section_path)}]\n\n" if section_path else ""
            combined = pending_body + "\n\n" + label + body
            if len(combined) < min_chars:
                pending_body = combined
            else:
                merged.append((pending_path, combined))
                pending_path = pending_body = None
        elif len(body) < min_chars:
            pending_path, pending_body = section_path, body
        else:
            merged.append((section_path, body))

    if pending_body is not None:
        merged.append((pending_path, pending_body))

    return merged


def process_with_docling(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """
    Parse a PDF or DOCX with docling.

    Pipeline:
      1. _get_docling_converter() — module-level cached converter (initialised once
         per process). Set DOCLING_ARTIFACTS_PATH to a directory containing pre-
         downloaded docling model artifacts so no HuggingFace network call is made
         at runtime (bake into Docker image during build).
      2. export_to_markdown(ImageRefMode.PLACEHOLDER) — figures appear as
         '<!-- picture -->' tokens; NO base64 blobs are ever serialised.
      3. Collect PictureItem objects from doc.iterate_items() in reading order.
         The N-th PictureItem matches the N-th placeholder token.
      4. Pass 1 — match placeholder tokens; store (PictureItem, doc) references
         only — no PNG bytes yet.
      5. Pass 2 — _describe_one() runs under _DESCRIBE_POOL; each worker
         calls get_image() + _pil_to_png_bytes() so only EMBED_WORKERS figures'
         bytes are live simultaneously.
      6. Pass 3 — splice descriptions back, chunk, build EmbeddingItems.

    Returns (extracted_plain_text, [EmbeddingItem, ...]).
    txt/html/image files are NOT routed here — use the dedicated processors.
    """
    import os
    import tempfile
    from docling_core.types.doc import ImageRefMode, PictureItem as _PictureItem

    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'pdf'

    with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        conv_result = _get_docling_converter().convert(tmp_path)
    finally:
        os.unlink(tmp_path)

    doc = conv_result.document

    # Export with PLACEHOLDER — each figure becomes a compact token; the base64
    # blob is never written into the Python string at all.  For a 100-page PDF
    # this keeps markdown at ~100 KB instead of ~100 MB.
    _PLACEHOLDER    = "<!-- picture -->"
    _PLACEHOLDER_RE = re.compile(re.escape(_PLACEHOLDER))
    markdown = doc.export_to_markdown(
        image_mode        = ImageRefMode.PLACEHOLDER,
        image_placeholder = _PLACEHOLDER,
    )

    # Collect PictureItems in reading order — same order the serialiser emits
    # placeholders — so index N here ⇔ N-th placeholder token in the markdown.
    picture_items: List[_PictureItem] = [
        item for item, _ in doc.iterate_items()
        if isinstance(item, _PictureItem)
    ]

    sections      = _merge_short_sections(split_by_headings(markdown))
    section_paths = [sp for sp, _ in sections]
    del markdown  # sections are independent string allocations; free the rest

    # ── Pass 1: pair each placeholder token with its PictureItem ─────────────────
    # Store only lightweight references — no PNG conversion here.
    # fig_tasks: (sec_idx, start, end, caption, pic_or_None, err_or_None)
    # PNG bytes are produced lazily inside _describe_one() so at most
    # EMBED_WORKERS figures are in memory as PNG simultaneously.
    fig_tasks: List[tuple] = []
    pic_idx = 0
    for sec_idx, (_, body) in enumerate(sections):
        for m in _PLACEHOLDER_RE.finditer(body):
            if pic_idx < len(picture_items):
                pic     = picture_items[pic_idx]
                caption = pic.caption_text(doc)
                fig_tasks.append((sec_idx, m.start(), m.end(), caption, pic, None))
                pic_idx += 1
            else:
                fig_tasks.append((sec_idx, m.start(), m.end(), "", None, "picture index out of range"))

    logger.info("[docling:%s] %d figure(s) to describe across %d section(s)",
                filename, len(fig_tasks), len(sections))

    # ── Pass 2: describe all figures concurrently ──────────────────────────────
    # PNG conversion happens inside the worker thread so only EMBED_WORKERS
    # figures' bytes are live simultaneously.
    def _describe_one(task: tuple) -> str:
        sec_idx, _, _, caption, pic, err = task
        if pic is None:
            label = f"[Figure: {caption}]" if caption else "[Figure]"
            return f"{label} — no image: {err}"
        pil_img = pic.get_image(doc)
        if pil_img is None:
            label = f"[Figure: {caption}]" if caption else "[Figure]"
            return f"{label} — no image data"
        try:
            png = _pil_to_png_bytes(pil_img)
        except Exception as e:
            label = f"[Figure: {caption}]" if caption else "[Figure]"
            return f"{label} — PNG conversion failed: {e}"
        return describe_image_bedrock(png, section_paths[sec_idx])

    descriptions: List[str] = []
    if fig_tasks:
        futs = [_DESCRIBE_POOL.submit(_describe_one, t) for t in fig_tasks]
        for fut in futs:
            try:
                descriptions.append(fut.result())
            except Exception as e:
                descriptions.append(f"[Figure \u2014 description unavailable: {e}]")

    # ── Pass 3: splice descriptions back, chunk, build EmbeddingItems ───────────
    per_sec: dict = defaultdict(list)
    for (sec_idx, start, end, caption, _, _), desc in zip(fig_tasks, descriptions):
        per_sec[sec_idx].append((start, end, caption, desc))

    items: List[EmbeddingItem] = []
    plain_text_parts: List[str] = []
    for sec_idx, (section_path, body) in enumerate(sections):
        if sec_idx in per_sec:
            parts, prev_end = [], 0
            for start, end, caption, desc in sorted(per_sec[sec_idx], key=lambda x: x[0]):
                parts.append(body[prev_end:start])
                label = f"[Figure: {caption}]" if caption else "[Figure]"
                parts.append(f"{label}\n{desc}")
                prev_end = end
            parts.append(body[prev_end:])
            processed_body = "".join(parts)
        else:
            processed_body = body

        prefix    = f"[Section: {' > '.join(section_path)}]\n\n" if section_path else ""
        plain_text_parts.append(prefix + processed_body)
        full_text = prefix + processed_body

        sub_chunks = chunk_text(full_text)
        for idx, sub in enumerate(sub_chunks):
            items.append(EmbeddingItem(
                embedding_type = "text_chunk",
                text_content   = sub,
                chunk_index    = idx if len(sub_chunks) > 1 else None,
                chunk_metadata = {
                    "element_type": "section",
                    "section_path": section_path,
                },
            ))

    plain_text = '\n\n'.join(plain_text_parts)
    return plain_text, items


def process_file(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """
    Dispatch to the correct processor based on the file's extension.
    Falls back to plain-text extraction for unknown extensions.

    Returns:
        (extracted_text, list[EmbeddingItem])
    """
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if ext in TEXT_TYPES:   return process_text_file(file_bytes, filename)
    if ext in HTML_TYPES:   return process_html_file(file_bytes, filename)
    if ext in DOCX_TYPES:   return process_with_docling(file_bytes, filename)
    if ext in PDF_TYPES:    return process_with_docling(file_bytes, filename)
    if ext in IMAGE_TYPES:  return process_image_file(file_bytes, filename)
    logger.warning(f"Unknown extension '{ext}' for {filename}; treating as plain text")
    return process_text_file(file_bytes, filename)


# ──────────────────────────────────────────────────────────────────────────────
# Parallel embedding
# ──────────────────────────────────────────────────────────────────────────────

async def embed_parallel(
    items: List[EmbeddingItem],
    embedder,
) -> List[List[float]]:
    """
    Compute embeddings for all items in parallel using the shared _EMBED_POOL.

    Text items  → embedder.get_text_embedding(text)
    Image items → embedder.get_image_embedding(bytes, format)

    embedder must implement both methods (CohereEmbedder satisfies this).
    Returns a list of embedding vectors in the same order as `items`.
    """
    loop = asyncio.get_event_loop()

    def _embed_one(item: EmbeddingItem) -> List[float]:
        if item.image_bytes:
            return embedder.get_image_embedding(item.image_bytes, item.image_format)
        return embedder.get_text_embedding(item.text_content)

    futures = [loop.run_in_executor(_EMBED_POOL, _embed_one, item) for item in items]
    return await asyncio.gather(*futures)
