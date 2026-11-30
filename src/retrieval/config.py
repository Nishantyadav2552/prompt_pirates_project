"""Bounded configuration and common search-hit contract for Stage 4."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    dense_top_k: int = 20
    sparse_top_k: int = 20
    rrf_constant: int = 60
    rerank_candidates: int = 20
    final_evidence_count: int = 8

    def __post_init__(self) -> None:
        if self.dense_top_k < 1 or self.sparse_top_k < 1:
            raise ValueError("retrieval top-k values must be positive")
        if self.rrf_constant < 1:
            raise ValueError("rrf_constant must be positive")
        if not 15 <= self.rerank_candidates <= 20:
            raise ValueError("rerank_candidates must be between 15 and 20")
        if not 5 <= self.final_evidence_count <= 8:
            raise ValueError("final_evidence_count must be between 5 and 8")


@dataclass(frozen=True, slots=True)
class SearchHit:
    chunk_id: str
    score: float
    rank: int
    method: Literal["dense", "bm25"]

    def __post_init__(self) -> None:
        if not self.chunk_id:
            raise ValueError("chunk_id is required")
        if self.rank < 1:
            raise ValueError("rank must be positive")
