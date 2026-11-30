from datetime import date
from decimal import Decimal

from src.financial.catalog import MetricCatalog
from src.financial.models import MetricLookupResult, UnresolvedMetricTarget
from src.orchestration import CitationResolver, DeterministicGroundedGenerator, QueryAnalyzer, QueryWorkflow
from src.retrieval.models import HybridRetrievalResult
from src.schemas import Citation, Chunk, DocumentRecord, FinancialFact, Provenance, RetrievedEvidence


def _fact(company, value):
    return FinancialFact(
        fact_id=f"fact-{company}", metric_id="revenue", document_id=f"doc-{company}", company_id=company,
        original_metric_label="Revenue", original_value=str(value), normalized_value=Decimal(str(value)), currency="INR", unit="currency", scale="crore", financial_period="FY2025", reporting_scope="consolidated", extraction_method="structured_table+alias", verification_status="verified",
        provenance=[Provenance(document_id=f"doc-{company}", pdf_page=10, source_excerpt=f"Revenue {value} crore FY2025")],
    )


def _fact_citation(fact):
    return Citation(citation_id=f"citation-{fact.fact_id}", evidence_id=fact.fact_id, company_id=fact.company_id, company_name=fact.company_id.value.upper(), document_id=fact.document_id, report_name="Annual Report", pdf_pages=[10], source_excerpt=f"Revenue {fact.original_value} crore FY2025", source_url="https://example.com/report.pdf")


def _evidence(company="tcs", text="The report describes responsible AI governance and board oversight."):
    document_id = f"doc-{company}"
    source = Provenance(document_id=document_id, pdf_page=20, printed_page="18", source_excerpt=text)
    chunk = Chunk(chunk_id=f"chunk-{company}", document_id=document_id, parent_id=f"parent-{company}", company_id=company, company_name=company.upper(), report_year="FY2025", chunk_type="text", content=text, embedding_text=text, page_start=20, page_end=20, provenance=[source])
    return RetrievedEvidence(evidence_id=f"evidence-{company}", target_id="retrieval", chunk=chunk, rrf_score=0.03, retrieval_methods=["rrf"])


class _Documents:
    def get(self, document_id):
        company = document_id.removeprefix("doc-")
        return DocumentRecord(document_id=document_id, company_id=company, company_name=company.upper(), report_title=f"{company.upper()} Annual Report", report_year="FY2025", reporting_period_start=date(2024,4,1), reporting_period_end=date(2025,3,31), original_filename="report.pdf", source_url="https://example.com/report.pdf", local_file_path="report.pdf", file_sha256="a"*64, page_count=100, parser_name="combined", parser_version="1", parser_config_hash="x", ingestion_status="complete")


class _Metrics:
    def __init__(self, facts=(), missing=(), fail=False): self.facts=list(facts); self.missing=list(missing); self.fail=fail; self.calls=[]
    def __call__(self, target):
        self.calls.append(target)
        if self.fail: raise RuntimeError("database offline")
        selected = [item for item in self.facts if (not target.company_ids or item.company_id in target.company_ids)]
        return MetricLookupResult(facts=selected, unresolved_targets=self.missing, citations=[_fact_citation(item) for item in selected])


class _Retrieval:
    def __init__(self, evidence=(), fail=False): self.evidence=list(evidence); self.fail=fail; self.calls=[]
    def retrieve(self, target, **kwargs):
        self.calls.append(target)
        if self.fail: raise RuntimeError("vector service offline")
        selected = [item.model_copy(update={"target_id": target.target_id}) for item in self.evidence if not target.company_ids or item.chunk.company_id in target.company_ids]
        return HybridRetrievalResult(target_id=target.target_id, evidence=selected)


def _workflow(metrics, retrieval):
    return QueryWorkflow(analyzer=QueryAnalyzer(MetricCatalog.from_json()), metric_lookup=metrics, retrieval=retrieval, generator=DeterministicGroundedGenerator(), citation_resolver=CitationResolver(_Documents()))


