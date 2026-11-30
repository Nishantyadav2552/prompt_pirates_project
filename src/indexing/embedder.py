"""Lazy, batch-oriented BGE embedding generation.

The sentence-transformers dependency and model are loaded only when ``encode`` is
first called.  Importing this module therefore never starts a model download.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Protocol

from .models import EmbeddingConfig


class EncoderModel(Protocol):
    def encode(self, sentences: Sequence[str], **kwargs: Any) -> Any: ...


ModelFactory = Callable[[EmbeddingConfig], EncoderModel]


def _sentence_transformer_factory(config: EmbeddingConfig) -> EncoderModel:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        config.model_name,
        device=config.device,
        cache_folder=str(config.cache_dir),
    )


class BGEEmbedder:
    """Generate normalized BGE vectors without loading the model eagerly."""

    def __init__(
        self,
        config: EmbeddingConfig | None = None,
        *,
        model_factory: ModelFactory | None = None,
    ) -> None:
        self.config = config or EmbeddingConfig()
        self._model_factory = model_factory or _sentence_transformer_factory
        self._model: EncoderModel | None = None

    @property
    def model_name(self) -> str:
        return self.config.model_name

    def _get_model(self) -> EncoderModel:
        if self._model is None:
            self._model = self._model_factory(self.config)
        return self._model

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed non-empty texts in configured batches.

        ``normalize_embeddings=True`` is passed to sentence-transformers, which
        performs L2 normalization in the model backend without a second copy.
        """

        values = list(texts)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("embedding texts must be non-empty strings")
        if not values:
            return []

        result: list[list[float]] = []
        model = self._get_model()
        for start in range(0, len(values), self.config.batch_size):
            batch = values[start : start + self.config.batch_size]
            vectors = model.encode(
                batch,
                batch_size=self.config.batch_size,
                normalize_embeddings=self.config.normalize,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            converted = vectors.tolist() if hasattr(vectors, "tolist") else vectors
            if len(converted) != len(batch):
                raise ValueError("embedding model returned an unexpected vector count")
            result.extend([list(map(float, vector)) for vector in converted])
        return result
