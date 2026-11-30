"""Dense semantic retrieval over the persistent Stage 3 Chroma child index."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
import re
from typing import Any, Protocol

from src.indexing.embedder import BGEEmbedder
from src.schemas import RetrievalTarget

from .config import SearchHit


class ChromaCollection(Protocol):
    def query(self, **kwargs: Any) -> dict[str, Any]: ...


def _combine_where(clauses: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _in_or_equal(field: str, values: Sequence[str]) -> dict[str, Any] | None:
    unique = list(dict.fromkeys(str(value) for value in values))
    if not unique:
        return None
    return {field: unique[0]} if len(unique) == 1 else {field: {"$in": unique}}


def build_chroma_filter(
    target: RetrievalTarget,
    *,
    company_id: str | None = None,
    document_ids: Sequence[str] = (),
) -> dict[str, Any] | None:
    """Translate exact scalar target filters into Chroma's supported grammar."""

    clauses: list[dict[str, Any]] = []
    companies = [company_id] if company_id else [item.value for item in target.company_ids]
    for clause in (
        _in_or_equal("company_id", companies),
        _in_or_equal("report_year", target.report_years),
        _in_or_equal("document_id", document_ids),
        _in_or_equal("chunk_type", target.chunk_types),
    ):
        if clause:
            clauses.append(clause)
    if target.reporting_scope is not None:
        clauses.append({"reporting_scope": target.reporting_scope.value})
    return _combine_where(clauses)


def _period_matches(metadata: dict[str, Any], periods: Sequence[str]) -> bool:
    if not periods:
        return True
    expected = {str(value).casefold() for value in periods}
    values: set[str] = set()
    for key in ("financial_period", "financial_periods"):
        raw = metadata.get(key)
        if raw is not None:
            values.update(
                part.strip().casefold()
                for part in re.split(r"[|,]", str(raw))
                if part.strip()
            )
    if not values and metadata.get("report_year") is not None:
        values.add(str(metadata["report_year"]).casefold())
    return bool(expected & values)


class DenseRetriever:
    """Query Chroma with one long-lived query embedder and balanced companies."""

    def __init__(
        self,
        embedder: BGEEmbedder,
        *,
        persist_directory: str | Path = "data/indexes/chroma",
        collection_name: str = "annual_report_chunks",
        client: Any | None = None,
        collection: ChromaCollection | None = None,
        top_k: int = 20,
    ) -> None:
        if top_k < 1:
            raise ValueError("top_k must be positive")
        self.embedder = embedder
        self.persist_directory = Path(persist_directory)
        self.collection_name = collection_name
        self.top_k = top_k
        self._client = client
        self._collection = collection

    def _get_collection(self) -> ChromaCollection:
        if self._collection is None:
            if self._client is None:
                import chromadb

                self._client = chromadb.PersistentClient(path=str(self.persist_directory))
            self._collection = self._client.get_collection(name=self.collection_name)
        return self._collection

    def retrieve(
        self,
        target: RetrievalTarget,
        *,
        top_k: int | None = None,
        financial_periods: Sequence[str] = (),
        document_ids: Sequence[str] = (),
    ) -> list[SearchHit]:
        limit = top_k or self.top_k
        if limit < 1:
            raise ValueError("top_k must be positive")
        query_vector = self.embedder.encode([target.query])[0]
        companies: list[str | None] = (
            [item.value for item in target.company_ids] if target.company_ids else [None]
        )
        ranked_by_company = [
            self._query_one(
                query_vector,
                target,
                company_id=company,
                limit=limit,
                financial_periods=financial_periods,
                document_ids=document_ids,
            )
            for company in companies
        ]

        # Round-robin company lists before global truncation so a broad query
        # cannot consume every slot with one company's near-duplicate chunks.
        merged: list[tuple[str, float]] = []
        seen: set[str] = set()
        for position in range(max((len(items) for items in ranked_by_company), default=0)):
            for items in ranked_by_company:
                if position >= len(items):
                    continue
                chunk_id, score = items[position]
                if chunk_id not in seen:
                    seen.add(chunk_id)
                    merged.append((chunk_id, score))
                if len(merged) >= limit:
                    break
            if len(merged) >= limit:
                break
        return [
            SearchHit(chunk_id=chunk_id, score=score, rank=rank, method="dense")
            for rank, (chunk_id, score) in enumerate(merged, start=1)
        ]

    def _query_one(
        self,
        vector: Sequence[float],
        target: RetrievalTarget,
        *,
        company_id: str | None,
        limit: int,
        financial_periods: Sequence[str],
        document_ids: Sequence[str],
    ) -> list[tuple[str, float]]:
        kwargs: dict[str, Any] = {
            "query_embeddings": [list(vector)],
            "n_results": limit * 3 if financial_periods else limit,
            "include": ["distances", "metadatas"],
        }
        where = build_chroma_filter(
            target, company_id=company_id, document_ids=document_ids
        )
        if where:
            kwargs["where"] = where
        result = self._get_collection().query(**kwargs)
        ids = (result.get("ids") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        hits: list[tuple[str, float]] = []
        for index, chunk_id in enumerate(ids):
            metadata = metadatas[index] if index < len(metadatas) else {}
            if not _period_matches(metadata or {}, financial_periods):
                continue
            distance = float(distances[index]) if index < len(distances) else 1.0
            hits.append((str(chunk_id), 1.0 - distance))
            if len(hits) >= limit:
                break
        return hits