def test_metric_only_query_uses_pipeline_a_without_rag():
    facts = [_fact("tcs", 100), _fact("infosys", 90), _fact("hcltech", 80)]
    metrics, retrieval = _Metrics(facts), _Retrieval()

    response = _workflow(metrics, retrieval).run("Compare consolidated revenue of TCS, Infosys and HCLTech for FY2025")

    assert response.status == "success"
    assert len(response.citations) == 3
    assert len(metrics.calls) == 1 and retrieval.calls == []


def test_qualitative_query_uses_rag_directly():
    metrics, retrieval = _Metrics(), _Retrieval([_evidence()])

    response = _workflow(metrics, retrieval).run("How does TCS describe AI governance?")

    assert response.status == "success"
    assert metrics.calls == [] and len(retrieval.calls) == 1
    assert response.citations[0].pdf_pages == [20]


def test_incomplete_metric_coverage_sends_only_missing_target_to_rag_and_returns_partial():
    missing = [UnresolvedMetricTarget(target_id="q", company_id="hcltech", metric_id="revenue", financial_period="FY2025", reason="missing")]
    metrics = _Metrics([_fact("tcs", 100), _fact("infosys", 90)], missing)
    retrieval = _Retrieval([_evidence("hcltech", "HCLTech discusses revenue performance for FY2025.")])

    response = _workflow(metrics, retrieval).run("Compare revenue of TCS, Infosys and HCLTech for FY2025")

    assert response.status == "partial"
    assert len(retrieval.calls) == 1
    assert retrieval.calls[0].company_ids == ["hcltech"]
    assert "hcltech/revenue/FY2025" in response.missing_targets[0]


def test_mixed_query_combines_structured_fact_and_narrative_evidence():
    metrics = _Metrics([_fact("tcs", 100)])
    retrieval = _Retrieval([_evidence("tcs")])

    response = _workflow(metrics, retrieval).run("How does TCS strategy relate to revenue in FY2025?")

    assert response.status == "success"
    assert {item.evidence_id for item in response.citations} == {"fact-tcs", "evidence-tcs"}
    assert len(metrics.calls) == len(retrieval.calls) == 1


def test_requested_calculation_is_decimal_and_deterministic():
    response = _workflow(
        _Metrics([_fact("tcs", 100), _fact("infosys", 90)]), _Retrieval()
    ).run("What is the difference in revenue between TCS and Infosys for FY2025?")

    assert response.status == "success"
    assert "calculated difference is 10" in response.answer
    assert len(response.citations) == 2


def test_unanswerable_and_system_failure_are_distinct():
    not_found = _workflow(_Metrics(), _Retrieval()).run("How does Infosys discuss an undisclosed lunar mining strategy?")
    failed = _workflow(_Metrics(), _Retrieval(fail=True)).run("How does Infosys describe AI governance?")

    assert (not_found.status, not_found.answer) == ("not_found", "Not found in the reports.")
    assert failed.status == "system_error"
    assert failed.answer != "Not found in the reports."
    assert "vector service offline" in failed.system_errors[0]


def test_bad_retrieval_citation_is_dropped_while_valid_fact_returns_partial():
    class BrokenResolver:
        def resolve(self, _evidence):
            raise LookupError("document metadata missing")

    metrics = _Metrics([_fact("tcs", 100)])
    retrieval = _Retrieval([_evidence("tcs")])
    workflow = QueryWorkflow(
        analyzer=QueryAnalyzer(MetricCatalog.from_json()),
        metric_lookup=metrics,
        retrieval=retrieval,
        generator=DeterministicGroundedGenerator(),
        citation_resolver=BrokenResolver(),
    )

    response = workflow.run("How does TCS strategy relate to revenue in FY2025?")

    assert response.status == "partial"
    assert {item.evidence_id for item in response.citations} == {"fact-tcs"}
    assert {item.evidence_id for item in response.evidence} == {"fact-tcs"}
    assert "citation_resolution" in response.system_errors[0]


def test_three_company_difference_is_not_silently_computed_from_first_two():
    facts = [_fact("tcs", 100), _fact("infosys", 90), _fact("hcltech", 80)]

    response = _workflow(_Metrics(facts), _Retrieval()).run(
        "What is the difference in revenue among TCS, Infosys and HCLTech for FY2025?"
    )

    assert response.status == "partial"
    assert "calculated difference" not in response.answer
    assert any("exactly two" in item for item in response.missing_targets)
