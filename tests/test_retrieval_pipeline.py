from src.retrieval import HybridRetriever, RetrievalConfig
from src.retrieval.config import SearchHit
from src.retrieval.context import PostgresContextStore
from src.retrieval.fusion import FusedHit
from src.retrieval.pipeline import _deduplicate
from src.retrieval.reranker import CrossEncoderReranker, RerankedHit
from src.retrieval.sparse import BM25Index
from src.schemas import Chunk, ParentChunk, Provenance, RetrievalTarget


def _chunk(company: str, number: int, text: str) -> Chunk:
    document_id = f"doc-{company}"
    return Chunk(
        chunk_id=f"{company}-{number}",
        document_id=document_id,
        parent_id=f"parent-{company}-{number}",
        company_id=company,
        company_name=company.upper(),
        report_year="FY2025",
        chunk_type="text",
        section="Strategy",
        content=text,
        embedding_text=text,
        page_start=number + 1,
        page_end=number + 1,
        provenance=[Provenance(document_id=document_id, pdf_page=number + 1, printed_page=str(number), source_excerpt=text)],
        metadata={"financial_periods": "FY2025"},
    )


class _Dense:
    def __init__(self, chunks): self.chunks = chunks

    def retrieve(self, target, **kwargs):
        allowed = {item.value for item in target.company_ids}
        records = [item for item in self.chunks if not allowed or item.company_id.value in allowed]
        return [SearchHit(chunk_id=item.chunk_id, score=1.0 / rank, rank=rank, method="dense") for rank, item in enumerate(records, 1)]


class _Repository:
    def __init__(self, chunks):
        self.children = {item.chunk_id: item.model_dump(mode="json") for item in chunks}
        self.parents = {
            item.parent_id: ParentChunk(parent_id=item.parent_id, document_id=item.document_id, parent_type="text", content=f"Full context for {item.chunk_id}", provenance=item.provenance).model_dump(mode="json")
            for item in chunks
        }

    def get_children(self, ids): return [self.children[item] for item in ids if item in self.children]
    def get_parents(self, ids): return [self.parents[item] for item in ids if item in self.parents]


def _pipeline():
    chunks = [
        _chunk("tcs", 1, "artificial intelligence governance and responsible AI"),
        _chunk("tcs", 2, "AI risk controls and board oversight"),
        _chunk("infosys", 1, "responsible artificial intelligence governance framework"),
        _chunk("infosys", 2, "AI ethics risk management and oversight"),
        _chunk("hcltech", 1, "artificial intelligence governance principles"),
        _chunk("hcltech", 2, "AI risk review and responsible technology"),
    ]
    unavailable = CrossEncoderReranker(model_factory=lambda *_: (_ for _ in ()).throw(RuntimeError("offline")))
    return HybridRetriever(
        dense=_Dense(chunks),
        sparse=BM25Index(chunks),
        reranker=unavailable,
        context=PostgresContextStore(_Repository(chunks)),
        config=RetrievalConfig(final_evidence_count=6),
    )


def test_complete_pipeline_balances_companies_and_preserves_citations_and_parents():
    target = RetrievalTarget(target_id="q-ai", query="responsible AI governance risk", company_ids=["tcs", "infosys", "hcltech"], report_years=["FY2025"])

    result = _pipeline().retrieve(target, financial_periods=["FY2025"])

    assert [item.chunk.company_id.value for item in result.evidence[:3]] == ["tcs", "infosys", "hcltech"]
    assert {item.chunk.company_id.value for item in result.evidence} == {"tcs", "infosys", "hcltech"}
    assert all(item.chunk.provenance and item.chunk.parent_id for item in result.evidence)
    assert all(item.rrf_score > 0 and "rrf" in item.retrieval_methods for item in result.evidence)
    assert {item.parent_id for item in result.parents} == {item.chunk.parent_id for item in result.evidence}


def test_cross_encoder_failure_returns_structured_rrf_only_evidence():
    result = _pipeline().retrieve(RetrievalTarget(target_id="q-offline", query="AI governance", company_ids=["tcs"]))

    assert result.evidence
    assert result.reranker_used is False
    assert "offline" in result.fallback_reason
    assert all(item.rerank_score is None for item in result.evidence)
    assert all("reranker" not in item.retrieval_methods for item in result.evidence)


def test_overlapping_sibling_evidence_is_deduplicated():
    first = _chunk("tcs", 1, "AI governance risk controls and board oversight")
    second = _chunk("tcs", 2, "AI governance risk controls and board oversight")
    second = second.model_copy(update={"parent_id": first.parent_id})
    chunks = {first.chunk_id: first, second.chunk_id: second}
    ranked = [
        RerankedHit(FusedHit(chunk_id=first.chunk_id, rrf_score=0.03), None),
        RerankedHit(FusedHit(chunk_id=second.chunk_id, rrf_score=0.02), None),
    ]

    assert [item.fused.chunk_id for item in _deduplicate(ranked, chunks, 5)] == [first.chunk_id]
