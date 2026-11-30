"""Generic text cleaning, heading detection, and section hierarchy."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from statistics import median

from src.schemas import (
    ExtractionWarning,
    FallbackBlock,
    Provenance,
    Section,
    TextBlock,
)

from .models import PDFInspection, RawTextBlock, stable_id


_HYPHENATED_LINE_BREAK = re.compile(r"(?<=\w)-\s*\n\s*(?=\w)")
_WHITESPACE = re.compile(r"[ \t\f\v]+")
_BLANK_LINES = re.compile(r"\n{3,}")


def clean_text(value: str) -> str:
    """Normalize layout artifacts while preserving financial evidence."""

    normalized = unicodedata.normalize("NFKC", value).replace("\r\n", "\n").replace("\r", "\n")
    normalized = _HYPHENATED_LINE_BREAK.sub("", normalized)
    lines = [_WHITESPACE.sub(" ", line).strip() for line in normalized.split("\n")]
    return _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


def _repeated_margin_text(inspection: PDFInspection) -> set[str]:
    """Find short strings repeated on most inspected pages as headers/footers."""

    page_count = len(inspection.pages)
    if page_count < 3:
        return set()
    occurrences: Counter[str] = Counter()
    for page in inspection.pages:
        candidates: set[str] = set()
        for block in page.text_blocks:
            if block.bbox is None or len(block.original_text) > 160:
                continue
            near_margin = block.bbox.y0 <= page.height * 0.08 or block.bbox.y1 >= page.height * 0.92
            if near_margin:
                candidates.add(clean_text(block.original_text))
        occurrences.update(item for item in candidates if item)
    threshold = max(3, round(page_count * 0.6))
    return {text for text, count in occurrences.items() if count >= threshold}


def _is_heading(block: RawTextBlock, body_font_size: float) -> bool:
    text = clean_text(block.original_text)
    if not text or len(text) > 180 or "\n" in text and len(text.splitlines()) > 2:
        return False
    word_count = len(text.split())
    alpha_count = sum(character.isalpha() for character in text)
    font_heading = (
        block.font_size is not None
        and block.font_size >= body_font_size * 1.18
        and word_count <= 24
        and alpha_count >= 2
    )
    uppercase_heading = (
        2 <= word_count <= 12
        and alpha_count >= 3
        and text.upper() == text
        and not text.endswith((".", ";"))
    )
    numbered_heading = (
        2 <= word_count <= 18
        and bool(re.match(r"^(?:\d+(?:\.\d+)*|[IVXLC]+)[.)]?\s+\S", text))
        and not text.endswith((".", ";"))
    )
    bold_heading = (
        bool(block.font_flags and block.font_flags & 16)
        and block.font_size is not None
        and block.font_size >= body_font_size * 1.05
        and 2 <= word_count <= 12
        and alpha_count >= 3
        and not text.endswith((".", ";"))
    )
    return font_heading or uppercase_heading or numbered_heading or bold_heading


def _heading_level(font_size: float | None, heading_sizes: list[float]) -> int:
    if font_size is None or not heading_sizes:
        return 1
    distinct = sorted({round(size, 1) for size in heading_sizes}, reverse=True)
    return min(distinct.index(round(font_size, 1)) + 1 if round(font_size, 1) in distinct else 1, 6)


def _provenance(inspection: PDFInspection, block: RawTextBlock) -> Provenance:
    return Provenance(
        document_id=inspection.document.document_id,
        pdf_page=block.pdf_page,
        printed_page=block.printed_page,
        section_path=block.section_path,
        block_id=block.block_id,
        bbox=block.bbox,
        source_excerpt=block.original_text,
    )


def process_text(
    inspection: PDFInspection,
) -> tuple[list[Section], list[TextBlock], list[FallbackBlock], list[ExtractionWarning]]:
    """Convert inspected blocks into validated text and hierarchy contracts."""

    repeated = _repeated_margin_text(inspection)
    font_sizes = [block.font_size for block in inspection.text_blocks if block.font_size]
    body_font_size = median(font_sizes) if font_sizes else 10.0
    heading_blocks = [block for block in inspection.text_blocks if _is_heading(block, body_font_size)]
    heading_sizes = [block.font_size for block in heading_blocks if block.font_size]

    sections: list[Section] = []
    text_blocks: list[TextBlock] = []
    fallbacks: list[FallbackBlock] = []
    warnings: list[ExtractionWarning] = []
    hierarchy: list[tuple[int, str, str]] = []

    for page in inspection.pages:
        if not page.text_blocks:
            block_id = stable_id("fallback", inspection.document.document_id, page.pdf_page)
            messages = page.warnings or ["page has no extractable text"]
            fallbacks.append(
                FallbackBlock(
                    block_id=block_id,
                    attempted_type="text",
                    extraction_method="pymupdf",
                    provenance=[
                        Provenance(
                            document_id=inspection.document.document_id,
                            pdf_page=page.pdf_page,
                            printed_page=page.printed_page,
                            block_id=block_id,
                        )
                    ],
                    warnings=messages,
                )
            )

        for block in page.text_blocks:
            cleaned = clean_text(block.original_text)
            if not cleaned:
                continue
            if cleaned in repeated:
                warnings.append(
                    ExtractionWarning(
                        code="repeated_margin_text_removed",
                        message="Repeated header/footer excluded from retrieval text",
                        severity="info",
                        pdf_page=block.pdf_page,
                        block_id=block.block_id,
                    )
                )
                continue

            is_heading = _is_heading(block, body_font_size)
            section_id: str | None = hierarchy[-1][1] if hierarchy else None
            block_type = "paragraph"
            if is_heading:
                block_type = "heading"
                level = _heading_level(block.font_size, heading_sizes)
                while hierarchy and hierarchy[-1][0] >= level:
                    hierarchy.pop()
                parent_section_id = hierarchy[-1][1] if hierarchy else None
                section_id = stable_id(
                    "section",
                    inspection.document.document_id,
                    block.pdf_page,
                    block.reading_order,
                    cleaned,
                )
                section_path = [item[2] for item in hierarchy] + [cleaned]
                block.section_path = section_path
                sections.append(
                    Section(
                        section_id=section_id,
                        parent_section_id=parent_section_id,
                        title=cleaned,
                        level=level,
                        reading_order=len(sections),
                        provenance=[_provenance(inspection, block)],
                    )
                )
                hierarchy.append((level, section_id, cleaned))
            else:
                block.section_path = [item[2] for item in hierarchy]
                stripped = cleaned.lstrip()
                if re.match(r"^(?:[-•▪◦]|\d+[.)])\s+", stripped):
                    block_type = "list"

            text_blocks.append(
                TextBlock(
                    block_id=block.block_id,
                    block_type=block_type,
                    section_id=section_id,
                    reading_order=len(text_blocks),
                    original_text=block.original_text,
                    cleaned_text=cleaned,
                    extraction_method=block.extraction_method,
                    provenance=[_provenance(inspection, block)],
                    warnings=[],
                )
            )

    for page in inspection.pages:
        for message in page.warnings:
            warnings.append(
                ExtractionWarning(
                    code="pymupdf_page_warning",
                    message=message,
                    severity="warning",
                    pdf_page=page.pdf_page,
                )
            )
    return sections, text_blocks, fallbacks, warnings
