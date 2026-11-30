from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.runtime import ApplicationServices, get_runtime_services
from src.api.runtime import _DisabledDenseRetriever, _SafeDenseRetriever
from src.api.services import ComparisonService, QuestionService
from src.financial.catalog import MetricCatalog
from src.orchestration.models import AnswerResponse, QueryRequest, SupportingEvidence
from src.schemas import Citation, FinancialFact, Provenance


def _row(company, value):
    fact = FinancialFact(
        fact_id=f"fact-{company}", metric_id="revenue", document_id=f"doc-{company}", company_id=company,
        original_metric_label="Revenue", original_value=str(value), normalized_value=Decimal(str(value)), currency="INR", unit="currency", scale="crore", financial_period="FY2025", reporting_scope="consolidated", extraction_method="structured_table+alias", verification_status="verified",
        provenance=[Provenance(document_id=f"doc-{company}", pdf_page=10, source_excerpt=f"Revenue {value}")],
    )
    return {**fact.model_dump(mode="python"), "company_name": company.upper(), "report_title": f"{company.upper()} Annual Report", "source_url": f"https://example.com/{company}.pdf"}


class _Repository:
    def __init__(self, rows): self.rows = rows; self.calls = 0
    def lookup_many(self, **kwargs):
        self.calls += 1
        return [row for row in self.rows if row["company_id"].value in kwargs["company_ids"] and row["metric_id"] in kwargs["metric_ids"] and row["financial_period"] in kwargs["financial_periods"] and row["reporting_scope"].value == kwargs["reporting_scope"]]


class _Workflow:
    def __init__(self): self.questions = []
    def run(self, request):
        request = QueryRequest.model_validate(request)
        self.questions.append(request.question)
        if "undisclosed" in request.question:
            return AnswerResponse(query_id="q", status="not_found", answer="Not found in the reports.")
        citation = Citation(citation_id="citation-evidence-1", evidence_id="evidence-1", company_id="tcs", company_name="TCS", document_id="doc-tcs", report_name="TCS Annual Report", pdf_pages=[20], printed_pages=["18"], section_path=["Governance"], source_excerpt="Responsible AI governance", source_url="https://example.com/tcs.pdf")
        evidence = SupportingEvidence(evidence_id="evidence-1", content_type="text", content="Responsible AI governance", company_id="tcs", pdf_pages=[20])
        return AnswerResponse(query_id="q", status="success", answer="Responsible AI governance [citation-evidence-1]", citations=[citation], evidence=[evidence])


def _client(rows):
    catalog = MetricCatalog.from_json()
    repository = _Repository(rows)
    workflow = _Workflow()
    services = ApplicationServices(comparison=ComparisonService(repository, catalog), questions=QuestionService(lambda: workflow), catalog=catalog)
    app = create_app()
    app.dependency_overrides[get_runtime_services] = lambda: services
    return TestClient(app), repository, workflow


def test_r1_api_returns_three_comparable_values_and_per_value_citations():
    client, repository, _ = _client([_row("tcs", 100), _row("infosys", 90), _row("hcltech", 80)])

    response = client.post("/api/comparison", json={"company_ids": ["tcs", "infosys", "hcltech"], "metric_id": "revenue", "financial_period": "FY2025", "reporting_scope": "consolidated"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert len(body["comparison"]["points"]) == len(body["comparison"]["citations"]) == 3
    assert body["comparison"]["scale"] == "crore"
    assert repository.calls == 1


def test_r1_api_reports_missing_data_without_calling_question_workflow():
    client, _, workflow = _client([_row("tcs", 100), _row("infosys", 90)])

    body = client.post("/api/comparison", json={"company_ids": ["tcs", "infosys", "hcltech"], "metric_id": "revenue", "financial_period": "FY2025", "reporting_scope": "consolidated"}).json()

    assert body["status"] == "partial"
    assert body["comparison"] is None
    assert body["missing"] == ["hcltech/revenue/FY2025"]
    assert workflow.questions == []


def test_r2_api_returns_grounded_evidence_and_exact_missing_response():
    client, _, workflow = _client([])

    grounded = client.post("/api/questions", json={"question": "How does TCS describe AI governance?"})
    missing = client.post("/api/questions", json={"question": "What is the undisclosed lunar metric?"})

    assert grounded.status_code == 200
    assert grounded.json()["citations"][0]["pdf_pages"] == [20]
    assert grounded.json()["evidence"][0]["content_type"] == "text"
    assert missing.json()["answer"] == "Not found in the reports."
    assert len(workflow.questions) == 2


def test_options_and_streamlit_entrypoint_smoke():
    client, _, _ = _client([])
    options = client.get("/api/options")

    assert options.status_code == 200
    assert options.json()["companies"] == ["tcs", "infosys", "hcltech"]
    ui = Path("frontend/app.py").read_text(encoding="utf-8")
    assert "st.plotly_chart" in ui
    assert "/api/comparison" in ui and "/api/questions" in ui


def test_dense_failure_degrades_to_empty_dense_hits_without_model_loading():
    class BrokenDense:
        def retrieve(self, *_args, **_kwargs):
            raise RuntimeError("model unavailable")

    assert _DisabledDenseRetriever().retrieve(object()) == []
    assert _SafeDenseRetriever(BrokenDense()).retrieve(object()) == []
