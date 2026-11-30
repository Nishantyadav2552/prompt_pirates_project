"""Rank-based fusion for dense and BM25 child-chunk hits."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Iterable

from .config import SearchHit


@dataclass(frozen=True, slots=True)
class FusedHit:
    """One stable child ID with source ranks and its RRF score."""

    chunk_id: str
    rrf_score: float
    dense_rank: int | None = None
    dense_score: float | None = None
    sparse_rank: int | None = None
    sparse_score: float | None = None


def reciprocal_rank_fusion(
    dense_hits: Iterable[SearchHit],
    sparse_hits: Iterable[SearchHit],
    *,
    constant: int = 60,
) -> list[FusedHit]:
    """Fuse rankings by stable ID using ranks, never raw score addition."""

    if constant < 1:
        raise ValueError("RRF constant must be positive")

    dense = _best_by_id(dense_hits, expected="dense")
    sparse = _best_by_id(sparse_hits, expected="bm25")
    fused: list[FusedHit] = []
    for chunk_id in dense.keys() | sparse.keys():
        dense_hit = dense.get(chunk_id)
        sparse_hit = sparse.get(chunk_id)
        score = sum(
            1.0 / (constant + hit.rank)
            for hit in (dense_hit, sparse_hit)
            if hit is not None
        )
        fused.append(
            FusedHit(
                chunk_id=chunk_id,
                rrf_score=score,
                dense_rank=dense_hit.rank if dense_hit else None,
                dense_score=dense_hit.score if dense_hit else None,
                sparse_rank=sparse_hit.rank if sparse_hit else None,
                sparse_score=sparse_hit.score if sparse_hit else None,
            )
        )
    return sorted(
        fused,
        key=lambda hit: (
            -hit.rrf_score,
            min(rank for rank in (hit.dense_rank, hit.sparse_rank) if rank is not None),
            hit.chunk_id,
        ),
    )


def _best_by_id(hits: Iterable[SearchHit], *, expected: str) -> dict[str, SearchHit]:
    result: dict[str, SearchHit] = {}
    for hit in hits:
        if hit.method != expected:
            raise ValueError(f"expected {expected} hits, received {hit.method}")
        if not isfinite(hit.score):
            raise ValueError("retrieval scores must be finite")
        current = result.get(hit.chunk_id)
        if current is None or hit.rank < current.rank:
            result[hit.chunk_id] = hit
    return result
