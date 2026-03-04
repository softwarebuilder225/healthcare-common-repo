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
TEXT_CHUNK_SIZE    = 25_000   # chars per chunk
TEXT_CHUNK_OVERLAP = 500      # overlap between consecutive chunks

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

        # Prefer breaking at a paragraph boundary near the chunk end
        split_pos = text.rfind('\n\n', start, end)
        if split_pos == -1 or split_pos <= start:
            split_pos = text.rfind('\n', start, end)
        if split_pos == -1 or split_pos <= start:
            split_pos = end  # hard cut

        chunks.append(text[start:split_pos].strip())
        start = max(split_pos - overlap, start + 1)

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
    if ext in DOCX_TYPES:   return process_docx_file(file_bytes, filename)
    if ext in PDF_TYPES:    return process_pdf_file(file_bytes, filename)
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
