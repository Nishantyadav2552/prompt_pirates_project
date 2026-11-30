"""Unified, cache-aware annual-report preprocessing pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path

import pymupdf as fitz

from psycopg_pool import ConnectionPool

from src.schemas import (
    DocumentRecord,
    DocumentRecordInput,
    ExtractionSummary,
    ExtractionWarning,
    IngestionStatus,
    ParsedDocument,
)

from .cache import cache_paths, load_docling_cache, load_parsed_cache, save_docling_cache
from .docling_parser import DoclingParser
from .exporter import ArtifactManifest, export_parsed_document
from .loader import inspect_with_pymupdf, load_document
from .models import DoclingParseResult
from .persistence import persist_preprocessing_metadata
from .tables import process_tables
from .text import process_text
from .visuals import extract_visual_assets


@dataclass(frozen=True, slots=True)
class PreprocessingConfig:
    data_dir: Path = Path("data")
    page_numbers: tuple[int, ...] | None = None
    enable_docling: bool = True
    enable_ocr: bool = True
    use_cache: bool = True
    extract_visuals: bool = True
    persist_metadata: bool = False
    docling_config: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PreprocessingResult:
    document: ParsedDocument
    manifest: ArtifactManifest | None
    cache_hit: bool
    docling: DoclingParseResult


def preprocessing_fingerprint(
    config: PreprocessingConfig, parser: DoclingParser
) -> str:
    """Fingerprint every option/version that can change parsed JSON content."""

    payload = {
        "contract": "parsed-document-v1",
        "enable_docling": config.enable_docling,
        "enable_ocr": config.enable_ocr,
        "extract_visuals": config.extract_visuals,
        "page_numbers": config.page_numbers,
        "docling_config_hash": parser.config_hash,
        "docling_version": parser.parser_version(),
        "pymupdf_version": getattr(fitz, "VersionBind", "unknown"),
    }
    return sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def parse_document(
    path: Path,
    metadata: DocumentRecordInput,
    *,
    config: PreprocessingConfig | None = None,
    pool: ConnectionPool | None = None,
    docling_parser: DoclingParser | None = None,
) -> PreprocessingResult:
    """Preprocess a PDF exactly once per parser and return validated JSON data."""

    options = config or PreprocessingConfig()
    loaded = load_document(path, metadata)
    parser_config = {
        "model_cache_dir": options.data_dir / "cache" / "models" / "huggingface",
        **options.docling_config,
    }
    parser = docling_parser or DoclingParser(config=parser_config)
    parser_config_hash = preprocessing_fingerprint(options, parser)
    paths = cache_paths(options.data_dir, loaded, parser_config_hash)
    is_full_document = options.page_numbers is None

    if options.use_cache and is_full_document:
        cached = load_parsed_cache(paths.parsed_json, loaded, parser_config_hash)
        if cached is not None:
            if options.persist_metadata:
                if pool is None:
                    raise ValueError("persist_metadata requires an open PostgreSQL pool")
                persist_preprocessing_metadata(cached, pool)
            return PreprocessingResult(cached, None, True, _cached_docling_placeholder(cached))

    inspection = inspect_with_pymupdf(
        loaded,
        page_numbers=options.page_numbers,
        enable_ocr=options.enable_ocr,
    )

    docling = None
    if options.enable_docling and options.use_cache and is_full_document:
        docling = load_docling_cache(paths.docling_json, loaded.document_id, parser_config_hash)
    if docling is None:
        if options.enable_docling:
            docling = parser.parse(loaded, options.page_numbers)
            docling.parser_config_hash = parser_config_hash
            if options.use_cache and is_full_document:
                save_docling_cache(paths.docling_json, docling)
        else:
            docling = DoclingParseResult(
                document_id=loaded.document_id,
                document=None,
                exported=None,
                parser_version="disabled",
                parser_config_hash=parser_config_hash,
                success=False,
                error="Docling disabled by configuration",
            )

    sections, text_blocks, fallback_blocks, warnings = process_text(inspection)
    tables, table_warnings = process_tables(docling)
    section_ids = {section.section_id for section in sections}
    tables = [
        table if table.section_id is None or table.section_id in section_ids else table.model_copy(update={"section_id": None})
        for table in tables
    ]

    subset_name = None
    if options.page_numbers is not None:
        subset_name = "pages-" + "-".join(str(page) for page in options.page_numbers)
    output_dir = options.data_dir / "parsed" / loaded.document_id
    if subset_name:
        output_dir = output_dir / "subsets" / subset_name
    if options.extract_visuals:
        visual = extract_visual_assets(inspection, output_dir / "assets", docling)
    else:
        from .visuals import VisualExtractionResult

        visual = VisualExtractionResult()

    warnings.extend(
        ExtractionWarning(code="docling_warning", message=message, severity="warning")
        for message in docling.warnings
    )
    if not docling.success:
        warnings.append(
            ExtractionWarning(
                code="docling_unavailable",
                message=docling.error or "Docling parsing unavailable; PyMuPDF evidence retained",
                severity="warning",
            )
        )
    warnings.extend(
        ExtractionWarning(code="table_extraction_warning", message=message, severity="warning")
        for message in table_warnings
    )
    warnings.extend(
        ExtractionWarning(code="visual_extraction_warning", message=message, severity="warning")
        for message in visual.warnings
    )

    has_warnings = bool(warnings or fallback_blocks)
    parser_name = "docling+pymupdf" if docling.success else "pymupdf"
    parser_version = (
        f"docling:{docling.parser_version};pymupdf"
        if docling.success
        else "pymupdf"
    )
    document_record = DocumentRecord(
        **metadata.model_dump(),
        document_id=loaded.document_id,
        file_sha256=loaded.file_sha256,
        page_count=loaded.page_count,
        parser_name=parser_name,
        parser_version=parser_version,
        parser_config_hash=docling.parser_config_hash,
        ingestion_status=(
            IngestionStatus.COMPLETE_WITH_WARNINGS if has_warnings else IngestionStatus.COMPLETE
        ),
    )
    empty_pages = [page.pdf_page for page in inspection.pages if page.is_empty]
    scanned_pages = [page.pdf_page for page in inspection.pages if page.is_scanned]
    fallback_pages = sorted(
        {source.pdf_page for block in fallback_blocks for source in block.provenance}
    )
    parsed = ParsedDocument(
        document=document_record,
        sections=sections,
        text_blocks=text_blocks,
        tables=tables,
        kpis=visual.kpis,
        charts=visual.charts,
        figures=visual.figures,
        fallback_blocks=fallback_blocks,
        extraction_summary=ExtractionSummary(
            status="complete_with_warnings" if has_warnings else "complete",
            page_count=loaded.page_count,
            empty_pages=empty_pages,
            scanned_pages=scanned_pages,
            fallback_pages=fallback_pages,
            block_counts={
                "sections": len(sections),
                "text": len(text_blocks),
                "tables": len(tables),
                "kpis": len(visual.kpis),
                "charts": len(visual.charts),
                "figures": len(visual.figures),
                "fallback": len(fallback_blocks),
            },
        ),
        warnings=warnings,
    )
    manifest = export_parsed_document(
        parsed,
        output_dir,
        project_root=Path.cwd(),
        verify_assets=options.extract_visuals,
    )
    if options.persist_metadata:
        if pool is None:
            raise ValueError("persist_metadata requires an open PostgreSQL pool")
        persist_preprocessing_metadata(parsed, pool)
    return PreprocessingResult(parsed, manifest, False, docling)


def _cached_docling_placeholder(document: ParsedDocument) -> DoclingParseResult:
    return DoclingParseResult(
        document_id=document.document.document_id,
        document=None,
        exported=None,
        parser_version=document.document.parser_version,
        parser_config_hash=document.document.parser_config_hash,
        success="docling" in document.document.parser_name,
        warnings=["final ParsedDocument loaded from cache"],
    )
