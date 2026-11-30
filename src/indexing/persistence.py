"""PostgreSQL persistence boundary for validated chunk bundles."""

from __future__ import annotations

from typing import Protocol, Sequence

from src.schemas.chunk import Chunk, ChunkBundle, ParentChunk


class ChunkWriter(Protocol):
    def insert_parents(self, parents: Sequence[ParentChunk]) -> None: ...

    def insert_children(self, children: Sequence[Chunk]) -> None: ...


class PostgresChunkPersistence:
    """Persist parents before children through the existing repository API.

    The repository owns transactions and conflict handling. ``ChunkBundle`` has
    already validated unique identifiers and all parent-child relationships.
    """

    def __init__(self, repository: ChunkWriter) -> None:
        self.repository = repository

    def persist(self, bundle: ChunkBundle) -> tuple[int, int]:
        self.repository.insert_parents(bundle.parents)
        self.repository.insert_children(bundle.children)
        return len(bundle.parents), len(bundle.children)
