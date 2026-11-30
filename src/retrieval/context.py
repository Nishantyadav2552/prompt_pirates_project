"""Authoritative PostgreSQL child and parent reconstruction for retrieval."""

from collections.abc import Sequence
from typing import Any, Protocol

from src.schemas import Chunk, ParentChunk


class ContextRepository(Protocol):
    def get_children(self, chunk_ids: Sequence[str]) -> list[dict[str, Any]]: ...
    def get_parents(self, parent_ids: Sequence[str]) -> list[dict[str, Any]]: ...


class PostgresContextStore:
    def __init__(self, repository: ContextRepository) -> None:
        self.repository = repository

    def children(self, chunk_ids: Sequence[str]) -> list[Chunk]:
        fields = set(Chunk.model_fields)
        return [
            Chunk.model_validate({key: value for key, value in row.items() if key in fields})
            for row in self.repository.get_children(chunk_ids)
        ]

    def parents(self, parent_ids: Sequence[str]) -> list[ParentChunk]:
        fields = set(ParentChunk.model_fields)
        return [
            ParentChunk.model_validate({key: value for key, value in row.items() if key in fields})
            for row in self.repository.get_parents(parent_ids)
        ]
