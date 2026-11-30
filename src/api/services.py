"""Thin API services that reuse financial and orchestration implementations."""

from typing import Protocol

from src.financial.catalog import MetricCatalog
from src.financial.comparison import build_comparison
from src.financial.lookup import lookup_metrics
from src.financial.models import MetricLookupTarget
from src.orchestration.models import AnswerResponse, QueryRequest
from src.schemas import CompanyId

from .models import ComparisonRequest, ComparisonResponse, MetricOption, OptionsResponse


class WorkflowRunner(Protocol):
    def run(self, request: QueryRequest | dict | str) -> AnswerResponse: ...


class ComparisonService:
    def __init__(self, repository, catalog: MetricCatalog) -> None:
        self.repository = repository
        self.catalog = catalog

    def compare(self, request: ComparisonRequest) -> ComparisonResponse:
        definition = self.catalog.by_id.get(request.metric_id)
        if definition is None:
            return ComparisonResponse(status="empty", message="Unknown metric definition.", missing=[request.metric_id])
        lookup = lookup_metrics(
            MetricLookupTarget(
                target_id="api-comparison",
                company_ids=request.company_ids,
                metric_ids=[request.metric_id],
                financial_periods=[request.financial_period],
                reporting_scope=request.reporting_scope,
                adjustment_basis=request.adjustment_basis,
            ),
            self.repository,
        )
        missing = ["/".join(filter(None, [item.company_id.value if item.company_id else None, item.metric_id, item.financial_period])) for item in lookup.unresolved_targets]
        if not lookup.facts:
            return ComparisonResponse(status="empty", citations=lookup.citations, missing=missing, message="No verified compatible facts were found.")
        if missing:
            return ComparisonResponse(status="partial", facts=lookup.facts, citations=lookup.citations, missing=missing, message="Comparison is incomplete; no chart was generated.")
        try:
            comparison = build_comparison(
                lookup.facts,
                lookup.citations,
                definition,
                required_companies=[item.value for item in request.company_ids],
            )
        except ValueError as exc:
            return ComparisonResponse(status="incompatible", facts=lookup.facts, citations=lookup.citations, message=str(exc))
        return ComparisonResponse(status="success", comparison=comparison, facts=lookup.facts, citations=lookup.citations)


class QuestionService:
    def __init__(self, workflow_factory) -> None:
        self.workflow_factory = workflow_factory
        self._workflow: WorkflowRunner | None = None

    def ask(self, request: QueryRequest) -> AnswerResponse:
        if self._workflow is None:
            self._workflow = self.workflow_factory()
        return self._workflow.run(request)


def options(catalog: MetricCatalog) -> OptionsResponse:
    return OptionsResponse(
        companies=list(CompanyId),
        metrics=[MetricOption(metric_id=item.metric_id, canonical_name=item.canonical_name, aliases=item.aliases) for item in catalog.definitions],
    )
