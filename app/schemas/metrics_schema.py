from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class ExtractedDocument(BaseModel):
    """Represents a single zoned PDF extraction document or page chunk."""

    model_config = ConfigDict(extra="allow")

    company: Optional[str] = Field(
        default=None,
        description="Company name (e.g., TCS, Infosys, HCLTech). Can also be inferred from source_file or metadata.",
    )
    source_file: Optional[str] = Field(
        default=None,
        description="Source PDF filename or path for citation traceability.",
    )
    page_number: Optional[int] = Field(
        default=None,
        ge=1,
        description="1-based page number where the content was extracted.",
    )
    raw_text: Optional[str] = Field(
        default=None,
        description="Raw zoned text extracted from the PDF page or section.",
    )
    tables: List[Any] = Field(
        default_factory=list,
        description="Extracted tables as structured dicts, header/row objects, or 2D cell arrays.",
    )
    pages: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Optional list of page-level dicts containing page_number, raw_text, and tables.",
    )
    extracted_metrics: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Optional pre-parsed metric candidate dictionaries.",
    )


class RawExtractedPayload(BaseModel):
    """Request payload matching the zoned PDF extraction format across companies."""

    model_config = ConfigDict(extra="allow")

    extraction_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Metadata about the extraction run (model, timestamp, pipeline version, etc.).",
    )
    documents: List[ExtractedDocument] = Field(
        ...,
        min_length=1,
        description="List of extracted document chunks containing raw_text and tables.",
    )


class CompanyMetricDetail(BaseModel):
    """Normalized metric detail for a single company with strict citation and refusal fields."""

    company: str
    value: Optional[float] = None
    unit: Optional[str] = None
    page_number: Optional[int] = None
    source_file: Optional[str] = None
    exact_quote: Optional[str] = None
    status: Literal["verified", "not_found"]
    variant_tag: str = Field(
        default="primary",
        description="Disambiguation tag: 'primary', 'adjusted', 'reported', or 'standalone'.",
    )
    display_value: str = Field(
        default="Not found in reports",
        description="Human-readable value or explicit 'Not found in reports' refusal string.",
    )


class MatrixRow(BaseModel):
    """Single canonical metric row across TCS, Infosys, and HCLTech."""

    canonical_key: str
    metric_display_name: str
    category: Literal["Common (3/3)", "Partial (2/3)", "Unique (1/3)"]
    companies: Dict[str, CompanyMetricDetail]


class MatrixResponse(BaseModel):
    """Consolidated comparison matrix response."""

    total_metrics: int
    counts: Dict[str, int]
    matrix: List[MatrixRow]


class PlotlyCompanyPoint(BaseModel):
    """Plotly-ready data point for a single company's metric breakdown."""

    company: str
    value: Optional[float] = None
    unit: Optional[str] = None
    page_num: Optional[int] = None
    exact_quote: Optional[str] = None
    source_file: Optional[str] = None
    status: Literal["verified", "not_found"]
    variant_tag: str = "primary"
    display_label: str = "Not found in reports"


class PlotlyComparisonResponse(BaseModel):
    """Individual metric breakdown across the 3 companies formatted for Plotly bar charts."""

    canonical_key: str
    metric_display_name: str
    category: Literal["Common (3/3)", "Partial (2/3)", "Unique (1/3)"]
    data: List[PlotlyCompanyPoint]
