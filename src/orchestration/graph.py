"""Bounded two-pipeline LangGraph query orchestration."""

from collections.abc import Callable
from typing import Any, Protocol

from langgraph.graph import END, START, StateGraph

from src.financial.comparison import calculate_difference, calculate_percentage_change
from src.financial.models import (
    CalculationResult,
    MetricLookupResult,
    MetricLookupTarget,
    UnresolvedMetricTarget,
)
from src.retrieval.models import HybridRetrievalResult
from src.schemas import RetrievalTarget

from .analysis import QueryAnalyzer
from .citations import CitationResolver
from .generation import GroundedGenerator, render_draft, validate_draft
from .models import AnswerResponse, GroundedDraft, QueryPlan, QueryRequest, SupportingEvidence
from .state import QueryState


NOT_FOUND = "Not found in the reports."


class MetricLookupService(Protocol):
    def __call__(self, target: MetricLookupTarget) -> MetricLookupResult: ...


class RetrievalService(Protocol):
    def retrieve(self, target: RetrievalTarget, **kwargs: Any) -> HybridRetrievalResult: ...


class QueryWorkflow:
    def __init__(
        self,
        *,
        analyzer: QueryAnalyzer,
        metric_lookup: MetricLookupService,
        retrieval: RetrievalService,
        generator: GroundedGenerator,
        citation_resolver: CitationResolver,
    ) -> None:
        self.analyzer = analyzer
        self.metric_lookup = metric_lookup
        self.retrieval = retrieval
        self.generator = generator
        self.citation_resolver = citation_resolver
        self.graph = self._build().compile()

    def run(self, request: QueryRequest | dict[str, Any] | str) -> AnswerResponse:
        if isinstance(request, str):
            validated = QueryRequest(question=request)
        else:
            validated = QueryRequest.model_validate(request)
        state = self.graph.invoke({"request": validated, "system_errors": []})
        return AnswerResponse.model_validate(state["response"])

    def _build(self) -> StateGraph:
        graph = StateGraph(QueryState)
        graph.add_node("analyze", self._analyze)
        graph.add_node("metric_lookup", self._metric_lookup)
        graph.add_node("coverage", self._coverage)
        graph.add_node("rag", self._rag)
        graph.add_node("merge", self._merge)
        graph.add_node("calculate", self._calculate)
        graph.add_node("sufficiency", self._sufficiency)
        graph.add_node("generate", self._generate)
        graph.add_node("validate", self._validate)
        graph.add_node("not_found", self._not_found)
        graph.add_node("system_failure", self._system_failure)
        graph.add_edge(START, "analyze")
        graph.add_conditional_edges("analyze", self._after_analyze, {"metric": "metric_lookup", "rag": "rag", "error": "system_failure"})
        graph.add_edge("metric_lookup", "coverage")
        graph.add_conditional_edges("coverage", self._after_coverage, {"rag": "rag", "merge": "merge"})
        graph.add_edge("rag", "merge")
        graph.add_edge("merge", "calculate")
        graph.add_edge("calculate", "sufficiency")
        graph.add_conditional_edges("sufficiency", self._after_sufficiency, {"generate": "generate", "not_found": "not_found", "error": "system_failure"})
        graph.add_edge("generate", "validate")
        graph.add_edge("validate", END)
        graph.add_edge("not_found", END)
        graph.add_edge("system_failure", END)
        return graph

    def _analyze(self, state: QueryState) -> dict:
        try:
            return {"plan": QueryPlan.model_validate(self.analyzer.analyze(QueryRequest.model_validate(state["request"])))}
        except Exception as exc:
            return {"system_errors": [*state.get("system_errors", []), f"query_analysis: {type(exc).__name__}: {exc}"]}

    @staticmethod
    def _after_analyze(state: QueryState) -> str:
        if "plan" not in state:
            return "error"
        return "rag" if state["plan"].intent == "qualitative" else "metric"

    def _metric_lookup(self, state: QueryState) -> dict:
        plan = state["plan"]
        if not plan.metric_ids:
            unresolved = [UnresolvedMetricTarget(target_id=plan.query_id, reason="No canonical metric identified")]
            return {"metric_result": MetricLookupResult(unresolved_targets=unresolved)}
        target = MetricLookupTarget(
            target_id=plan.query_id,
            company_ids=plan.company_ids,
            metric_ids=plan.metric_ids,
            financial_periods=plan.financial_periods,
            reporting_scope=plan.reporting_scope,
        )
        try:
            result = MetricLookupResult.model_validate(self.metric_lookup(target))
            return {"metric_result": result}
        except Exception as exc:
            return {
                "metric_result": MetricLookupResult(),
                "system_errors": [*state.get("system_errors", []), f"metric_lookup: {type(exc).__name__}: {exc}"],
            }

    @staticmethod
    def _coverage(state: QueryState) -> dict:
        return {"unresolved_targets": list(state.get("metric_result", MetricLookupResult()).unresolved_targets)}

    @staticmethod
    def _after_coverage(state: QueryState) -> str:
        plan = state["plan"]
        return "rag" if plan.intent == "mixed" or state.get("unresolved_targets") else "merge"

    def _rag(self, state: QueryState) -> dict:
        plan = state["plan"]
        requests: list[RetrievalTarget] = []
        if plan.intent in {"qualitative", "mixed"}:
            requests.append(
                RetrievalTarget(
                    target_id=f"{plan.query_id}-qualitative",
                    query=plan.question,
                    company_ids=plan.company_ids,
                    report_years=plan.financial_periods,
                    reporting_scope=plan.reporting_scope,
                )
            )
        for index, missing in enumerate(state.get("unresolved_targets", [])):
            query = " ".join(filter(None, [missing.metric_id, missing.company_id.value if missing.company_id else None, missing.financial_period])) or plan.question
            requests.append(
                RetrievalTarget(
                    target_id=f"{plan.query_id}-missing-{index}",
                    query=query,
                    company_ids=[missing.company_id] if missing.company_id else plan.company_ids,
                    report_years=[missing.financial_period] if missing.financial_period else plan.financial_periods,
                    metric_names=[missing.metric_id] if missing.metric_id else plan.metric_ids,
                    reporting_scope=plan.reporting_scope,
                )
            )
        unique = {item.model_dump_json(): item for item in requests}
        results: list[HybridRetrievalResult] = []
        errors = list(state.get("system_errors", []))
        for request in list(unique.values())[:12]:
            try:
                results.append(HybridRetrievalResult.model_validate(self.retrieval.retrieve(request, financial_periods=request.report_years)))
            except Exception as exc:
                errors.append(f"rag_retrieval: {type(exc).__name__}: {exc}")
        return {"rag_results": results, "system_errors": errors}

    def _merge(self, state: QueryState) -> dict:
        metric = state.get("metric_result", MetricLookupResult())
        facts = list({item.fact_id: item for item in metric.facts}.values())
        fact_chunks = {item.source_chunk_id for item in facts if item.source_chunk_id}
        candidates = []
        for result in state.get("rag_results", []):
            candidates.extend(item for item in result.evidence if item.chunk.chunk_id not in fact_chunks)
        candidates = list({item.evidence_id: item for item in candidates}.values())
        retrieved = []
        citations = list({item.citation_id: item for item in metric.citations}.values())
        errors = list(state.get("system_errors", []))
        for item in candidates:
            try:
                citation = self.citation_resolver.resolve(item)
                retrieved.append(item)
                if citation.citation_id not in {existing.citation_id for existing in citations}:
                    citations.append(citation)
            except Exception as exc:
                errors.append(f"citation_resolution: {type(exc).__name__}: {exc}")
        return {"facts": facts, "retrieved_evidence": retrieved, "citations": citations, "system_errors": errors}

    @staticmethod
    def _calculate(state: QueryState) -> dict:
        plan = state["plan"]
        facts = state.get("facts", [])
        calculations: list[CalculationResult] = []
        unresolved = list(state.get("unresolved_targets", []))
        if plan.calculation and len(facts) == 2:
            comparable = all(
                getattr(facts[0], field) == getattr(facts[1], field)
                for field in ("metric_id", "financial_period", "currency", "unit", "scale", "reporting_scope", "adjustment_basis")
            )
            if comparable:
                try:
                    calculations.append(
                        calculate_percentage_change(facts[0].normalized_value, facts[1].normalized_value)
                        if plan.calculation == "percentage_change"
                        else calculate_difference(facts[0].normalized_value, facts[1].normalized_value, unit=facts[0].unit)
                    )
                except ValueError as exc:
                    unresolved.append(UnresolvedMetricTarget(target_id=plan.query_id, reason=str(exc)))
            else:
                unresolved.append(UnresolvedMetricTarget(target_id=plan.query_id, reason="Requested calculation has incompatible facts"))
        elif plan.calculation:
            unresolved.append(
                UnresolvedMetricTarget(
                    target_id=plan.query_id,
                    reason="Requested calculation requires exactly two compatible facts",
                )
            )
        return {"calculations": calculations, "unresolved_targets": unresolved}

    @staticmethod
    def _sufficiency(state: QueryState) -> dict:
        return {"evidence_sufficient": bool(state.get("facts") or state.get("retrieved_evidence"))}

    @staticmethod
    def _after_sufficiency(state: QueryState) -> str:
        if state.get("evidence_sufficient"):
            return "generate"
        return "error" if state.get("system_errors") else "not_found"

    def _generate(self, state: QueryState) -> dict:
        try:
            draft = GroundedDraft.model_validate(
                self.generator.generate(
                    state["plan"], state.get("facts", []), state.get("retrieved_evidence", []), state.get("calculations", [])
                )
            )
            if not draft.claims:
                raise ValueError("generator returned no supported claims")
            return {"draft": draft}
        except Exception as exc:
            return {"system_errors": [*state.get("system_errors", []), f"answer_generation: {type(exc).__name__}: {exc}"]}

    @staticmethod
    def _validate(state: QueryState) -> dict:
        plan = state["plan"]
        if "draft" not in state:
            return {"response": AnswerResponse(query_id=plan.query_id, status="system_error", answer="Unable to complete the request due to a system failure.", system_errors=state.get("system_errors", []))}
        try:
            validate_draft(state["draft"], state.get("facts", []), state.get("retrieved_evidence", []), state.get("calculations", []))
            citations_by_evidence = {item.evidence_id: item for item in state.get("citations", [])}
            used_ids = list(dict.fromkeys(identifier for claim in state["draft"].claims for identifier in claim.evidence_ids))
            missing_citations = [item for item in used_ids if item not in citations_by_evidence]
            if missing_citations:
                raise ValueError("trusted citation metadata is missing")
            used = [citations_by_evidence[item] for item in used_ids]
            facts_by_id = {item.fact_id: item for item in state.get("facts", [])}
            retrieved_by_id = {item.evidence_id: item for item in state.get("retrieved_evidence", [])}
            supporting: list[SupportingEvidence] = []
            for evidence_id in used_ids:
                citation = citations_by_evidence[evidence_id]
                if evidence_id in facts_by_id:
                    fact = facts_by_id[evidence_id]
                    supporting.append(SupportingEvidence(evidence_id=evidence_id, content_type="fact", content=f"{fact.original_metric_label}: {fact.original_value}", company_id=fact.company_id, pdf_pages=citation.pdf_pages))
                elif evidence_id in retrieved_by_id:
                    item = retrieved_by_id[evidence_id]
                    supporting.append(SupportingEvidence(evidence_id=evidence_id, content_type=item.chunk.chunk_type, content=item.chunk.content, company_id=item.chunk.company_id, pdf_pages=citation.pdf_pages, table_id=item.chunk.table_id, asset_path=str(item.chunk.metadata.get("asset_path")) if item.chunk.metadata.get("asset_path") else None))
            answer = render_draft(state["draft"], {key: value.citation_id for key, value in citations_by_evidence.items()})
            missing = [_missing_label(item) for item in state.get("unresolved_targets", [])]
            status = "partial" if missing or state.get("system_errors") else "success"
            if missing:
                answer += "\nNot found in the reports for: " + "; ".join(missing) + "."
            return {"response": AnswerResponse(query_id=plan.query_id, status=status, answer=answer, citations=used, evidence=supporting, missing_targets=missing, system_errors=state.get("system_errors", []))}
        except Exception as exc:
            errors = [*state.get("system_errors", []), f"response_validation: {type(exc).__name__}: {exc}"]
            return {"response": AnswerResponse(query_id=plan.query_id, status="system_error", answer="Unable to complete the request due to a system failure.", system_errors=errors)}

    @staticmethod
    def _not_found(state: QueryState) -> dict:
        plan = state["plan"]
        return {"response": AnswerResponse(query_id=plan.query_id, status="not_found", answer=NOT_FOUND, missing_targets=[_missing_label(item) for item in state.get("unresolved_targets", [])])}

    @staticmethod
    def _system_failure(state: QueryState) -> dict:
        query_id = state.get("plan").query_id if state.get("plan") else "query-error"
        return {"response": AnswerResponse(query_id=query_id, status="system_error", answer="Unable to complete the request due to a system failure.", system_errors=state.get("system_errors", []))}


def _missing_label(item: UnresolvedMetricTarget) -> str:
    return "/".join(filter(None, [item.company_id.value if item.company_id else None, item.metric_id, item.financial_period, item.reason]))
