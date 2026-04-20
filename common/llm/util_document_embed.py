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
import concurrent.futures
import io
import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple

from common.llm.util_bedrock_embed import BedrockEmbedder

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


def process_docx_file(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """
    Extract paragraph text (chunked) + one image embedding per embedded image.
    """
    from docx import Document
    from PIL import Image as PILImage

    doc   = Document(io.BytesIO(file_bytes))
    text  = '\n'.join(p.text for p in doc.paragraphs if p.text.strip())
    items = text_to_embedding_items(text) if text.strip() else []

    img_idx = 0
    for rel in doc.part.rels.values():
        if "image" in rel.reltype:
            try:
                img = PILImage.open(io.BytesIO(rel.target_part.blob)).convert('RGB')
                buf = io.BytesIO()
                img.save(buf, format='PNG')
                label = f"[Image {img_idx + 1} from {filename}]"
                items.append(EmbeddingItem('embedded_image', label, buf.getvalue(), 'png', img_idx))
                img_idx += 1
            except Exception as e:
                logger.warning(f"Skipping unreadable embedded image {img_idx} in {filename}: {e}")

    return text, items


def process_pdf_file(file_bytes: bytes, filename: str) -> Tuple[str, List[EmbeddingItem]]:
    """
    Extract and chunk all text-bearing pages; render image-only pages as PNG.
    Image-only = page with fewer than IMAGE_PAGE_TEXT_THRESHOLD characters.
    """
    import fitz  # PyMuPDF

    doc         = fitz.open(stream=file_bytes, filetype='pdf')
    total_pages = len(doc)
    items: List[EmbeddingItem] = []

    full_text_parts: List[str] = []
    image_only_pages: List[Tuple[int, object]] = []

    for page_num, page in enumerate(doc):
        page_text = page.get_text().strip()
        if len(page_text) >= IMAGE_PAGE_TEXT_THRESHOLD:
            full_text_parts.append(page_text)
        else:
            image_only_pages.append((page_num, page))

    full_text = '\n\n'.join(full_text_parts)
    if full_text.strip():
        items.extend(text_to_embedding_items(full_text))

    for page_num, page in image_only_pages:
        mat       = fitz.Matrix(150 / 72, 150 / 72)  # 150 DPI
        pix       = page.get_pixmap(matrix=mat, alpha=False)
        png_bytes = pix.tobytes('png')
        label     = f"[Image-only page {page_num + 1}/{total_pages} of {filename}]"
        items.append(EmbeddingItem('page_image', label, png_bytes, 'png', page_num))

    doc.close()
    return full_text, items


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

import re

_BASE64_IMG_RE = re.compile(
    r'!\[([^\]]*)\]\(data:image/[^;]+;base64,([A-Za-z0-9+/=\n]+)\)',
    re.DOTALL,
)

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


def describe_image_bedrock(png_bytes: bytes, section_path: List[str]) -> str:
    """
    Call Bedrock Nova Lite with the PNG image and return a structured description
    capturing all numerical values, axis labels, legends, and tabular data.
    Falls back to a placeholder string on any error.
    """
    import base64
    import json
    import boto3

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
        "inferenceConfig": {"maxTokens": 1024, "temperature": 0},
    }

    try:
        client   = boto3.client("bedrock-runtime", region_name="us-east-1")
        response = client.invoke_model(
            modelId     = "amazon.nova-lite-v1:0",
            contentType = "application/json",
            accept      = "application/json",
            body        = json.dumps(body),
        )
        resp_body = json.loads(response["body"].read())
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
    Parse a PDF or DOCX with docling using EMBEDDED ImageRefMode.

    Pipeline:
      1. docling DocumentConverter → export_to_markdown(ImageRefMode.EMBEDDED)
         — figures appear inline as base64 data URIs in their natural reading position
      2. split_by_headings() → [(section_path, body), ...]
      3. For each section: regex-find base64 images → describe_image_bedrock() → replace inline
      4. chunk_text() if section body > TEXT_CHUNK_SIZE chars
      5. Wrap each chunk in EmbeddingItem with chunk_metadata carrying section_path

    Returns (extracted_plain_text, [EmbeddingItem, ...]).
    txt/html/image files are NOT routed here — use the dedicated processors.
    """
    import base64
    import os
    import tempfile
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.datamodel.base_models import InputFormat
    from docling_core.types.doc import ImageRefMode

    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'pdf'

    pdf_opts = PdfPipelineOptions()
    pdf_opts.generate_picture_images = True
    pdf_opts.images_scale             = 2.0

    with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        converter   = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_opts)}
        )
        conv_result = converter.convert(tmp_path)
    finally:
        os.unlink(tmp_path)

    doc      = conv_result.document
    markdown = doc.export_to_markdown(image_mode=ImageRefMode.EMBEDDED)

    sections      = _merge_short_sections(split_by_headings(markdown))
    items: List[EmbeddingItem] = []
    image_counter = [0]  # mutable counter shared across section closures

    for section_path, body in sections:
        replaced = [0]

        def _replace_one(match: re.Match, _path=section_path, _replaced=replaced) -> str:
            caption  = match.group(1).strip()
            b64_data = match.group(2).replace("\n", "")
            try:
                png_bytes = base64.b64decode(b64_data)
            except Exception as e:
                return f"[Figure: {caption} — could not decode image: {e}]"
            description = describe_image_bedrock(png_bytes, _path)
            image_counter[0] += 1
            _replaced[0] += 1
            label = f"[Figure: {caption}]" if caption else "[Figure]"
            return f"{label}\n{description}"

        processed_body = _BASE64_IMG_RE.sub(_replace_one, body)

        prefix    = f"[Section: {' > '.join(section_path)}]\n\n" if section_path else ""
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

    # Strip base64 blobs so dh.content stays human-readable
    plain_text = _BASE64_IMG_RE.sub('', markdown)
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
    embedder: BedrockEmbedder,
    max_workers: int = EMBED_WORKERS,
) -> List[List[float]]:
    """
    Compute embeddings for all items in parallel using a thread pool.

    Text items → BedrockEmbedder.get_text_embedding()
    Image items → BedrockEmbedder.get_image_embedding()

    Returns a list of embedding vectors in the same order as `items`.
    """
    loop = asyncio.get_event_loop()

    def _embed_one(item: EmbeddingItem) -> List[float]:
        if item.image_bytes:
            return embedder.get_image_embedding(item.image_bytes, item.image_format)
        return embedder.get_text_embedding(item.text_content)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [loop.run_in_executor(pool, _embed_one, item) for item in items]
        return await asyncio.gather(*futures)
