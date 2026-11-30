from src.financial.catalog import MetricCatalog
from src.financial.models import MetricCandidate
from src.financial.resolution import LLMResolution, SemanticMetricMatcher, resolve_candidate
from src.schemas import Provenance


def _candidate(label):
    return MetricCandidate(candidate_id="candidate-1", document_id="doc-1", company_id="tcs", source_kind="narrative", source_id="text-1", original_label=label, original_value="10", financial_period="FY2025", extraction_method="narrative_rule", provenance=[Provenance(document_id="doc-1", pdf_page=1)])


class _Embedder:
    def encode(self, texts):
        return [[1.0, 0.0] if any(term in text.casefold() for term in ("staffing strength", "headcount", "employees", "workforce")) else [0.0, 1.0] for text in texts]


class _LLM:
    def __init__(self): self.calls = 0
    def resolve(self, candidate, allowed_metric_ids):
        self.calls += 1
        assert "revenue" in allowed_metric_ids
        return LLMResolution(metric_id="client_distribution", confidence=0.9, reason="Explicit client-band count")


def test_alias_semantic_and_targeted_llm_resolution_are_bounded():
    catalog = MetricCatalog.from_json()
    alias = resolve_candidate(_candidate("Consolidated revenue from operations"), catalog)
    semantic = resolve_candidate(_candidate("staffing strength"), catalog, semantic_matcher=SemanticMetricMatcher(catalog, _Embedder(), threshold=0.8))
    llm = _LLM()
    targeted = resolve_candidate(_candidate("customers above a disclosed band"), catalog, llm_extractor=llm)

    assert (alias.metric_id, alias.mapping_method) == ("revenue", "alias")
    assert semantic.mapping_method == "semantic"
    assert (targeted.metric_id, targeted.mapping_method, llm.calls) == ("client_distribution", "llm", 1)


def test_llm_cannot_create_unknown_metric_or_low_confidence_mapping():
    catalog = MetricCatalog.from_json()
    class BadLLM:
        def resolve(self, *_): return {"metric_id": "invented", "confidence": 1}

    result = resolve_candidate(_candidate("unfamiliar index"), catalog, llm_extractor=BadLLM())
    assert result.metric_id is None and result.mapping_method == "unresolved"
