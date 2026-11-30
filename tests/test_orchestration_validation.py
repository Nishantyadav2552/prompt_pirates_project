from decimal import Decimal

import pytest

from src.orchestration.generation import DeterministicGroundedGenerator, validate_draft
from src.orchestration.models import GeneratedClaim, GroundedDraft, QueryPlan
from src.schemas import Chunk, FinancialFact, Provenance, RetrievedEvidence


def _fact():
    return FinancialFact(
        fact_id="fact-profit",
        metric_id="net_profit",
        document_id="doc-tcs",
        company_id="tcs",
        original_metric_label="Net profit",
        original_value="(250)",
        normalized_value=Decimal("-250"),
        currency="INR",
        unit="currency",
        scale="crore",
        financial_period="FY2025",
        reporting_scope="consolidated",
        extraction_method="structured_table+alias",
        verification_status="verified",
        provenance=[Provenance(document_id="doc-tcs", pdf_page=1)],
    )


def test_rejects_unrelated_nonnumeric_claim_even_with_valid_evidence_id():
    draft = GroundedDraft(
        claims=[
            GeneratedClaim(
                text="TCS leads quantum computing.", evidence_ids=["fact-profit"]
            )
        ]
    )

    with pytest.raises(ValueError, match="meaningful overlap"):
        validate_draft(draft, [_fact()], [], [])


def test_rejects_positive_inversion_of_accounting_parentheses():
    draft = GroundedDraft(
        claims=[
            GeneratedClaim(
                text="Net profit was positive 250 crore.",
                evidence_ids=["fact-profit"],
            )
        ]
    )

    with pytest.raises(ValueError, match="unsupported numeric"):
        validate_draft(draft, [_fact()], [], [])


def test_rejects_wrong_currency_and_sign_words_without_relying_on_digits():
    wrong_currency = GroundedDraft(
        claims=[GeneratedClaim(text="Net profit was -250 USD.", evidence_ids=["fact-profit"])]
    )
    wrong_sign = GroundedDraft(
        claims=[GeneratedClaim(text="Net profit was positive.", evidence_ids=["fact-profit"])]
    )

    with pytest.raises(ValueError, match="financial context"):
        validate_draft(wrong_currency, [_fact()], [], [])
    with pytest.raises(ValueError, match="reverses"):
        validate_draft(wrong_sign, [_fact()], [], [])


def test_one_generic_overlap_token_is_not_enough_to_ground_claim():
    draft = GroundedDraft(
        claims=[GeneratedClaim(text="Profit enables quantum supremacy.", evidence_ids=["fact-profit"])]
    )

    with pytest.raises(ValueError, match="meaningful overlap"):
        validate_draft(draft, [_fact()], [], [])


def test_provenance_excerpt_is_valid_numeric_evidence():
    excerpt = "Revenue grew 12.5% in FY2025."
    source = Provenance(
        document_id="doc-tcs", pdf_page=2, source_excerpt=excerpt
    )
    chunk = Chunk(
        chunk_id="chunk-1",
        document_id="doc-tcs",
        parent_id="parent-1",
        company_id="tcs",
        company_name="TCS",
        report_year="FY2025",
        chunk_type="text",
        content="Revenue grew during the year.",
        embedding_text="Revenue grew during the year.",
        page_start=2,
        page_end=2,
        provenance=[source],
    )
    evidence = RetrievedEvidence(
        evidence_id="evidence-1",
        target_id="target-1",
        chunk=chunk,
        rrf_score=0.1,
        retrieval_methods=["rrf"],
    )
    plan = QueryPlan(
        query_id="query-1", question="What was revenue growth?", intent="qualitative"
    )
    draft = DeterministicGroundedGenerator().generate(plan, [], [evidence], [])

    validate_draft(draft, [], [evidence], [])
