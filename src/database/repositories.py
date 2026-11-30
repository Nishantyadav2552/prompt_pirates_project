"""Thin parameterized repositories for authoritative foundation storage."""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from src.schemas import (
    Chunk,
    DocumentRecord,
    FinancialFact,
    MetricDefinition,
    ParentChunk,
    ParsedTable,
)
from src.schemas.document import IngestionStatus
if TYPE_CHECKING:
    from src.financial.models import CandidateResolution


DOCUMENT_COLUMNS = """
document_id, company_id, company_name, report_title, report_year,
reporting_period_start, reporting_period_end, original_filename, source_url,
local_file_path, file_sha256, page_count, parser_name, parser_version,
parser_config_hash, ingestion_status
"""


class DocumentRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def create(self, document: DocumentRecord) -> DocumentRecord:
        values = document.model_dump(mode="json")
        with self.pool.connection() as conn:
            row = conn.execute(
                f"""INSERT INTO documents ({DOCUMENT_COLUMNS})
                VALUES (%(document_id)s, %(company_id)s, %(company_name)s, %(report_title)s,
                        %(report_year)s, %(reporting_period_start)s, %(reporting_period_end)s,
                        %(original_filename)s, %(source_url)s, %(local_file_path)s,
                        %(file_sha256)s, %(page_count)s, %(parser_name)s, %(parser_version)s,
                        %(parser_config_hash)s, %(ingestion_status)s)
                RETURNING {DOCUMENT_COLUMNS}""",
                values,
            ).fetchone()
        return DocumentRecord.model_validate(row)

    def get(self, document_id: str) -> DocumentRecord | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"SELECT {DOCUMENT_COLUMNS} FROM documents WHERE document_id = %s",
                (document_id,),
            ).fetchone()
        return DocumentRecord.model_validate(row) if row else None

    def list(self, company_id: str | None = None) -> list[DocumentRecord]:
        with self.pool.connection() as conn:
            if company_id:
                rows = conn.execute(
                    f"SELECT {DOCUMENT_COLUMNS} FROM documents WHERE company_id = %s ORDER BY report_year",
                    (company_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT {DOCUMENT_COLUMNS} FROM documents ORDER BY company_id, report_year"
                ).fetchall()
        return [DocumentRecord.model_validate(row) for row in rows]

    def update_status(self, document_id: str, status: IngestionStatus) -> bool:
        with self.pool.connection() as conn:
            result = conn.execute(
                """UPDATE documents SET ingestion_status = %s, updated_at = now()
                WHERE document_id = %s""",
                (status.value, document_id),
            )
        return result.rowcount == 1


class ChunkRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def insert_parents(self, parents: Sequence[ParentChunk]) -> None:
        rows = [
            (
                item.parent_id,
                item.document_id,
                item.parent_type,
                item.section_id,
                item.content,
                Jsonb(item.structured_content) if item.structured_content is not None else None,
                Jsonb([source.model_dump(mode="json") for source in item.provenance]),
            )
            for item in parents
        ]
        if not rows:
            return
        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(
                    """INSERT INTO parent_chunks
                    (parent_id, document_id, parent_type, section_id, content, structured_content, provenance)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (parent_id) DO UPDATE SET
                        document_id = EXCLUDED.document_id,
                        parent_type = EXCLUDED.parent_type,
                        section_id = EXCLUDED.section_id,
                        content = EXCLUDED.content,
                        structured_content = EXCLUDED.structured_content,
                        provenance = EXCLUDED.provenance""",
                    rows,
                )

    def insert_children(self, children: Sequence[Chunk]) -> None:
        rows = [
            (
                item.chunk_id,
                item.document_id,
                item.parent_id,
                item.company_id,
                item.company_name,
                item.report_year,
                item.chunk_type,
                item.section_id,
                item.section,
                item.content,
                item.embedding_text,
                item.page_start,
                item.page_end,
                item.table_id,
                item.reporting_scope,
                Jsonb([source.model_dump(mode="json") for source in item.provenance]),
                Jsonb(item.metadata),
            )
            for item in children
        ]
        if not rows:
            return
        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(
                    """INSERT INTO child_chunks
                    (chunk_id, document_id, parent_id, company_id, company_name, report_year,
                     chunk_type, section_id, section, content, embedding_text, page_start,
                     page_end, table_id, reporting_scope, provenance, metadata)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        document_id = EXCLUDED.document_id,
                        parent_id = EXCLUDED.parent_id,
                        company_id = EXCLUDED.company_id,
                        company_name = EXCLUDED.company_name,
                        report_year = EXCLUDED.report_year,
                        chunk_type = EXCLUDED.chunk_type,
                        section_id = EXCLUDED.section_id,
                        section = EXCLUDED.section,
                        content = EXCLUDED.content,
                        embedding_text = EXCLUDED.embedding_text,
                        page_start = EXCLUDED.page_start,
                        page_end = EXCLUDED.page_end,
                        table_id = EXCLUDED.table_id,
                        reporting_scope = EXCLUDED.reporting_scope,
                        provenance = EXCLUDED.provenance,
                        metadata = EXCLUDED.metadata""",
                    rows,
                )

    def delete_stale_for_document(
        self,
        document_id: str,
        parent_ids: Sequence[str],
        child_ids: Sequence[str],
    ) -> None:
        """Remove obsolete authoritative chunks before an idempotent rebuild."""

        with self.pool.connection() as conn:
            if child_ids:
                conn.execute(
                    """DELETE FROM child_chunks
                    WHERE document_id = %s AND NOT (chunk_id = ANY(%s))""",
                    (document_id, list(child_ids)),
                )
            else:
                conn.execute(
                    "DELETE FROM child_chunks WHERE document_id = %s",
                    (document_id,),
                )
            if parent_ids:
                conn.execute(
                    """DELETE FROM parent_chunks
                    WHERE document_id = %s AND NOT (parent_id = ANY(%s))""",
                    (document_id, list(parent_ids)),
                )
            else:
                conn.execute(
                    "DELETE FROM parent_chunks WHERE document_id = %s",
                    (document_id,),
                )

    def get_parent(self, parent_id: str) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT * FROM parent_chunks WHERE parent_id = %s", (parent_id,)
            ).fetchone()

    def get_child(self, chunk_id: str) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT * FROM child_chunks WHERE chunk_id = %s", (chunk_id,)
            ).fetchone()

    def get_children(self, chunk_ids: Sequence[str]) -> list[dict[str, Any]]:
        """Fetch authoritative child records while preserving requested order."""

        if not chunk_ids:
            return []
        with self.pool.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM child_chunks WHERE chunk_id = ANY(%s)",
                (list(chunk_ids),),
            ).fetchall()
        by_id = {row["chunk_id"]: row for row in rows}
        return [by_id[chunk_id] for chunk_id in chunk_ids if chunk_id in by_id]

    def get_parents(self, parent_ids: Sequence[str]) -> list[dict[str, Any]]:
        """Fetch bounded parent context while preserving requested order."""

        if not parent_ids:
            return []
        with self.pool.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM parent_chunks WHERE parent_id = ANY(%s)",
                (list(parent_ids),),
            ).fetchall()
        by_id = {row["parent_id"]: row for row in rows}
        return [by_id[parent_id] for parent_id in parent_ids if parent_id in by_id]

    def list_children(self) -> list[dict[str, Any]]:
        """Load the authoritative child corpus for derived BM25 construction."""

        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT * FROM child_chunks ORDER BY chunk_id"
            ).fetchall()


class TableRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def create(self, document_id: str, table: ParsedTable, parent_id: str | None = None) -> None:
        pages = [source.pdf_page for source in table.provenance]
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO report_tables
                (table_id, document_id, parent_id, title, caption, structured_table,
                 reporting_scope, page_start, page_end)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    table.table_id,
                    document_id,
                    parent_id,
                    table.title,
                    table.caption,
                    Jsonb(table.model_dump(mode="json")),
                    table.reporting_scope.value,
                    min(pages),
                    max(pages),
                ),
            )

    def list_by_document(self, document_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT * FROM report_tables WHERE document_id = %s ORDER BY page_start, table_id",
                (document_id,),
            ).fetchall()


class VisualAssetRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def create(self, asset: dict[str, Any]) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO visual_assets
                (asset_id, document_id, section_id, asset_type, title, caption,
                 available_labels, asset_path, asset_sha256, interpretation_status,
                 provenance, metadata)
                VALUES (%(asset_id)s, %(document_id)s, %(section_id)s, %(asset_type)s,
                        %(title)s, %(caption)s, %(available_labels)s, %(asset_path)s,
                        %(asset_sha256)s, %(interpretation_status)s, %(provenance)s, %(metadata)s)""",
                {
                    **asset,
                    "available_labels": Jsonb(asset.get("available_labels", [])),
                    "provenance": Jsonb(asset["provenance"]),
                    "metadata": Jsonb(asset.get("metadata", {})),
                },
            )

    def list_by_document(self, document_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT * FROM visual_assets WHERE document_id = %s ORDER BY asset_type, asset_id",
                (document_id,),
            ).fetchall()


class MetricRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def upsert_definition(self, metric: MetricDefinition) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO metric_definitions
                (metric_id, canonical_name, aliases, description, expected_currency,
                 expected_unit, expected_scale)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (metric_id) DO UPDATE SET
                    canonical_name = EXCLUDED.canonical_name,
                    aliases = EXCLUDED.aliases,
                    description = EXCLUDED.description,
                    expected_currency = EXCLUDED.expected_currency,
                    expected_unit = EXCLUDED.expected_unit,
                    expected_scale = EXCLUDED.expected_scale,
                    updated_at = now()""",
                (
                    metric.metric_id,
                    metric.canonical_name,
                    Jsonb(metric.aliases),
                    metric.description,
                    metric.expected_currency,
                    metric.expected_unit,
                    metric.expected_scale,
                ),
            )

    def insert_fact(self, fact: FinancialFact) -> None:
        data = fact.model_dump(mode="python")
        data["provenance"] = Jsonb(
            [source.model_dump(mode="json") for source in fact.provenance]
        )
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO financial_facts
                (fact_id, metric_id, document_id, company_id, source_chunk_id,
                 original_metric_label, original_value, normalized_value, currency,
                 unit, scale, financial_period, period_start, period_end, reporting_scope,
                 accounting_basis, adjustment_basis, extraction_method,
                 verification_status, provenance)
                VALUES (%(fact_id)s, %(metric_id)s, %(document_id)s, %(company_id)s,
                        %(source_chunk_id)s, %(original_metric_label)s, %(original_value)s,
                        %(normalized_value)s, %(currency)s, %(unit)s, %(scale)s,
                        %(financial_period)s, %(period_start)s, %(period_end)s,
                        %(reporting_scope)s, %(accounting_basis)s, %(adjustment_basis)s,
                        %(extraction_method)s, %(verification_status)s, %(provenance)s)
                ON CONFLICT (fact_id) DO UPDATE SET
                    metric_id = EXCLUDED.metric_id,
                    source_chunk_id = EXCLUDED.source_chunk_id,
                    original_metric_label = EXCLUDED.original_metric_label,
                    original_value = EXCLUDED.original_value,
                    normalized_value = EXCLUDED.normalized_value,
                    currency = EXCLUDED.currency,
                    unit = EXCLUDED.unit,
                    scale = EXCLUDED.scale,
                    financial_period = EXCLUDED.financial_period,
                    period_start = EXCLUDED.period_start,
                    period_end = EXCLUDED.period_end,
                    reporting_scope = EXCLUDED.reporting_scope,
                    accounting_basis = EXCLUDED.accounting_basis,
                    adjustment_basis = EXCLUDED.adjustment_basis,
                    extraction_method = EXCLUDED.extraction_method,
                    verification_status = EXCLUDED.verification_status,
                    provenance = EXCLUDED.provenance,
                    updated_at = now()""",
                data,
            )

    def upsert_candidate_resolution(
        self, resolution: "CandidateResolution", status: str
    ) -> None:
        candidate = resolution.candidate
        if status not in {"resolved", "unresolved", "rejected"}:
            raise ValueError("invalid candidate resolution status")
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO metric_candidates
                (candidate_id, document_id, company_id, metric_id, source_kind, source_id,
                 original_label, original_value, extraction_method, mapping_method,
                 resolution_status, confidence, reason, candidate, provenance)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (candidate_id) DO UPDATE SET
                    metric_id = EXCLUDED.metric_id,
                    extraction_method = EXCLUDED.extraction_method,
                    mapping_method = EXCLUDED.mapping_method,
                    resolution_status = EXCLUDED.resolution_status,
                    confidence = EXCLUDED.confidence,
                    reason = EXCLUDED.reason,
                    candidate = EXCLUDED.candidate,
                    provenance = EXCLUDED.provenance,
                    updated_at = now()""",
                (
                    candidate.candidate_id,
                    candidate.document_id,
                    candidate.company_id.value,
                    resolution.metric_id,
                    candidate.source_kind,
                    candidate.source_id,
                    candidate.original_label,
                    candidate.original_value,
                    candidate.extraction_method,
                    resolution.mapping_method,
                    status,
                    resolution.confidence,
                    resolution.reason,
                    Jsonb(candidate.model_dump(mode="json")),
                    Jsonb([item.model_dump(mode="json") for item in candidate.provenance]),
                ),
            )

    def lookup_many(
        self,
        *,
        company_ids: Sequence[str] = (),
        metric_ids: Sequence[str] = (),
        financial_periods: Sequence[str] = (),
        reporting_scope: str | None = None,
        adjustment_basis: str | None = None,
        verified_only: bool = True,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if company_ids:
            clauses.append("f.company_id = ANY(%s)")
            params.append(list(company_ids))
        if metric_ids:
            clauses.append("f.metric_id = ANY(%s)")
            params.append(list(metric_ids))
        if financial_periods:
            clauses.append("f.financial_period = ANY(%s)")
            params.append(list(financial_periods))
        if reporting_scope:
            clauses.append("f.reporting_scope = %s")
            params.append(reporting_scope)
        if adjustment_basis:
            clauses.append("f.adjustment_basis = %s")
            params.append(adjustment_basis)
        if verified_only:
            clauses.append("f.verification_status = 'verified'")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        query = """SELECT f.*, d.company_name, d.report_title, d.source_url
                   FROM financial_facts f
                   JOIN documents d ON d.document_id = f.document_id""" + where + " ORDER BY f.metric_id, f.financial_period, f.company_id, f.fact_id"
        with self.pool.connection() as conn:
            return conn.execute(query, params).fetchall()

    def lookup_facts(
        self,
        company_id: str,
        metric_id: str,
        financial_period: str | None = None,
        reporting_scope: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["company_id = %s", "metric_id = %s", "verification_status = 'verified'"]
        params: list[Any] = [company_id, metric_id]
        if financial_period:
            clauses.append("financial_period = %s")
            params.append(financial_period)
        if reporting_scope:
            clauses.append("reporting_scope = %s")
            params.append(reporting_scope)
        query = "SELECT * FROM financial_facts WHERE " + " AND ".join(clauses)
        with self.pool.connection() as conn:
            return conn.execute(query, params).fetchall()
