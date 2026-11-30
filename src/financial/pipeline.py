"""Unified financial candidate extraction, resolution, validation, and storage."""

from hashlib import sha256
from typing import Protocol

from src.schemas import FinancialFact, ParsedDocument

from .catalog import MetricCatalog
from .extraction import extract_metric_candidates
from .models import CandidateResolution, ExtractionResult
from .normalization import normalize_period, normalize_value
from .resolution import SemanticMetricMatcher, StructuredLLMExtractor, resolve_candidate


class FactWriter(Protocol):
    def upsert_definition(self, metric) -> None: ...
    def insert_fact(self, fact: FinancialFact) -> None: ...
    def upsert_candidate_resolution(self, resolution: CandidateResolution, status: str) -> None: ...


def extract_financial_facts(
    document: ParsedDocument,
    catalog: MetricCatalog,
    *,
    semantic_matcher: SemanticMetricMatcher | None = None,
    llm_extractor: StructuredLLMExtractor | None = None,
) -> ExtractionResult:
    facts: list[FinancialFact] = []
    resolved: list[CandidateResolution] = []
    unresolved: list[CandidateResolution] = []
    rejected: list[CandidateResolution] = []
    for candidate in extract_metric_candidates(document, catalog):
        resolution = resolve_candidate(candidate, catalog, semantic_matcher=semantic_matcher, llm_extractor=llm_extractor)
        if resolution.metric_id is None:
            unresolved.append(resolution)
            continue
        definition = catalog.by_id[resolution.metric_id]
        period = normalize_period(candidate.financial_period) or normalize_period(document.document.report_year)
        missing_metadata = []
        if definition.expected_currency and candidate.currency is None:
            missing_metadata.append("currency")
        if definition.expected_unit and candidate.unit is None:
            missing_metadata.append("unit")
        if definition.expected_scale and candidate.scale is None:
            missing_metadata.append("scale")
        if missing_metadata:
            rejected.append(
                resolution.model_copy(
                    update={
                        "reason": "explicit source metadata is absent: "
                        + ", ".join(missing_metadata)
                    }
                )
            )
            continue
        try:
            normalized = normalize_value(
                candidate.original_value,
                currency=candidate.currency,
                unit=candidate.unit,
                scale=candidate.scale,
                target_scale=definition.expected_scale,
            )
        except ValueError as exc:
            rejected.append(resolution.model_copy(update={"reason": str(exc)}))
            continue
        if not period:
            rejected.append(resolution.model_copy(update={"reason": "financial period is absent"}))
            continue
        if definition.expected_currency and normalized.currency and definition.expected_currency != normalized.currency:
            rejected.append(resolution.model_copy(update={"reason": "currency conflicts with metric definition"}))
            continue
        if definition.expected_unit and normalized.unit != definition.expected_unit:
            rejected.append(resolution.model_copy(update={"reason": "unit conflicts with metric definition"}))
            continue
        status = (
            "verified"
            if candidate.source_kind == "table"
            and candidate.source_verification_status == "verified_structure"
            and candidate.reporting_scope.value != "unknown"
            else "candidate"
        )
        identity = "\x1f".join([candidate.candidate_id, resolution.metric_id, period, candidate.reporting_scope.value, candidate.adjustment_basis or ""])
        facts.append(
            FinancialFact(
                fact_id=f"fact-{sha256(identity.encode()).hexdigest()[:24]}",
                metric_id=resolution.metric_id,
                document_id=candidate.document_id,
                company_id=candidate.company_id,
                source_chunk_id=candidate.source_chunk_id,
                original_metric_label=candidate.original_label,
                original_value=candidate.original_value,
                normalized_value=normalized.value,
                currency=normalized.currency,
                unit=normalized.unit,
                scale=normalized.scale,
                financial_period=period,
                period_start=candidate.period_start,
                period_end=candidate.period_end,
                reporting_scope=candidate.reporting_scope,
                accounting_basis=candidate.accounting_basis,
                adjustment_basis=candidate.adjustment_basis,
                extraction_method=f"{candidate.extraction_method}+{resolution.mapping_method}",
                verification_status=status,
                provenance=candidate.provenance,
            )
        )
        resolved.append(resolution)
    return ExtractionResult(facts=facts, resolved_candidates=resolved, unresolved_candidates=unresolved, rejected_candidates=rejected)


def persist_extraction(result: ExtractionResult, catalog: MetricCatalog, repository: FactWriter) -> tuple[int, int, int]:
    for definition in catalog.definitions:
        repository.upsert_definition(definition)
    for fact in result.facts:
        repository.insert_fact(fact)
    for resolution in result.resolved_candidates:
        repository.upsert_candidate_resolution(resolution, "resolved")
    for resolution in result.unresolved_candidates:
        repository.upsert_candidate_resolution(resolution, "unresolved")
    for resolution in result.rejected_candidates:
        repository.upsert_candidate_resolution(resolution, "rejected")
    candidate_count = len(result.resolved_candidates) + len(result.unresolved_candidates) + len(result.rejected_candidates)
    return len(catalog.definitions), len(result.facts), candidate_count
