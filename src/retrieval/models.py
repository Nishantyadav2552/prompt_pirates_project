"""Structured hybrid retrieval output including bounded parent context."""

from pydantic import Field

from src.schemas import ParentChunk, RetrievedEvidence
from src.schemas.common import Identifier, StrictModel


class HybridRetrievalResult(StrictModel):
    target_id: Identifier
    evidence: list[RetrievedEvidence] = Field(default_factory=list)
    parents: list[ParentChunk] = Field(default_factory=list)
    reranker_used: bool = False
    fallback_reason: str | None = None
