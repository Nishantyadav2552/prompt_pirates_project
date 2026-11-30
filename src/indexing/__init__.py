"""Embedding and persistent child-index package."""

from .models import EmbeddingConfig, IndexingResult
from .pipeline import index_chunk_bundle

__all__ = ["EmbeddingConfig", "IndexingResult", "index_chunk_bundle"]
