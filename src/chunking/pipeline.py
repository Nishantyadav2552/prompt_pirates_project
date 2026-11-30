"""Unified Stage 3 chunk construction from validated preprocessing JSON."""

from dataclasses import asdict
from hashlib import sha256
import json

from src.schemas import ChunkBundle, ParsedDocument

from .config import ChunkingConfig
from .table_visual import build_table_chunks, build_visual_chunks
from .text import chunk_text_document


def build_chunk_bundle(
    document: ParsedDocument, config: ChunkingConfig | None = None
) -> ChunkBundle:
    """Build text, table, and visual records without reopening the PDF."""

    config = config or ChunkingConfig()
    text_parents, text_children = chunk_text_document(document, config)
    table_parents, table_children = build_table_chunks(document, config)
    visual_parents, visual_children = build_visual_chunks(document)
    fingerprint_payload = {
        "schema_version": document.schema_version,
        "parser_config_hash": document.document.parser_config_hash,
        "chunking": asdict(config),
    }
    fingerprint = sha256(
        json.dumps(fingerprint_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return ChunkBundle(
        document_id=document.document.document_id,
        parents=[*text_parents, *table_parents, *visual_parents],
        children=[*text_children, *table_children, *visual_children],
        configuration_fingerprint=fingerprint,
    )
