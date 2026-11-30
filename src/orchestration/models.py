"""Validated public boundaries for bounded query orchestration."""

from decimal import Decimal
from typing import Literal

from pydantic import Field

from src.financial.models import CalculationResult, MetricLookupResult
from src.retrieval.models import HybridRetrievalResult
from src.schemas import Citation, FinancialFact, ReportingScope, RetrievedEvidence
from src.schemas.common import CompanyId, Identifier, StrictModel


class QueryRequest(StrictModel):
    question: str = Field(min_length=1)


class QueryPlan(StrictModel):
    query_id: Identifier
    question: str
    intent: Literal["metric", "qualitative", "mixed"]
    company_ids: list[CompanyId] = Field(default_factory=list)
    financial_periods: list[str] = Field(default_factory=list)
    metric_ids: list[Identifier] = Field(default_factory=list)
    reporting_scope: ReportingScope | None = None
    calculation: Literal["difference", "percentage_change"] | None = None
    subqueries: list[str] = Field(default_factory=list)


class GeneratedClaim(StrictModel):
    text: str = Field(min_length=1)
    evidence_ids: list[Identifier] = Field(min_length=1)


class GroundedDraft(StrictModel):
    claims: list[GeneratedClaim] = Field(default_factory=list)


class SupportingEvidence(StrictModel):
    evidence_id: Identifier
    content_type: Literal["fact", "text", "table", "visual"]
    content: str = Field(min_length=1)
    company_id: CompanyId
    pdf_pages: list[int] = Field(min_length=1)
    table_id: Identifier | None = None
    asset_path: str | None = None


class AnswerResponse(StrictModel):
    query_id: Identifier
    status: Literal["success", "partial", "not_found", "system_error"]
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    evidence: list[SupportingEvidence] = Field(default_factory=list)
    missing_targets: list[str] = Field(default_factory=list)
    system_errors: list[str] = Field(default_factory=list)


class EvidenceBundle(StrictModel):
    facts: list[FinancialFact] = Field(default_factory=list)
    retrieved: list[RetrievedEvidence] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    calculations: list[CalculationResult] = Field(default_factory=list)
