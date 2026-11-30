"""FastAPI request and response contracts for R1 and R2."""

from typing import Literal

from pydantic import Field, model_validator

from src.financial.models import ComparisonData
from src.orchestration.models import AnswerResponse
from src.schemas import Citation, FinancialFact, ReportingScope
from src.schemas.common import CompanyId, Identifier, StrictModel


class ComparisonRequest(StrictModel):
    company_ids: list[CompanyId] = Field(min_length=3, max_length=3)
    metric_id: Identifier
    financial_period: str = Field(min_length=1)
    reporting_scope: ReportingScope = ReportingScope.CONSOLIDATED
    adjustment_basis: str | None = None

    @model_validator(mode="after")
    def unique_companies(self) -> "ComparisonRequest":
        if len(set(self.company_ids)) != len(self.company_ids):
            raise ValueError("comparison companies must be unique")
        return self


class ComparisonResponse(StrictModel):
    status: Literal["success", "partial", "empty", "incompatible"]
    comparison: ComparisonData | None = None
    facts: list[FinancialFact] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    message: str | None = None


class MetricOption(StrictModel):
    metric_id: Identifier
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)


class OptionsResponse(StrictModel):
    companies: list[CompanyId]
    metrics: list[MetricOption]
    default_period: str = "FY2025"


QuestionResponse = AnswerResponse
