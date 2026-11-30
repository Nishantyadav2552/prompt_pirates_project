from src.retrieval.config import SearchHit
from src.retrieval.fusion import FusedHit, reciprocal_rank_fusion
from src.retrieval.reranker import CrossEncoderReranker


def test_rrf_uses_ranks_not_incompatible_raw_scores():
    dense = [
        SearchHit(chunk_id="dense-only", score=9999.0, rank=1, method="dense"),
        SearchHit(chunk_id="both", score=0.1, rank=2, method="dense"),
    ]
    sparse = [
        SearchHit(chunk_id="both", score=0.001, rank=1, method="bm25"),
        SearchHit(chunk_id="sparse-only", score=999999.0, rank=2, method="bm25"),
    ]

    result = reciprocal_rank_fusion(dense, sparse, constant=60)

    assert [hit.chunk_id for hit in result] == ["both", "dense-only", "sparse-only"]
    assert result[0].dense_rank == 2
    assert result[0].sparse_rank == 1
    assert result[0].rrf_score == 1 / 62 + 1 / 61


def test_rrf_deduplicates_ids_and_preserves_best_source_rank():
    dense = [
        SearchHit(chunk_id="a", score=0.2, rank=3, method="dense"),
        SearchHit(chunk_id="a", score=0.8, rank=1, method="dense"),
    ]

    result = reciprocal_rank_fusion(dense, [], constant=60)

    assert len(result) == 1
    assert result[0].dense_rank == 1
    assert result[0].dense_score == 0.8


class _FakeModel:
    def __init__(self):
        self.calls = []

    def predict(self, pairs, **kwargs):
        self.calls.append((list(pairs), kwargs))
        return [0.1, 0.9]


def _candidates():
    return [
        FusedHit(chunk_id="revenue", rrf_score=0.03),
        FusedHit(chunk_id="ai-strategy", rrf_score=0.02),
    ]


def test_cross_encoder_loads_once_and_reranks_injected_candidates():
    model = _FakeModel()
    factory_calls = []

    def factory(model_name, device):
        factory_calls.append((model_name, device))
        return model

    reranker = CrossEncoderReranker(model_factory=factory, candidate_limit=15)
    texts = {"revenue": "Revenue was reported.", "ai-strategy": "AI strategy and platforms."}

    first = reranker.rerank("What is the AI strategy?", _candidates(), texts)
    second = reranker.rerank("What is the AI strategy?", _candidates(), texts)

    assert factory_calls == [("cross-encoder/ms-marco-MiniLM-L-6-v2", "cpu")]
    assert first.used_cross_encoder is True
    assert first.fallback_reason is None
    assert [hit.fused.chunk_id for hit in first.hits] == ["ai-strategy", "revenue"]
    assert second.used_cross_encoder is True


def test_cross_encoder_failure_returns_rrf_order_and_is_not_reloaded():
    attempts = []

    def unavailable(model_name, device):
        attempts.append((model_name, device))
        raise OSError("weights are not cached")

    reranker = CrossEncoderReranker(model_factory=unavailable, candidate_limit=20)
    texts = {"revenue": "Revenue was reported.", "ai-strategy": "AI strategy and platforms."}

    first = reranker.rerank("revenue", _candidates(), texts)
    second = reranker.rerank("revenue", _candidates(), texts)

    assert attempts == [("cross-encoder/ms-marco-MiniLM-L-6-v2", "cpu")]
    assert first.used_cross_encoder is False
    assert "weights are not cached" in first.fallback_reason
    assert [hit.fused.chunk_id for hit in first.hits] == ["revenue", "ai-strategy"]
    assert second.used_cross_encoder is False
