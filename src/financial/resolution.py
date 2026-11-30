"""Alias, semantic, and targeted structured-LLM metric resolution."""

from collections.abc import Callable, Sequence
from math import sqrt
from typing import Protocol

from pydantic import Field

from src.indexing.embedder import BGEEmbedder
from src.schemas.common import StrictModel

from .catalog import MetricCatalog, normalize_label
from .models import CandidateResolution, MetricCandidate


class LLMResolution(StrictModel):
    metric_id: str | None = None
    confidence: float = Field(ge=0, le=1)
    reason: str | None = None


class StructuredLLMExtractor(Protocol):
    def resolve(self, candidate: MetricCandidate, allowed_metric_ids: Sequence[str]) -> LLMResolution: ...


class SemanticMetricMatcher:
    """Cache definition vectors and compare candidate labels by cosine similarity."""

    def __init__(self, catalog: MetricCatalog, embedder: BGEEmbedder, *, threshold: float = 0.82) -> None:
        if not 0 <= threshold <= 1:
            raise ValueError("semantic threshold must be between zero and one")
        self.catalog = catalog
        self.embedder = embedder
        self.threshold = threshold
        self._vectors: list[list[float]] | None = None

    def match(self, label: str) -> tuple[str, float] | None:
        descriptions = ["; ".join([item.canonical_name, *item.aliases, item.description or ""]) for item in self.catalog.definitions]
        if self._vectors is None:
            self._vectors = self.embedder.encode(descriptions)
        query = self.embedder.encode([label])[0]
        scores = [_cosine(query, vector) for vector in self._vectors]
        if not scores:
            return None
        best = max(range(len(scores)), key=scores.__getitem__)
        if scores[best] < self.threshold:
            return None
        return self.catalog.definitions[best].metric_id, scores[best]


def resolve_candidate(
    candidate: MetricCandidate,
    catalog: MetricCatalog,
    *,
    semantic_matcher: SemanticMetricMatcher | None = None,
    llm_extractor: StructuredLLMExtractor | None = None,
) -> CandidateResolution:
    normalized = normalize_label(candidate.original_label)
    exact = catalog.exact_match(candidate.original_label)
    if exact is None:
        matching = [
            (alias, metric_id)
            for alias, metric_id in catalog.aliases.items()
            if f" {alias} " in f" {normalized} "
        ]
        if matching:
            exact = catalog.by_id[max(matching, key=lambda item: len(item[0]))[1]]
    if exact:
        return CandidateResolution(candidate=candidate, metric_id=exact.metric_id, mapping_method="alias", confidence=1)
    if semantic_matcher:
        semantic = semantic_matcher.match(candidate.original_label)
        if semantic:
            return CandidateResolution(candidate=candidate, metric_id=semantic[0], mapping_method="semantic", confidence=semantic[1])
    if llm_extractor:
        try:
            proposed = LLMResolution.model_validate(
                llm_extractor.resolve(candidate, list(catalog.by_id))
            )
        except Exception as exc:
            return CandidateResolution(candidate=candidate, mapping_method="unresolved", confidence=0, reason=f"LLM extraction unavailable: {type(exc).__name__}")
        if proposed.metric_id in catalog.by_id and proposed.confidence >= 0.8:
            return CandidateResolution(candidate=candidate, metric_id=proposed.metric_id, mapping_method="llm", confidence=proposed.confidence, reason=proposed.reason)
    return CandidateResolution(candidate=candidate, mapping_method="unresolved", confidence=0, reason="No reliable canonical metric mapping")


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("semantic vectors must have equal non-zero dimensions")
    denominator = sqrt(sum(value * value for value in left)) * sqrt(sum(value * value for value in right))
    return sum(a * b for a, b in zip(left, right, strict=True)) / denominator if denominator else 0.0
