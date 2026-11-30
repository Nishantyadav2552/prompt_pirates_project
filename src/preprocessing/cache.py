"""Deterministic JSON caches for expensive parsing and final artifacts."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from src.schemas import ParsedDocument

from .models import DoclingParseResult, LoadedDocument


@dataclass(frozen=True, slots=True)
class CachePaths:
    docling_json: Path
    parsed_json: Path


def cache_paths(data_dir: Path, loaded: LoadedDocument, parser_config_hash: str) -> CachePaths:
    return CachePaths(
        docling_json=(
            data_dir
            / "cache"
            / "docling"
            / loaded.file_sha256
            / parser_config_hash
            / "document.json"
        ),
        parsed_json=data_dir / "parsed" / loaded.document_id / "parsed_document.v1.json",
    )


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, newline="\n"
    ) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    os.replace(temporary, path)


def save_docling_cache(path: Path, result: DoclingParseResult) -> None:
    if not result.success or result.exported is None:
        return
    payload = {
        "document_id": result.document_id,
        "parser_version": result.parser_version,
        "parser_config_hash": result.parser_config_hash,
        "warnings": result.warnings,
        "exported": result.exported,
    }
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, sort_keys=True))


def load_docling_cache(
    path: Path, document_id: str, parser_config_hash: str
) -> DoclingParseResult | None:
    if not path.is_file():
        return None
    try:
        payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (
        payload.get("document_id") != document_id
        or payload.get("parser_config_hash") != parser_config_hash
    ):
        return None
    return DoclingParseResult(
        document_id=document_id,
        document=None,
        exported=payload.get("exported"),
        parser_version=str(payload.get("parser_version", "unknown")),
        parser_config_hash=parser_config_hash,
        success=True,
        warnings=[*payload.get("warnings", []), "loaded Docling result from cache"],
    )


def load_parsed_cache(
    path: Path,
    loaded: LoadedDocument,
    parser_config_hash: str,
) -> ParsedDocument | None:
    if not path.is_file():
        return None
    try:
        parsed = ParsedDocument.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (
        parsed.document.document_id != loaded.document_id
        or parsed.document.file_sha256 != loaded.file_sha256
        or parsed.document.parser_config_hash != parser_config_hash
    ):
        return None
    return parsed
