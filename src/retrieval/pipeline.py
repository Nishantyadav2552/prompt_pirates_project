"""Bounded hybrid retrieval with parent expansion and citation preservation."""

from collections import defaultdict
from collections.abc import Sequence
import re

from src.schemas import Chunk, RetrievalTarget, RetrievedEvidence

from .config import RetrievalConfig
from .context import PostgresContextStore
from .dense import DenseRetriever
from .fusion import FusedHit, reciprocal_rank_fusion
from .models import HybridRetrievalResult
from .reranker import CrossEncoderReranker, RerankedHit
from .sparse import BM25Index


class HybridRetriever:
    """Retrieve child evidence, rerank it, then expand bounded parent context."""

    def __init__(
        self,
        *,
        dense: DenseRetriever,
        sparse: BM25Index,
        reranker: CrossEncoderReranker,
        context: PostgresContextStore,
        config: RetrievalConfig | None = None,
    ) -> None:
        self.dense = dense
        self.sparse = sparse
        self.reranker = reranker
        self.context = context
        self.config = config or RetrievalConfig()

    def retrieve(
        self,
        target: RetrievalTarget,
        *,
        financial_periods: Sequence[str] = (),
        document_ids: Sequence[str] = (),
    ) -> HybridRetrievalResult:
        company_targets = target.company_ids or [None]
        fused_by_company: list[list[FusedHit]] = []
        for company_id in company_targets:
            scoped = target.model_copy(
                update={"company_ids": [company_id] if company_id is not None else []}
            )
            dense_hits = self.dense.retrieve(
                scoped,
                top_k=self.config.dense_top_k,
                financial_periods=financial_periods,
                document_ids=document_ids,
            )
            sparse_hits = self.sparse.search(
                scoped,
                top_k=self.config.sparse_top_k,
                financial_periods=financial_periods,
                document_ids=document_ids,
            )
            fused_by_company.append(
                reciprocal_rank_fusion(
                    dense_hits, sparse_hits, constant=self.config.rrf_constant
                )
            )

        candidates = _round_robin_fused(
            fused_by_company, self.config.rerank_candidates
        )
        chunks = self.context.children([item.chunk_id for item in candidates])
        chunks_by_id = {item.chunk_id: item for item in chunks}
        available = [item for item in candidates if item.chunk_id in chunks_by_id]
        reranked = self.reranker.rerank(
            target.query,
            available,
            {chunk_id: chunk.embedding_text for chunk_id, chunk in chunks_by_id.items()},
        )
        ordered = _balance_reranked(reranked.hits, chunks_by_id, target)
        selected = _deduplicate(ordered, chunks_by_id, self.config.final_evidence_count)
        evidence = [
            _to_evidence(target.target_id, item, chunks_by_id[item.fused.chunk_id])
            for item in selected
        ]
        parent_ids = list(dict.fromkeys(item.chunk.parent_id for item in evidence))
        parents = self.context.parents(parent_ids)
        return HybridRetrievalResult(
            target_id=target.target_id,
            evidence=evidence,
            parents=parents,
            reranker_used=reranked.used_cross_encoder,
            fallback_reason=reranked.fallback_reason,
        )


def _round_robin_fused(groups: Sequence[Sequence[FusedHit]], limit: int) -> list[FusedHit]:
    merged: list[FusedHit] = []
    seen: set[str] = set()
    for position in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if position < len(group) and group[position].chunk_id not in seen:
                seen.add(group[position].chunk_id)
                merged.append(group[position])
                if len(merged) >= limit:
                    return merged
    return merged


def _balance_reranked(
    hits: Sequence[RerankedHit],
    chunks: dict[str, Chunk],
    target: RetrievalTarget,
) -> list[RerankedHit]:
    if len(target.company_ids) <= 1:
        return list(hits)
    buckets: dict[str, list[RerankedHit]] = defaultdict(list)
    for hit in hits:
        chunk = chunks.get(hit.fused.chunk_id)
        if chunk is not None:
            buckets[chunk.company_id.value].append(hit)
    ordered: list[RerankedHit] = []
    company_order = [item.value for item in target.company_ids]
    for position in range(max((len(bucket) for bucket in buckets.values()), default=0)):
        for company_id in company_order:
            bucket = buckets.get(company_id, [])
            if position < len(bucket):
                ordered.append(bucket[position])
    return ordered


def _deduplicate(
    hits: Sequence[RerankedHit], chunks: dict[str, Chunk], limit: int
) -> list[RerankedHit]:
    selected: list[RerankedHit] = []
    selected_tokens: list[tuple[Chunk, set[str]]] = []
    for hit in hits:
        chunk = chunks[hit.fused.chunk_id]
        tokens = set(re.findall(r"[a-z0-9]+", chunk.content.casefold()))
        overlap = any(
            chunk.parent_id == previous.parent_id
            and chunk.chunk_type != "table"
            and _jaccard(tokens, previous_tokens) >= 0.85
            for previous, previous_tokens in selected_tokens
        )
        if overlap:
            continue
        selected.append(hit)
        selected_tokens.append((chunk, tokens))
        if len(selected) >= limit:
            break
    return selected


def _jaccard(left: set[str], right: set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def _to_evidence(
    target_id: str, ranked: RerankedHit, chunk: Chunk
) -> RetrievedEvidence:
    fused = ranked.fused
    methods = []
    if fused.dense_rank is not None:
        methods.append("dense")
    if fused.sparse_rank is not None:
        methods.append("bm25")
    methods.append("rrf")
    if ranked.rerank_score is not None:
        methods.append("reranker")
    return RetrievedEvidence(
        evidence_id=f"evidence-{target_id}-{chunk.chunk_id}",
        target_id=target_id,
        chunk=chunk,
        dense_rank=fused.dense_rank,
        dense_score=fused.dense_score,
        sparse_rank=fused.sparse_rank,
        sparse_score=fused.sparse_score,
        rrf_score=fused.rrf_score,
        rerank_score=ranked.rerank_score,
        retrieval_methods=methods,
    )
