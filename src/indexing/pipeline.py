"""Orchestrate authoritative persistence, embedding, and derived indexing."""

from src.schemas import ChunkBundle

from .chroma_store import ChromaChunkIndex
from .embedder import BGEEmbedder
from .models import IndexingResult
from .persistence import PostgresChunkPersistence


def index_chunk_bundle(
    bundle: ChunkBundle,
    *,
    persistence: PostgresChunkPersistence,
    embedder: BGEEmbedder,
    vector_index: ChromaChunkIndex,
) -> IndexingResult:
    """Persist PostgreSQL first, then rebuild the document's Chroma children."""

    parent_count, child_count = persistence.persist(bundle)
    vectors = embedder.encode([child.embedding_text for child in bundle.children])
    if bundle.children:
        upserted_count = vector_index.index(
            bundle.children, vectors, replace_document=True
        )
    else:
        vector_index.delete_document(bundle.document_id)
        upserted_count = 0
    return IndexingResult(
        document_id=bundle.document_id,
        parent_count=parent_count,
        child_count=child_count,
        embedded_count=len(vectors),
        upserted_count=upserted_count,
        collection_name=vector_index.collection_name,
        model_name=embedder.model_name,
    )
