from src.retrieval.sparse import BM25Index, tokenize
from src.schemas import Chunk, Provenance, RetrievalTarget


def _chunk(
    chunk_id: str,
    text: str,
    *,
    company="tcs",
    year="FY2025",
    chunk_type="text",
    scope="consolidated",
    period="FY2025",
    document_id=None,
):
    document_id = document_id or f"doc-{company}-{year}"
    return Chunk(
        chunk_id=chunk_id,
        document_id=document_id,
        parent_id=f"parent-{chunk_id}",
        company_id=company,
        company_name=company.upper(),
        report_year=year,
        chunk_type=chunk_type,
        content=text,
        embedding_text=text,
        page_start=4,
        page_end=4,
        table_id=f"table-{chunk_id}" if chunk_type == "table" else None,
        reporting_scope=scope,
        provenance=[Provenance(document_id=document_id, pdf_page=4, source_excerpt=text)],
        metadata={"financial_periods": period},
    )


def _corpus():
    return [
        _chunk("tcs-revenue", "Revenue from operations increased during FY2025", chunk_type="table"),
        _chunk("infy-revenue", "Consolidated revenue and operating margin FY2025", company="infosys", chunk_type="table"),
        _chunk("hcl-ai", "Responsible artificial intelligence governance and oversight", company="hcltech", period="FY2024"),
        _chunk("tcs-people", "Employee learning and talent development programs"),
        _chunk("tcs-old", "Revenue from operations during FY2024", year="FY2024", period="FY2024"),
    ]


def test_financial_query_ranks_exact_keyword_evidence():
    hits = BM25Index(_corpus()).search(
        RetrievalTarget(target_id="q1", query="revenue operations", company_ids=["tcs"])
    )

    assert [hit.chunk_id for hit in hits[:2]] == ["tcs-old", "tcs-revenue"]
    assert all(hit.method == "bm25" for hit in hits)
    assert [hit.rank for hit in hits] == list(range(1, len(hits) + 1))


def test_qualitative_query_and_all_metadata_filters():
    index = BM25Index(_corpus())
    qualitative = index.search(
        RetrievalTarget(
            target_id="q2",
            query="artificial intelligence governance",
            company_ids=["hcltech"],
            report_years=["FY2025"],
            chunk_types=["text"],
            reporting_scope="consolidated",
        ),
        financial_periods=["FY2024"],
        document_ids=["doc-hcltech-FY2025"],
    )
    excluded = index.search(
        RetrievalTarget(target_id="q3", query="revenue", company_ids=["tcs"]),
        financial_periods=["FY2026"],
    )

    assert [hit.chunk_id for hit in qualitative] == ["hcl-ai"]
    assert excluded == []


def test_rebuild_is_idempotent_versioned_and_rejects_duplicate_ids():
    corpus = _corpus()
    index = BM25Index(corpus)
    first_version = index.version

    assert index.rebuild(reversed(corpus)) == first_version
    assert index.chunk_ids == tuple(sorted(chunk.chunk_id for chunk in corpus))

    try:
        index.rebuild([corpus[0], corpus[0]])
    except ValueError as error:
        assert "unique" in str(error)
    else:
        raise AssertionError("duplicate stable IDs must be rejected")


def test_tokenizer_preserves_financial_periods_and_numbers():
    assert tokenize("FY2025 revenue 1,234.50") == ["fy2025", "revenue", "1", "234.50"]


def test_period_filter_falls_back_to_report_year_only_without_explicit_period():
    narrative = _chunk("narrative", "AI governance FY2025", period="")
    narrative.metadata = {}
    target = RetrievalTarget(
        target_id="q-period",
        query="AI governance",
        company_ids=["tcs"],
        report_years=["FY2025"],
    )

    assert [
        hit.chunk_id
        for hit in BM25Index([narrative]).search(
            target, financial_periods=["FY2025"]
        )
    ] == ["narrative"]
    explicit_mismatch = narrative.model_copy(
        update={"metadata": {"financial_periods": "FY2024"}}
    )
    assert BM25Index([explicit_mismatch]).search(
        target, financial_periods=["FY2025"]
    ) == []
