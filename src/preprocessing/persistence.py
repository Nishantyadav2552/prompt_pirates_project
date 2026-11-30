"""Optional persistence of validated preprocessing metadata."""

from __future__ import annotations

from typing import Any

from psycopg.errors import UniqueViolation
from psycopg_pool import ConnectionPool

from src.database.repositories import DocumentRepository, TableRepository, VisualAssetRepository
from src.schemas import ParsedDocument


def persist_preprocessing_metadata(document: ParsedDocument, pool: ConnectionPool) -> None:
    """Persist authoritative document/table/visual metadata after JSON validation."""

    documents = DocumentRepository(pool)
    if documents.get(document.document.document_id) is None:
        try:
            documents.create(document.document)
        except UniqueViolation:
            # A matching file hash may already be registered under a stable ID.
            raise

    tables = TableRepository(pool)
    for table in document.tables:
        tables.create(document.document.document_id, table)

    visuals = VisualAssetRepository(pool)
    for asset_type, items in (("chart", document.charts), ("figure", document.figures)):
        for item in items:
            dumped = item.model_dump(mode="json")
            asset_id = dumped.pop("chart_id", None) or dumped.pop("figure_id")
            visuals.create(
                {
                    "asset_id": asset_id,
                    "document_id": document.document.document_id,
                    "section_id": dumped.pop("section_id", None),
                    "asset_type": asset_type,
                    "title": dumped.pop("title", None),
                    "caption": dumped.pop("caption", None),
                    "available_labels": dumped.pop("available_labels", []),
                    "asset_path": dumped.pop("asset_path"),
                    "asset_sha256": dumped.pop("asset_sha256"),
                    "interpretation_status": dumped.pop("interpretation_status"),
                    "provenance": dumped.pop("provenance"),
                    "metadata": dumped,
                }
            )
