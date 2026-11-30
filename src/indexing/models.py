"""Embedding and indexing result contracts internal to Stage 3."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class EmbeddingConfig:
    model_name: str = "BAAI/bge-small-en-v1.5"
    batch_size: int = 16
    normalize: bool = True
    device: str = "cpu"
    cache_dir: Path = Path("data/cache/models")

    def __post_init__(self) -> None:
        if self.batch_size < 1:
            raise ValueError("batch_size must be positive")


@dataclass(frozen=True, slots=True)
class IndexingResult:
    document_id: str
    parent_count: int
    child_count: int
    embedded_count: int
    upserted_count: int
    collection_name: str
    model_name: str
