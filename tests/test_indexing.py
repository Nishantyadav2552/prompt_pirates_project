from __future__ import annotations

from dataclasses import replace

import pytest

from src.indexing.chroma_store import ChromaChunkIndex
from src.indexing.embedder import BGEEmbedder
from src.indexing.models import EmbeddingConfig
from src.indexing.persistence import PostgresChunkPersistence
from src.schemas.chunk import Chunk, ChunkBundle, ParentChunk
from src.schemas.common import CompanyId, Provenance


def _chunks() -> tuple[ParentChunk, list[Chunk]]:
    source = Provenance(document_id="doc-1", pdf_page=7, source_excerpt="Revenue")
    parent = ParentChunk(
        parent_id="parent-1",
        document_id="doc-1",
        parent_type="text",
        content="Revenue discussion",
        provenance=[source],
    )
    children = [
        Chunk(
            chunk_id=f"child-{number}",
            document_id="doc-1",
            parent_id="parent-1",
            company_id=CompanyId.TCS,
            company_name="Tata Consultancy Services",
            report_year="FY2024",
            chunk_type="text",
            content=f"Revenue discussion {number}",
            embedding_text=f"Revenue discussion {number}",
            page_start=7,
            page_end=7,
            provenance=[source],
            metadata={"ordinal": number, "optional": None},
        )
        for number in range(3)
    ]
    return parent, children


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], dict]] = []

    def encode(self, sentences, **kwargs):
        values = list(sentences)
        self.calls.append((values, kwargs))
        return [[float(len(value)), 1.0] for value in values]


def test_bge_embedder_is_lazy_batched_and_requests_normalization() -> None:
    model = FakeModel()
    factory_calls = []

    def factory(config):
        factory_calls.append(config.model_name)
        return model

    config = replace(EmbeddingConfig(), batch_size=2)
    embedder = BGEEmbedder(config, model_factory=factory)
    assert factory_calls == []

    vectors = embedder.encode(["one", "two", "three"])

    assert factory_calls == ["BAAI/bge-small-en-v1.5"]
    assert vectors == [[3.0, 1.0], [3.0, 1.0], [5.0, 1.0]]
    assert [len(call[0]) for call in model.calls] == [2, 1]
    assert all(call[1]["normalize_embeddings"] is True for call in model.calls)


class FakeCollection:
    def __init__(self) -> None:
        self.ids = {"old-child": {"document_id": "doc-1"}}
        self.upserts = []
        self.deleted = []

    def get(self, *, where):
        return {"ids": [key for key, value in self.ids.items() if value == where]}

    def delete(self, *, ids):
        self.deleted.extend(ids)
        for key in ids:
            self.ids.pop(key, None)

    def upsert(self, **kwargs):
        self.upserts.append(kwargs)
        for key, metadata in zip(kwargs["ids"], kwargs["metadatas"], strict=True):
            self.ids[key] = metadata


class FakeClient:
    def __init__(self) -> None:
        self.collection = FakeCollection()

    def get_or_create_collection(self, **kwargs):
        return self.collection


def test_chroma_index_upserts_in_batches_and_removes_stale_document_ids() -> None:
    _, children = _chunks()
    client = FakeClient()
    index = ChromaChunkIndex(client=client, batch_size=2)

    count = index.index(children, [[1.0, 0.0]] * 3)

    assert count == 3
    assert client.collection.deleted == ["old-child"]
    assert [len(call["ids"]) for call in client.collection.upserts] == [2, 1]
    metadata = client.collection.upserts[0]["metadatas"][0]
    assert metadata["document_id"] == "doc-1"
    assert metadata["parent_id"] == "parent-1"
    assert metadata["company_id"] == "tcs"
    assert metadata["ordinal"] == 0
    assert "optional" not in metadata
    assert all(isinstance(value, (str, int, float, bool)) for value in metadata.values())

    # Stable IDs are upserted rather than appended on a repeated run.
    assert index.index(children, [[1.0, 0.0]] * 3) == 3
    assert set(client.collection.ids) == {item.chunk_id for item in children}


def test_chroma_index_rejects_mismatches_and_duplicate_ids() -> None:
    _, children = _chunks()
    index = ChromaChunkIndex(client=FakeClient())
    with pytest.raises(ValueError, match="equal lengths"):
        index.index(children, [[1.0]])
    with pytest.raises(ValueError, match="unique"):
        index.index([children[0], children[0]], [[1.0], [1.0]])


class FakeRepository:
    def __init__(self) -> None:
        self.events = []

    def delete_stale_for_document(self, document_id, parent_ids, child_ids):
        self.events.append(("cleanup", document_id, list(parent_ids), list(child_ids)))

    def insert_parents(self, parents):
        self.events.append(("parents", [item.parent_id for item in parents]))

    def insert_children(self, children):
        self.events.append(("children", [item.chunk_id for item in children]))


def test_postgres_persistence_writes_validated_parents_before_children() -> None:
    parent, children = _chunks()
    bundle = ChunkBundle(
        document_id="doc-1",
        parents=[parent],
        children=children,
        configuration_fingerprint="test-config",
    )
    repository = FakeRepository()

    counts = PostgresChunkPersistence(repository).persist(bundle)

    assert counts == (1, 3)
    assert repository.events == [
        (
            "cleanup",
            "doc-1",
            ["parent-1"],
            ["child-0", "child-1", "child-2"],
        ),
        ("parents", ["parent-1"]),
        ("children", ["child-0", "child-1", "child-2"]),
    ]
