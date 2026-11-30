from decimal import Decimal

import pytest

from src.financial.catalog import MetricCatalog
from src.financial.comparison import build_comparison, calculate_percentage_change
from src.financial.lookup import lookup_metrics
from src.financial.models import MetricLookupTarget
from src.schemas import FinancialFact, Provenance


def _row(company, value, *, scope="consolidated", period="FY2025", scale="crore"):
    fact = FinancialFact(fact_id=f"fact-{company}", metric_id="revenue", document_id=f"doc-{company}", company_id=company, original_metric_label="Revenue from operations", original_value=str(value), normalized_value=Decimal(str(value)), currency="INR", unit="currency", scale=scale, financial_period=period, reporting_scope=scope, extraction_method="structured_table+alias", verification_status="verified", provenance=[Provenance(document_id=f"doc-{company}", pdf_page=10, printed_page="8", source_excerpt=f"Revenue {value}")])
    return {**fact.model_dump(mode="python"), "company_name": company.upper(), "report_title": f"{company.upper()} Annual Report", "source_url": f"https://example.com/{company}.pdf"}


class _Repository:
    def __init__(self, rows): self.rows = rows; self.kwargs = None
    def lookup_many(self, **kwargs):
        self.kwargs = kwargs
        return [row for row in self.rows if (not kwargs["company_ids"] or row["company_id"].value in kwargs["company_ids"]) and (not kwargs["metric_ids"] or row["metric_id"] in kwargs["metric_ids"]) and (not kwargs["financial_periods"] or row["financial_period"] in kwargs["financial_periods"])]


def test_parameterized_multi_company_lookup_returns_facts_missing_targets_and_citations():
    repository = _Repository([_row("tcs", 100), _row("infosys", 90)])
    result = lookup_metrics(MetricLookupTarget(target_id="r1", company_ids=["tcs", "infosys", "hcltech"], metric_ids=["revenue"], financial_periods=["FY2025"], reporting_scope="consolidated"), repository)

    assert len(result.facts) == 2
    assert [(item.company_id.value, item.metric_id) for item in result.unresolved_targets] == [("hcltech", "revenue")]
    assert all(item.pdf_pages == [10] and item.evidence_id.startswith("fact-") for item in result.citations)
    assert repository.kwargs["verified_only"] is True


def test_comparison_is_decimal_citation_ready_and_rejects_incompatible_scope():
    rows = [_row("tcs", 100), _row("infosys", 90), _row("hcltech", 80)]
    lookup = lookup_metrics(MetricLookupTarget(target_id="r1", company_ids=["tcs", "infosys", "hcltech"], metric_ids=["revenue"], financial_periods=["FY2025"], reporting_scope="consolidated"), _Repository(rows))
    definition = MetricCatalog.from_json().by_id["revenue"]
    comparison = build_comparison(lookup.facts, lookup.citations, definition)

    assert [item.company_id.value for item in comparison.points] == ["tcs", "infosys", "hcltech"]
    assert all(isinstance(item.value, Decimal) and item.citation_id for item in comparison.points)
    incompatible = list(lookup.facts)
    incompatible[2] = incompatible[2].model_copy(update={"reporting_scope": "standalone"})
    with pytest.raises(ValueError, match="reporting_scope"):
        build_comparison(incompatible, lookup.citations, definition)


def test_deterministic_percentage_change_rejects_zero_denominator():
    assert calculate_percentage_change(Decimal("110"), Decimal("100")).value == Decimal("10.0")
    with pytest.raises(ValueError, match="denominator"):
        calculate_percentage_change(Decimal("1"), Decimal("0"))


def test_empty_lookup_still_returns_unresolved_targets_for_optional_dimensions():
    no_period = lookup_metrics(
        MetricLookupTarget(
            target_id="missing-period", company_ids=["tcs"], metric_ids=["revenue"]
        ),
        _Repository([]),
    )
    no_company = lookup_metrics(
        MetricLookupTarget(
            target_id="missing-company",
            metric_ids=["revenue"],
            financial_periods=["FY2025"],
        ),
        _Repository([]),
    )

    assert len(no_period.unresolved_targets) == 1
    assert no_period.unresolved_targets[0].financial_period is None
    assert [item.company_id.value for item in no_company.unresolved_targets] == [
        "tcs",
        "infosys",
        "hcltech",
    ]
