"""Metadata-filtered dense and BM25 retrieval with RRF ranking."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from rag.chunking import canonical_company
from rag.indexing import ChromaIndex, SentenceTransformerEmbedder
from rag.config import RAGSettings


@dataclass(frozen=True)
class RetrievalFilter:
    companies: tuple[str, ...] = ()
    fiscal_year: str | None = None
    report_id: str | None = None
    section: str | None = None
    content_types: tuple[str, ...] = ()


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    text: str
    metadata: dict[str, Any]
    rrf_score: float
    dense_similarity: float | None
    sparse_score: float

    @property
    def relevance(self) -> float:
        dense = self.dense_similarity or 0
        sparse = self.sparse_score / (self.sparse_score + 2) if self.sparse_score > 0 else 0
        return max(dense, sparse)


class HybridRetriever:
    def __init__(
        self,
        settings: RAGSettings,
        chunks: list[dict[str, Any]],
    ) -> None:
        try:
            from rank_bm25 import BM25Okapi
        except ImportError as exc:
            raise RuntimeError(
                "rank-bm25 is required for sparse retrieval. "
                "Install the project requirements first."
            ) from exc
        self.settings = settings
        self._chunks = chunks
        self._by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
        self._bm25 = BM25Okapi([_tokenize(chunk["text"]) for chunk in chunks])
        self._embedder = SentenceTransformerEmbedder(settings)
        self._vector_index = ChromaIndex(settings)
        if self._vector_index.count == 0:
            raise FileNotFoundError("The persistent vector index contains no chunks")

    def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
        filters: RetrievalFilter | None = None,
    ) -> list[RetrievedChunk]:
        if not query.strip():
            raise ValueError("query must not be empty")
        selected_filter = filters or RetrievalFilter()
        top_k = top_k or self.settings.retrieval_top_k
        candidates = [
            chunk for chunk in self._chunks if _matches(chunk["metadata"], selected_filter)
        ]
        if not candidates:
            return []
        allowed = {chunk["chunk_id"] for chunk in candidates}

        query_vector = self._embedder.encode_query(query)
        dense_hits = self._vector_index.query(
            query_vector,
            limit=self.settings.retrieval_candidate_k,
            where=_chroma_filter(selected_filter),
        )
        dense_hits = [
            hit for hit in dense_hits if hit["chunk_id"] in allowed
        ]

        sparse_scores = self._bm25.get_scores(_tokenize(query))
        sparse_order = sorted(
            (
                (index, float(score))
                for index, (chunk, score) in enumerate(zip(self._chunks, sparse_scores))
                if chunk["chunk_id"] in allowed
            ),
            key=lambda row: row[1],
            reverse=True,
        )[: self.settings.retrieval_candidate_k]
        sparse_hits = [
            (self._chunks[index]["chunk_id"], score)
            for index, score in sparse_order
            if score > 0
        ]

        dense_rank = {hit["chunk_id"]: rank for rank, hit in enumerate(dense_hits, 1)}
        dense_similarity = {
            hit["chunk_id"]: max(0.0, min(1.0, 1 - float(hit["distance"])))
            for hit in dense_hits
        }
        sparse_rank = {chunk_id: rank for rank, (chunk_id, _) in enumerate(sparse_hits, 1)}
        sparse_score = {chunk_id: score for chunk_id, score in sparse_hits}

        ranked_ids = set(dense_rank) | set(sparse_rank)
        results: list[RetrievedChunk] = []
        for chunk_id in ranked_ids:
            score = 0.0
            if chunk_id in dense_rank:
                score += 1 / (self.settings.rrf_k + dense_rank[chunk_id])
            if chunk_id in sparse_rank:
                score += 1 / (self.settings.rrf_k + sparse_rank[chunk_id])
            chunk = self._by_id[chunk_id]
            results.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    text=chunk["text"],
                    metadata=chunk["metadata"],
                    rrf_score=score,
                    dense_similarity=dense_similarity.get(chunk_id),
                    sparse_score=sparse_score.get(chunk_id, 0.0),
                )
            )
        results.sort(key=lambda hit: (-hit.rrf_score, hit.chunk_id))
        return results[:top_k]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def _matches(metadata: dict[str, Any], filters: RetrievalFilter) -> bool:
    if filters.companies:
        requested = {
            canonical_company(company) for company in filters.companies
        }
        if metadata.get("company_code") not in requested:
            return False
    if filters.fiscal_year and str(metadata.get("fiscal_year")) != filters.fiscal_year:
        return False
    if filters.report_id and metadata.get("report_id") != filters.report_id:
        return False
    if filters.section and metadata.get("section") != filters.section:
        return False
    return not filters.content_types or metadata.get("content_type") in filters.content_types


def _chroma_filter(filters: RetrievalFilter) -> dict[str, Any] | None:
    conditions: list[dict[str, Any]] = []
    if filters.companies:
        conditions.append(
            {"company_code": {"$in": sorted({canonical_company(c) for c in filters.companies})}}
        )
    for field in ("fiscal_year", "report_id", "section"):
        value = getattr(filters, field)
        if value is not None:
            conditions.append({field: {"$eq": value}})
    if filters.content_types:
        conditions.append({"content_type": {"$in": list(filters.content_types)}})
    if not conditions:
        return None
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]],
    *,
    k: int = 60,
) -> list[tuple[str, float]]:
    if k <= 0:
        raise ValueError("k must be positive")
    scores: dict[str, float] = {}
    for ranked_list in ranked_lists:
        for rank, item_id in enumerate(ranked_list, start=1):
            scores[item_id] = scores.get(item_id, 0.0) + 1 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
