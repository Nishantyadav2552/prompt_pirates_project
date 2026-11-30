"""Internal preprocessing exchange types shared by specialized processors."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

from src.schemas import BoundingBox, DocumentRecordInput


def stable_id(prefix: str, *parts: object) -> str:
    """Build deterministic, compact IDs from stable source coordinates."""

    digest = sha256("\x1f".join(str(part) for part in parts).encode("utf-8")).hexdigest()[:20]
    return f"{prefix}-{digest}"


@dataclass(slots=True)
class LoadedDocument:
    path: Path
    metadata: DocumentRecordInput
    document_id: str
    file_sha256: str
    page_count: int
    pdf_metadata: dict[str, str] = field(default_factory=dict)
    printed_page_labels: dict[int, str] = field(default_factory=dict)


@dataclass(slots=True)
class RawTextBlock:
    block_id: str
    pdf_page: int
    reading_order: int
    original_text: str
    bbox: BoundingBox | None
    block_type: str = "paragraph"
    section_path: list[str] = field(default_factory=list)
    printed_page: str | None = None
    font_size: float | None = None
    font_flags: int | None = None
    extraction_method: str = "pymupdf"


@dataclass(slots=True)
class PageInspection:
    pdf_page: int
    printed_page: str | None
    width: float
    height: float
    text_blocks: list[RawTextBlock] = field(default_factory=list)
    image_count: int = 0
    drawing_count: int = 0
    is_empty: bool = False
    is_scanned: bool = False
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PDFInspection:
    document: LoadedDocument
    pages: list[PageInspection]
    text_blocks: list[RawTextBlock]
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DoclingParseResult:
    """The one Docling conversion shared by all downstream processors."""

    document_id: str
    document: Any | None
    exported: dict[str, Any] | None
    parser_version: str
    parser_config_hash: str
    success: bool
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(slots=True)
class VisualCandidate:
    candidate_id: str
    pdf_page: int
    bbox: BoundingBox
    candidate_type: str
    caption: str | None = None
    context: str | None = None
    labels: list[str] = field(default_factory=list)
    section_id: str | None = None
