"""Retrieval targets and ranked evidence contracts."""

from typing import Literal

from pydantic import Field

from .chunk import Chunk
from .common import CompanyId, Identifier, ReportingScope, StrictModel


class RetrievalTarget(StrictModel):
    target_id: Identifier
    query: str = Field(min_length=1)
    company_ids: list[CompanyId] = Field(default_factory=list)
    report_years: list[str] = Field(default_factory=list)
    metric_names: list[str] = Field(default_factory=list)
    reporting_scope: ReportingScope | None = None
    chunk_types: list[Literal["text", "table", "visual"]] = Field(default_factory=list)


class RetrievedEvidence(StrictModel):
    evidence_id: Identifier
    target_id: Identifier
    chunk: Chunk
    dense_rank: int | None = Field(default=None, ge=1)
    dense_score: float | None = None
    sparse_rank: int | None = Field(default=None, ge=1)
    sparse_score: float | None = None
    rrf_score: float = Field(ge=0)
    rerank_score: float | None = None
    retrieval_methods: list[Literal["dense", "bm25", "rrf", "reranker"]] = Field(
        default_factory=list
    )
