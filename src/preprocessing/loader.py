"""PyMuPDF document loading and single-pass page inspection."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Iterable

import pymupdf as fitz

from src.schemas import BoundingBox, DocumentRecordInput

from .models import (
    LoadedDocument,
    PDFInspection,
    PageInspection,
    RawTextBlock,
    stable_id,
)


class PDFLoadError(ValueError):
    """Raised when a source is not a usable PDF."""


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_document(path: Path, metadata: DocumentRecordInput) -> LoadedDocument:
    """Validate and register PDF metadata without retaining an open document.

    The file is opened once here for validation/page labels and once by the page
    inspector. Docling conversion is performed separately and exactly once by
    the shared Docling parser.
    """

    resolved = path.resolve()
    if not resolved.is_file():
        raise PDFLoadError(f"PDF does not exist: {path}")
    if resolved.suffix.lower() != ".pdf":
        raise PDFLoadError(f"expected a .pdf file: {path}")

    file_hash = _file_sha256(resolved)
    try:
        with fitz.open(resolved) as pdf:
            if not pdf.is_pdf:
                raise PDFLoadError(f"file is not a PDF: {path}")
            if pdf.needs_pass:
                raise PDFLoadError("encrypted PDF requires a password")
            if pdf.page_count <= 0:
                raise PDFLoadError("PDF contains no pages")
            labels: dict[int, str] = {}
            for index in range(pdf.page_count):
                label = pdf[index].get_label()
                if label:
                    labels[index + 1] = label
            pdf_metadata = {
                str(key): str(value)
                for key, value in (pdf.metadata or {}).items()
                if value is not None
            }
            page_count = pdf.page_count
    except PDFLoadError:
        raise
    except Exception as exc:
        raise PDFLoadError(f"unable to open PDF: {exc}") from exc

    document_id = stable_id(
        "doc",
        metadata.company_id.value,
        metadata.report_year,
        file_hash,
    )
    return LoadedDocument(
        path=resolved,
        metadata=metadata,
        document_id=document_id,
        file_sha256=file_hash,
        page_count=page_count,
        pdf_metadata=pdf_metadata,
        printed_page_labels=labels,
    )


def _bbox(value: Iterable[float] | None) -> BoundingBox | None:
    if value is None:
        return None
    coordinates = list(value)
    if len(coordinates) != 4:
        return None
    x0, y0, x1, y1 = (float(item) for item in coordinates)
    if x1 <= x0 or y1 <= y0:
        return None
    return BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)


def _extract_blocks(
    page: fitz.Page,
    document: LoadedDocument,
    pdf_page: int,
    *,
    textpage: fitz.TextPage | None = None,
    extraction_method: str = "pymupdf",
) -> list[RawTextBlock]:
    payload = page.get_text("dict", textpage=textpage, sort=True)
    result: list[RawTextBlock] = []
    reading_order = 0
    for block_index, block in enumerate(payload.get("blocks", [])):
        if block.get("type") != 0:
            continue
        lines: list[str] = []
        sizes: list[float] = []
        flags: list[int] = []
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            line_text = "".join(str(span.get("text", "")) for span in spans)
            if line_text:
                lines.append(line_text)
            sizes.extend(float(span.get("size", 0.0)) for span in spans if span.get("size"))
            flags.extend(int(span.get("flags", 0)) for span in spans)
        text = "\n".join(lines).strip()
        if not text:
            continue
        result.append(
            RawTextBlock(
                block_id=stable_id("text", document.document_id, pdf_page, block_index, text),
                pdf_page=pdf_page,
                printed_page=document.printed_page_labels.get(pdf_page),
                reading_order=reading_order,
                original_text=text,
                bbox=_bbox(block.get("bbox")),
                font_size=max(sizes) if sizes else None,
                font_flags=max(flags) if flags else None,
                extraction_method=extraction_method,
            )
        )
        reading_order += 1
    return result


def inspect_with_pymupdf(
    document: LoadedDocument,
    page_numbers: Iterable[int] | None = None,
    *,
    enable_ocr: bool = True,
) -> PDFInspection:
    """Inspect selected one-based pages in one PyMuPDF document pass.

    OCR is attempted only when ordinary text extraction is empty. Missing OCR
    support is recorded as a warning and does not abort other pages.
    """

    selected = list(page_numbers) if page_numbers is not None else list(range(1, document.page_count + 1))
    if len(selected) != len(set(selected)):
        raise ValueError("page_numbers must not contain duplicates")
    if any(page < 1 or page > document.page_count for page in selected):
        raise ValueError("page_numbers must use one-based physical PDF page numbers")

    pages: list[PageInspection] = []
    all_blocks: list[RawTextBlock] = []
    warnings: list[str] = []
    with fitz.open(document.path) as pdf:
        for pdf_page in selected:
            page = pdf[pdf_page - 1]
            page_warnings: list[str] = []
            blocks = _extract_blocks(page, document, pdf_page)
            native_text_found = bool(blocks)
            images = page.get_images(full=True)
            try:
                drawings = page.get_drawings()
            except Exception as exc:
                drawings = []
                page_warnings.append(f"drawing inspection failed: {exc}")

            if not native_text_found and enable_ocr:
                try:
                    ocr_page = page.get_textpage_ocr(dpi=150, full=True)
                    blocks = _extract_blocks(
                        page,
                        document,
                        pdf_page,
                        textpage=ocr_page,
                        extraction_method="ocr",
                    )
                    if blocks:
                        page_warnings.append("normal extraction empty; selective OCR used")
                except Exception as exc:
                    page_warnings.append(f"normal extraction empty; OCR unavailable: {exc}")

            is_scanned = not native_text_found and bool(images)
            is_empty = not blocks and not images and not drawings
            if is_empty:
                page_warnings.append("page contains no extractable text or visual content")
            elif not blocks:
                page_warnings.append("page contains visual content but no extractable text")

            inspection = PageInspection(
                pdf_page=pdf_page,
                printed_page=document.printed_page_labels.get(pdf_page),
                width=float(page.rect.width),
                height=float(page.rect.height),
                text_blocks=blocks,
                image_count=len(images),
                drawing_count=len(drawings),
                is_empty=is_empty,
                is_scanned=is_scanned,
                warnings=page_warnings,
            )
            pages.append(inspection)
            all_blocks.extend(blocks)
            warnings.extend(f"page {pdf_page}: {message}" for message in page_warnings)

    return PDFInspection(document=document, pages=pages, text_blocks=all_blocks, warnings=warnings)
