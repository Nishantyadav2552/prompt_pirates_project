"""Lazy cross-encoder reranking with deterministic RRF-only fallback."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from .fusion import FusedHit


DEFAULT_CROSS_ENCODER = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class CrossEncoderModel(Protocol):
    def predict(self, sentences: Sequence[tuple[str, str]], **kwargs: Any) -> Any: ...


ModelFactory = Callable[[str, str], CrossEncoderModel]


def _default_factory(model_name: str, device: str) -> CrossEncoderModel:
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_name, device=device)


@dataclass(frozen=True, slots=True)
class RerankedHit:
    fused: FusedHit
    rerank_score: float | None


@dataclass(frozen=True, slots=True)
class RerankResult:
    hits: tuple[RerankedHit, ...]
    used_cross_encoder: bool
    fallback_reason: str | None = None


class CrossEncoderReranker:
    """Load one cross-encoder per instance and degrade safely to RRF order."""

    def __init__(
        self,
        *,
        model_name: str = DEFAULT_CROSS_ENCODER,
        device: str = "cpu",
        candidate_limit: int = 20,
        model_factory: ModelFactory | None = None,
    ) -> None:
        if not 15 <= candidate_limit <= 20:
            raise ValueError("candidate_limit must be between 15 and 20")
        self.model_name = model_name
        self.device = device
        self.candidate_limit = candidate_limit
        self._model_factory = model_factory or _default_factory
        self._model: CrossEncoderModel | None = None
        self._load_attempted = False
        self._unavailable_reason: str | None = None

    def rerank(
        self,
        query: str,
        candidates: Sequence[FusedHit],
        texts_by_chunk_id: Mapping[str, str],
    ) -> RerankResult:
        if not query.strip():
            raise ValueError("query must not be empty")
        selected = list(candidates[: self.candidate_limit])
        if not selected:
            return RerankResult(hits=(), used_cross_encoder=False)
        missing = [hit.chunk_id for hit in selected if not texts_by_chunk_id.get(hit.chunk_id)]
        if missing:
            raise ValueError(f"missing candidate text for chunk IDs: {', '.join(missing)}")

        model = self._get_model()
        if model is None:
            return self._fallback(selected, self._unavailable_reason or "cross-encoder unavailable")
        try:
            raw_scores = model.predict(
                [(query, texts_by_chunk_id[hit.chunk_id]) for hit in selected],
                show_progress_bar=False,
            )
            converted = raw_scores.tolist() if hasattr(raw_scores, "tolist") else raw_scores
            scores = [float(score) for score in converted]
            if len(scores) != len(selected):
                raise ValueError("cross-encoder returned an unexpected score count")
        except Exception as exc:  # model/runtime failures must not break retrieval
            self._unavailable_reason = f"{type(exc).__name__}: {exc}"
            self._model = None
            return self._fallback(selected, self._unavailable_reason)

        hits = [
            RerankedHit(fused=hit, rerank_score=score)
            for hit, score in zip(selected, scores, strict=True)
        ]
        hits.sort(key=lambda item: (-float(item.rerank_score), -item.fused.rrf_score, item.fused.chunk_id))
        return RerankResult(hits=tuple(hits), used_cross_encoder=True)

    def _get_model(self) -> CrossEncoderModel | None:
        if self._unavailable_reason is not None:
            return None
        if self._model is None and not self._load_attempted:
            self._load_attempted = True
            try:
                self._model = self._model_factory(self.model_name, self.device)
            except Exception as exc:  # import/download/cache/runtime errors
                self._unavailable_reason = f"{type(exc).__name__}: {exc}"
        return self._model

    @staticmethod
    def _fallback(candidates: Sequence[FusedHit], reason: str) -> RerankResult:
        return RerankResult(
            hits=tuple(RerankedHit(fused=hit, rerank_score=None) for hit in candidates),
            used_cross_encoder=False,
            fallback_reason=reason,
        )
