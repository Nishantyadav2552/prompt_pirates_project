from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db.metrics_db import DEFAULT_DB_PATH, fetch_primary_metrics, upsert_metrics
from app.schemas.metrics_schema import (
    MatrixResponse,
    PlotlyComparisonResponse,
    RawExtractedPayload,
)
from app.services.metrics_engine import (
    build_matrix_from_rows,
    build_plotly_comparison,
    disambiguate_and_normalize,
    extract_candidates,
)

router = APIRouter(prefix="/api/v1/metrics", tags=["Metrics Intelligence"])


def get_db_path() -> Path:
    """Dependency returning the active SQLite database path."""
    return DEFAULT_DB_PATH


@router.post(
    "/build-matrix",
    response_model=MatrixResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest extracted reports, disambiguate metrics, and build comparison matrix",
)
def build_matrix(
    payload: RawExtractedPayload,
    db_path: Path = Depends(get_db_path),
) -> MatrixResponse:
    """Ingest preprocessed multi-company extraction JSON, canonicalize and disambiguate
    metrics across TCS, Infosys, and HCLTech, persist to SQLite, and return the matrix.
    """
    candidates = extract_candidates(payload)
    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid metrics for TCS, Infosys, or HCLTech could be extracted from the payload.",
        )

    try:
        matrix_response, db_records = disambiguate_and_normalize(candidates)
        upsert_metrics(db_records, db_path=db_path)
        return matrix_response
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to build and persist metrics matrix: {exc}",
        ) from exc


@router.get(
    "/matrix",
    response_model=MatrixResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch the persisted comparison matrix with optional category filter",
)
def get_matrix(
    category: Optional[Literal["common", "partial", "unique"]] = Query(
        default=None,
        description="Optional filter: 'common' (3/3), 'partial' (2/3), or 'unique' (1/3).",
    ),
    db_path: Path = Depends(get_db_path),
) -> MatrixResponse:
    """Retrieve the current normalized comparison matrix from SQLite."""
    try:
        rows = fetch_primary_metrics(category=category, db_path=db_path)
        return build_matrix_from_rows(rows)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch metrics matrix: {exc}",
        ) from exc


@router.get(
    "/comparison/{canonical_key}",
    response_model=PlotlyComparisonResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch Plotly-formatted metric breakdown across TCS, Infosys, and HCLTech",
)
def get_metric_comparison(
    canonical_key: str,
    db_path: Path = Depends(get_db_path),
) -> PlotlyComparisonResponse:
    """Return an individual metric breakdown across all 3 companies formatted for
    Plotly bar chart rendering, including explicit 'Not found in reports' labels.
    """
    try:
        rows = fetch_primary_metrics(canonical_key=canonical_key, db_path=db_path)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to query metric comparison: {exc}",
        ) from exc

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Metric '{canonical_key}' not found in reports.",
        )

    return build_plotly_comparison(canonical_key=canonical_key, rows=rows)
