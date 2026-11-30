"""Internal financial extraction, lookup, and comparison contracts."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field

from src.schemas import Citation, FinancialFact, MetricDefinition, Provenance, ReportingScope
from src.schemas.common import CompanyId, Identifier, StrictModel


class MetricCandidate(StrictModel):
    candidate_id: Identifier
    document_id: Identifier
    company_id: CompanyId
    source_kind: Literal["table", "kpi", "narrative", "chart", "figure", "fallback"]
    source_id: Identifier
    source_chunk_id: Identifier | None = None
    original_label: str = Field(min_length=1)
    original_value: str = Field(min_length=1)
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    financial_period: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    reporting_scope: ReportingScope = ReportingScope.UNKNOWN
    accounting_basis: str | None = None
    adjustment_basis: str | None = None
    extraction_method: str = Field(min_length=1)
    source_verification_status: str | None = None
    provenance: list[Provenance] = Field(min_length=1)


class CandidateResolution(StrictModel):
    candidate: MetricCandidate
    metric_id: Identifier | None = None
    mapping_method: Literal["alias", "semantic", "llm", "unresolved"]
    confidence: float = Field(ge=0, le=1)
    reason: str | None = None


class ExtractionResult(StrictModel):
    facts: list[FinancialFact] = Field(default_factory=list)
    resolved_candidates: list[CandidateResolution] = Field(default_factory=list)
    unresolved_candidates: list[CandidateResolution] = Field(default_factory=list)
    rejected_candidates: list[CandidateResolution] = Field(default_factory=list)


class MetricLookupTarget(StrictModel):
    target_id: Identifier
    company_ids: list[CompanyId] = Field(default_factory=list)
    metric_ids: list[Identifier] = Field(default_factory=list)
    financial_periods: list[str] = Field(default_factory=list)
    reporting_scope: ReportingScope | None = None
    adjustment_basis: str | None = None


class UnresolvedMetricTarget(StrictModel):
    target_id: Identifier
    company_id: CompanyId | None = None
    metric_id: Identifier | None = None
    financial_period: str | None = None
    reason: str = Field(min_length=1)


class MetricLookupResult(StrictModel):
    facts: list[FinancialFact] = Field(default_factory=list)
    unresolved_targets: list[UnresolvedMetricTarget] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class ComparisonPoint(StrictModel):
    company_id: CompanyId
    company_name: str
    value: Decimal
    original_value: str
    fact_id: Identifier
    citation_id: Identifier


class ComparisonData(StrictModel):
    metric: MetricDefinition
    financial_period: str
    reporting_scope: ReportingScope
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    adjustment_basis: str | None = None
    points: list[ComparisonPoint] = Field(min_length=1)
    citations: list[Citation] = Field(min_length=1)


class CalculationResult(StrictModel):
    operation: Literal["difference", "percentage_change"]
    value: Decimal
    unit: str | None = None
