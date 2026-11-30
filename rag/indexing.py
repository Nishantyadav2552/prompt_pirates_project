"""Offline report loading, embedding, and persistent Chroma indexing."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from rag.chunking import ChildChunk, build_chunks
from rag.config import RAGSettings
from rag.models import Report


def load_reports(directory: Path, *, recursive: bool = False) -> list[Report]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Report directory does not exist: {directory}")
    paths = sorted(directory.rglob("*.json") if recursive else directory.glob("*.json"))
    if not paths:
        raise FileNotFoundError(f"No report JSON files found in {directory}")

    reports: list[Report] = []
    seen_report_ids: set[str] = set()
    for path in paths:
        try:
            report = Report.model_validate_json(path.read_text(encoding="utf-8"))
        except (ValidationError, ValueError) as exc:
            raise ValueError(f"Invalid annual report JSON at {path}: {exc}") from exc
        report_id = report.document_metadata.report_id
        if report_id in seen_report_ids:
            raise ValueError(f"Duplicate report_id '{report_id}' in {directory}")
        seen_report_ids.add(report_id)
        reports.append(report)
    return reports


class SentenceTransformerEmbedder:
    def __init__(self, settings: RAGSettings) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "SentenceTransformers is required for indexing and retrieval. "
                "Install the project requirements first."
            ) from exc
        self._model = SentenceTransformer(
            settings.embedding_model,
            device=settings.embedding_device,
        )
        dimension = self._model.get_sentence_embedding_dimension()
        if dimension != settings.embedding_dimension:
            raise ValueError(
                f"Embedding model returned {dimension} dimensions; expected "
                f"{settings.embedding_dimension}"
            )

    def encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

    def encode_query(self, query: str) -> list[float]:
        return self.encode(
            [f"Represent this sentence for searching relevant passages: {query}"]
        )[0]


class ChromaIndex:
    def __init__(self, settings: RAGSettings) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError(
                "ChromaDB is required for persistent vector indexing. "
                "Install the project requirements first."
            ) from exc

        self._client = chromadb.PersistentClient(
            path=str(settings.index_dir / "chroma")
        )
        self._collection = self._client.get_or_create_collection(
            name="annual_report_chunks",
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def count(self) -> int:
        return int(self._collection.count())

    def replace_all(
        self,
        chunks: list[ChildChunk],
        embeddings: list[list[float]],
    ) -> None:
        current_ids = self._collection.get(include=[])["ids"]
        if current_ids:
            self._collection.delete(ids=current_ids)
        if not chunks:
            return
        self._collection.add(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            metadatas=[chunk.metadata for chunk in chunks],
            embeddings=embeddings,
        )

    def query(
        self,
        embedding: list[float],
        *,
        limit: int,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if not self.count:
            return []
        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=min(limit, self.count),
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        return [
            {
                "chunk_id": chunk_id,
                "text": documents[index],
                "metadata": metadatas[index],
                "distance": distances[index],
            }
            for index, chunk_id in enumerate(ids)
        ]


def index_directory(
    directory: Path,
    settings: RAGSettings,
    *,
    recursive: bool = False,
) -> dict[str, int]:
    reports = load_reports(directory, recursive=recursive)
    parent_store: dict[str, dict[str, Any]] = {}
    chunks: list[ChildChunk] = []
    for report in reports:
        report_parents, report_chunks = build_chunks(
            report,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        parent_store.update(report_parents)
        chunks.extend(report_chunks)

    if not chunks:
        raise ValueError("The supplied reports do not contain indexable block text")

    embedder = SentenceTransformerEmbedder(settings)
    vector_index = ChromaIndex(settings)
    embeddings = embedder.encode([chunk.text for chunk in chunks])
    if len(embeddings) != len(chunks):
        raise RuntimeError("Embedding provider returned an unexpected vector count")
    vector_index.replace_all(chunks, embeddings)

    settings.index_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema_version": "1.0.0",
        "reports": [
            report.document_metadata.model_dump(mode="json") for report in reports
        ],
        "parents": parent_store,
        "chunks": [
            {
                "chunk_id": chunk.chunk_id,
                "parent_id": chunk.parent_id,
                "text": chunk.text,
                "metadata": chunk.metadata,
            }
            for chunk in chunks
        ],
    }
    _write_json_atomically(settings.index_dir / "rag_manifest.json", manifest)
    return {"reports": len(reports), "parents": len(parent_store), "chunks": len(chunks)}


def read_manifest(index_dir: Path) -> dict[str, Any]:
    manifest_path = index_dir / "rag_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"No RAG index found at {manifest_path}; run the index command first"
        )
    try:
        value = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid RAG index manifest at {manifest_path}") from exc
    if value.get("schema_version") != "1.0.0":
        raise ValueError("Unsupported RAG manifest schema version")
    return value


def _write_json_atomically(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            delete=False,
            suffix=".tmp",
        ) as temp_file:
            temp_path = Path(temp_file.name)
            json.dump(value, temp_file, ensure_ascii=False)
        os.replace(temp_path, path)
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
