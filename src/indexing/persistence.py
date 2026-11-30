"""PostgreSQL persistence boundary for validated chunk bundles."""

from __future__ import annotations

from typing import Protocol, Sequence

from src.schemas.chunk import Chunk, ChunkBundle, ParentChunk


class ChunkWriter(Protocol):
    def delete_stale_for_document(
        self,
        document_id: str,
        parent_ids: Sequence[str],
        child_ids: Sequence[str],
    ) -> None: ...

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
        self.repository.delete_stale_for_document(
            bundle.document_id,
            [item.parent_id for item in bundle.parents],
            [item.chunk_id for item in bundle.children],
        )
        self.repository.insert_parents(bundle.parents)
        self.repository.insert_children(bundle.children)
        return len(bundle.parents), len(bundle.children)
