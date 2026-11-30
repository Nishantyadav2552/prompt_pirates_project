"""Deterministic compatibility validation, calculations, and R1-ready output."""

from decimal import Decimal
from collections.abc import Sequence

from src.schemas import Citation, FinancialFact, MetricDefinition

from .models import CalculationResult, ComparisonData, ComparisonPoint
from .normalization import convert_scale


def build_comparison(
    facts: Sequence[FinancialFact],
    citations: Sequence[Citation],
    definition: MetricDefinition,
    *,
    required_companies: Sequence[str] = ("tcs", "infosys", "hcltech"),
) -> ComparisonData:
    records = list(facts)
    if not records:
        raise ValueError("comparison requires verified facts")
    if any(item.verification_status != "verified" for item in records):
        raise ValueError("comparison accepts verified facts only")
    if any(item.metric_id != definition.metric_id for item in records):
        raise ValueError("comparison cannot mix metric definitions")
    by_company: dict[str, FinancialFact] = {}
    for fact in records:
        key = fact.company_id.value
        if key in by_company:
            raise ValueError(f"multiple facts found for company {key}")
        by_company[key] = fact
    missing = [company for company in required_companies if company not in by_company]
    if missing:
        raise ValueError("missing comparison facts for: " + ", ".join(missing))
    selected = [by_company[company] for company in required_companies]
    _same(selected, "financial_period")
    _same(selected, "reporting_scope")
    _same(selected, "currency")
    _same(selected, "unit")
    _same(selected, "adjustment_basis")
    _same(selected, "accounting_basis")
    target_scale = definition.expected_scale or selected[0].scale
    citation_by_fact = {item.evidence_id: item for item in citations}
    points: list[ComparisonPoint] = []
    used_citations: list[Citation] = []
    for fact in selected:
        citation = citation_by_fact.get(fact.fact_id)
        if citation is None:
            raise ValueError(f"citation missing for fact {fact.fact_id}")
        value = fact.normalized_value
        if fact.unit != "percent":
            value = convert_scale(value, fact.scale, target_scale)
        points.append(
            ComparisonPoint(
                company_id=fact.company_id,
                company_name=citation.company_name,
                value=value,
                original_value=fact.original_value,
                fact_id=fact.fact_id,
                citation_id=citation.citation_id,
            )
        )
        used_citations.append(citation)
    first = selected[0]
    return ComparisonData(
        metric=definition,
        financial_period=first.financial_period,
        reporting_scope=first.reporting_scope,
        currency=first.currency,
        unit=first.unit,
        scale=target_scale,
        adjustment_basis=first.adjustment_basis,
        points=points,
        citations=used_citations,
    )


def calculate_difference(left: Decimal, right: Decimal, *, unit: str | None = None) -> CalculationResult:
    return CalculationResult(operation="difference", value=left - right, unit=unit)


def calculate_percentage_change(current: Decimal, previous: Decimal) -> CalculationResult:
    if previous == 0:
        raise ValueError("percentage change denominator cannot be zero")
    return CalculationResult(operation="percentage_change", value=(current - previous) / previous * Decimal(100), unit="percent")


def _same(facts: Sequence[FinancialFact], field: str) -> None:
    if len({getattr(item, field) for item in facts}) != 1:
        raise ValueError(f"comparison cannot mix {field}")
