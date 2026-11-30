"""Typed LangGraph state; service payloads are Pydantic models."""

from typing import TypedDict

from src.financial.models import CalculationResult, MetricLookupResult, UnresolvedMetricTarget
from src.retrieval.models import HybridRetrievalResult
from src.schemas import Citation, FinancialFact, RetrievedEvidence

from .models import AnswerResponse, GroundedDraft, QueryPlan, QueryRequest


class QueryState(TypedDict, total=False):
    request: QueryRequest
    plan: QueryPlan
    metric_result: MetricLookupResult
    unresolved_targets: list[UnresolvedMetricTarget]
    rag_results: list[HybridRetrievalResult]
    facts: list[FinancialFact]
    retrieved_evidence: list[RetrievedEvidence]
    citations: list[Citation]
    calculations: list[CalculationResult]
    evidence_sufficient: bool
    draft: GroundedDraft
    response: AnswerResponse
    system_errors: list[str]
