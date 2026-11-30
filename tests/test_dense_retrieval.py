from src.retrieval.dense import DenseRetriever, build_chroma_filter
from src.schemas import RetrievalTarget


class FakeEmbedder:
    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(list(texts))
        return [[0.2, 0.8]]


class FakeCollection:
    def __init__(self):
        self.calls = []

    def query(self, **kwargs):
        self.calls.append(kwargs)
        where = kwargs.get("where", {})
        encoded = str(where)
        company = "infosys" if "infosys" in encoded else "tcs" if "tcs" in encoded else "all"
        return {
            "ids": [[f"{company}-1", f"{company}-2"]],
            "distances": [[0.1, 0.25]],
            "metadatas": [[
                {"financial_periods": "FY2025 | FY2024"},
                {"financial_periods": "FY2024"},
            ]],
        }


def test_filter_maps_report_content_scope_and_document_metadata():
    target = RetrievalTarget(
        target_id="target-1",
        query="revenue growth",
        company_ids=["tcs"],
        report_years=["FY2025"],
        reporting_scope="consolidated",
        chunk_types=["table", "text"],
    )

    where = build_chroma_filter(target, document_ids=["doc-1"])

    assert where == {"$and": [
        {"company_id": "tcs"},
        {"report_year": "FY2025"},
        {"document_id": "doc-1"},
        {"chunk_type": {"$in": ["table", "text"]}},
        {"reporting_scope": "consolidated"},
    ]}


def test_dense_retrieval_embeds_once_and_balances_requested_companies():
    embedder = FakeEmbedder()
    collection = FakeCollection()
    retriever = DenseRetriever(embedder, collection=collection, top_k=4)
    target = RetrievalTarget(
        target_id="target-2",
        query="compare employee development initiatives",
        company_ids=["tcs", "infosys"],
    )

    hits = retriever.retrieve(target)

    assert embedder.calls == [[target.query]]
    assert len(collection.calls) == 2
    assert [hit.chunk_id for hit in hits] == [
        "tcs-1", "infosys-1", "tcs-2", "infosys-2"
    ]
    assert [hit.rank for hit in hits] == [1, 2, 3, 4]
    assert [hit.score for hit in hits] == [0.9, 0.9, 0.75, 0.75]
    assert all(hit.method == "dense" for hit in hits)


def test_financial_period_post_filter_preserves_stable_ids_and_scores():
    collection = FakeCollection()
    retriever = DenseRetriever(FakeEmbedder(), collection=collection)
    target = RetrievalTarget(target_id="target-3", query="FY2025 revenue")

    hits = retriever.retrieve(target, financial_periods=["FY2025"])

    assert [hit.chunk_id for hit in hits] == ["all-1"]
    assert hits[0].score == 0.9
    assert collection.calls[0]["n_results"] == 60


def test_collection_and_model_are_injected_without_downloads():
    embedder = FakeEmbedder()
    retriever = DenseRetriever(embedder, collection=FakeCollection())

    assert retriever.retrieve(
        RetrievalTarget(target_id="target-4", query="cash flow")
    )
    assert len(embedder.calls) == 1


def test_period_filter_falls_back_to_report_year_only_without_explicit_period():
    class PeriodCollection(FakeCollection):
        def query(self, **kwargs):
            self.calls.append(kwargs)
            return {
                "ids": [["narrative", "explicit-old"]],
                "distances": [[0.1, 0.2]],
                "metadatas": [[
                    {"report_year": "FY2025"},
                    {"report_year": "FY2025", "financial_periods": "FY2024"},
                ]],
            }

    target = RetrievalTarget(
        target_id="q-period",
        query="governance",
        company_ids=["tcs"],
        report_years=["FY2025"],
    )
    hits = DenseRetriever(FakeEmbedder(), collection=PeriodCollection()).retrieve(
        target, financial_periods=["FY2025"]
    )

    assert [hit.chunk_id for hit in hits] == ["narrative"]
