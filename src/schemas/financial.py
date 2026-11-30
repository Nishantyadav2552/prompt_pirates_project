"""Canonical metric and evidence-backed financial fact contracts."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from .common import CompanyId, Identifier, Provenance, ReportingScope, StrictModel


class MetricDefinition(StrictModel):
    metric_id: Identifier
    canonical_name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    expected_currency: str | None = None
    expected_unit: str | None = None
    expected_scale: str | None = None


class FinancialFact(StrictModel):
    fact_id: Identifier
    metric_id: Identifier
    document_id: Identifier
    company_id: CompanyId
    source_chunk_id: Identifier | None = None
    original_metric_label: str = Field(min_length=1)
    original_value: str
    normalized_value: Decimal
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    financial_period: str = Field(min_length=1)
    period_start: date | None = None
    period_end: date | None = None
    reporting_scope: ReportingScope
    accounting_basis: str | None = None
    adjustment_basis: str | None = None
    extraction_method: str = Field(default="rules", min_length=1)
    verification_status: Literal["candidate", "verified", "rejected"]
    provenance: list[Provenance] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_period(self) -> "FinancialFact":
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("fact period end must not precede period start")
        return self
