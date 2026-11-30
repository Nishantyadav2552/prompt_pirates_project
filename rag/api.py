"""FastAPI routes for frontend access to the RAG service."""

from __future__ import annotations

from threading import Lock
from typing import Any

from fastapi import APIRouter, HTTPException

from rag.config import RAGSettings
from rag.indexing import read_manifest
from rag.service import QueryRequest, QueryResponse, RAGService

router = APIRouter(prefix="/rag", tags=["annual-report-rag"])
_service: RAGService | None = None
_service_lock = Lock()


def _get_service() -> RAGService:
    global _service
    if _service is not None:
        return _service
    with _service_lock:
        if _service is None:
            _service = RAGService.from_settings()
    return _service


@router.get("/health")
def rag_health() -> dict[str, Any]:
    settings = RAGSettings()
    try:
        manifest = read_manifest(settings.index_dir)
    except FileNotFoundError:
        return {"status": "not_indexed", "index_dir": str(settings.index_dir)}
    return {
        "status": "ok",
        "index_dir": str(settings.index_dir),
        "reports": len(manifest.get("reports", [])),
        "chunks": len(manifest.get("chunks", [])),
    }


@router.post("/query", response_model=QueryResponse)
def query_reports(request: QueryRequest) -> QueryResponse:
    try:
        return _get_service().query(request)
    except (FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
