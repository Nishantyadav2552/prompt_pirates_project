"""Persistent Chroma indexing for authoritative PostgreSQL child chunks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from src.schemas.chunk import Chunk


Scalar = str | int | float | bool


class ChromaChunkIndex:
    """Upsert stable child IDs into a persistent Chroma collection.

    PostgreSQL remains authoritative.  When ``replace_document`` is enabled,
    stale derived vectors for the same document are removed before upserting the
    current stable IDs.
    """

    def __init__(
        self,
        *,
        persist_directory: str | Path = "data/indexes/chroma",
        collection_name: str = "annual_report_chunks",
        batch_size: int = 64,
        client: Any | None = None,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self.persist_directory = Path(persist_directory)
        self.collection_name = collection_name
        self.batch_size = batch_size
        self._client = client
        self._collection: Any | None = None

    def _get_collection(self) -> Any:
        if self._collection is None:
            if self._client is None:
                import chromadb

                self.persist_directory.mkdir(parents=True, exist_ok=True)
                self._client = chromadb.PersistentClient(path=str(self.persist_directory))
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        return self._collection

    @staticmethod
    def _metadata(chunk: Chunk) -> dict[str, Scalar]:
        # Chroma accepts scalar metadata only and does not accept null values.
        # Contract fields override any same-named auxiliary metadata so filters
        # cannot be corrupted by an upstream metadata collision.
        base: dict[str, Any] = {
            **chunk.metadata,
            "document_id": chunk.document_id,
            "parent_id": chunk.parent_id,
            "company_id": chunk.company_id.value,
            "company_name": chunk.company_name,
            "report_year": chunk.report_year,
            "chunk_type": chunk.chunk_type,
            "section_id": chunk.section_id,
            "section": chunk.section,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "table_id": chunk.table_id,
            "reporting_scope": (
                chunk.reporting_scope.value if chunk.reporting_scope is not None else None
            ),
        }
        return {
            key: value
            for key, value in base.items()
            if value is not None and isinstance(value, (str, int, float, bool))
        }

    def index(
        self,
        chunks: Sequence[Chunk],
        embeddings: Sequence[Sequence[float]],
        *,
        replace_document: bool = True,
    ) -> int:
        records = list(chunks)
        vectors = [list(map(float, vector)) for vector in embeddings]
        if len(records) != len(vectors):
            raise ValueError("chunks and embeddings must have equal lengths")
        ids = [item.chunk_id for item in records]
        if len(set(ids)) != len(ids):
            raise ValueError("chunk IDs must be unique within an indexing batch")
        if not records:
            return 0
        document_ids = {item.document_id for item in records}
        if replace_document and len(document_ids) != 1:
            raise ValueError("replacement indexing requires chunks from one document")

        collection = self._get_collection()
        if replace_document:
            document_id = next(iter(document_ids))
            existing = collection.get(where={"document_id": document_id})
            stale = set(existing.get("ids", [])) - set(ids)
            if stale:
                collection.delete(ids=sorted(stale))

        for start in range(0, len(records), self.batch_size):
            batch = records[start : start + self.batch_size]
            collection.upsert(
                ids=[item.chunk_id for item in batch],
                embeddings=vectors[start : start + self.batch_size],
                documents=[item.embedding_text for item in batch],
                metadatas=[self._metadata(item) for item in batch],
            )
        return len(records)

    def delete_document(self, document_id: str) -> int:
        collection = self._get_collection()
        existing = collection.get(where={"document_id": document_id})
        ids = list(existing.get("ids", []))
        if ids:
            collection.delete(ids=ids)
        return len(ids)
