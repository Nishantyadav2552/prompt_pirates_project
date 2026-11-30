"""Parameterized multi-target metric lookup with resolvable citations."""

from itertools import product
from typing import Any, Protocol

from src.schemas import Citation, CompanyId, FinancialFact

from .models import MetricLookupResult, MetricLookupTarget, UnresolvedMetricTarget


class MetricReader(Protocol):
    def lookup_many(self, **kwargs: Any) -> list[dict[str, Any]]: ...


def lookup_metrics(target: MetricLookupTarget, repository: MetricReader) -> MetricLookupResult:
    rows = repository.lookup_many(
        company_ids=[item.value for item in target.company_ids],
        metric_ids=target.metric_ids,
        financial_periods=target.financial_periods,
        reporting_scope=target.reporting_scope.value if target.reporting_scope else None,
        adjustment_basis=target.adjustment_basis,
        verified_only=True,
    )
    fact_fields = set(FinancialFact.model_fields)
    facts = [FinancialFact.model_validate({key: value for key, value in row.items() if key in fact_fields}) for row in rows]
    citations = [_citation(row, fact) for row, fact in zip(rows, facts, strict=True)]
    found = {(fact.company_id.value, fact.metric_id, fact.financial_period) for fact in facts}
    companies = [item.value for item in target.company_ids] or [item.value for item in CompanyId]
    metrics: list[str | None] = target.metric_ids or sorted({fact.metric_id for fact in facts}) or [None]
    periods: list[str | None] = target.financial_periods or sorted({fact.financial_period for fact in facts}) or [None]
    unresolved = [
        UnresolvedMetricTarget(
            target_id=target.target_id,
            company_id=company,
            metric_id=metric,
            financial_period=period,
            reason="No verified compatible fact found in the reports",
        )
        for company, metric, period in product(companies, metrics, periods)
        if (company, metric, period) not in found
    ]
    return MetricLookupResult(facts=facts, unresolved_targets=unresolved, citations=citations)


def _citation(row: dict[str, Any], fact: FinancialFact) -> Citation:
    pages = list(dict.fromkeys(item.pdf_page for item in fact.provenance))
    printed = list(dict.fromkeys(item.printed_page for item in fact.provenance if item.printed_page))
    section_path = next((item.section_path for item in fact.provenance if item.section_path), [])
    excerpt = next((item.source_excerpt for item in fact.provenance if item.source_excerpt), None)
    return Citation(
        citation_id=f"citation-{fact.fact_id}",
        evidence_id=fact.fact_id,
        company_id=fact.company_id,
        company_name=row["company_name"],
        document_id=fact.document_id,
        report_name=row["report_title"],
        pdf_pages=pages,
        printed_pages=printed,
        section_path=section_path,
        source_excerpt=excerpt or f"{fact.original_metric_label}: {fact.original_value}",
        source_url=str(row["source_url"]) if row.get("source_url") else None,
    )
