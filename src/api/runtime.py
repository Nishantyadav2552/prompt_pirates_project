"""Lazy production wiring for the implemented backend services."""

from dataclasses import dataclass
from functools import lru_cache

from src.database.pool import get_pool
from src.database.repositories import ChunkRepository, DocumentRepository, MetricRepository
from src.financial.catalog import MetricCatalog
from src.financial.lookup import lookup_metrics
from src.indexing.embedder import BGEEmbedder
from src.orchestration import CitationResolver, DeterministicGroundedGenerator, QueryAnalyzer, QueryWorkflow
from src.retrieval import HybridRetriever
from src.retrieval.context import PostgresContextStore
from src.retrieval.dense import DenseRetriever
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.sparse import BM25Index
from src.schemas import Chunk
from src.settings import Settings, get_settings

from .services import ComparisonService, QuestionService


@dataclass(slots=True)
class ApplicationServices:
    comparison: ComparisonService
    questions: QuestionService
    catalog: MetricCatalog


class LazyMetricRepository:
    def __init__(self, pool) -> None:
        self.pool = pool
        self.repository = MetricRepository(pool)

    def lookup_many(self, **kwargs):
        _open(self.pool)
        return self.repository.lookup_many(**kwargs)


def _open(pool) -> None:
    if pool.closed:
        pool.open(wait=True)


def _disabled_cross_encoder(*_args):
    raise RuntimeError("cross-encoder disabled by configuration")


def _build_workflow(settings: Settings, catalog: MetricCatalog, pool):
    _open(pool)
    metric_repository = MetricRepository(pool)
    chunk_repository = ChunkRepository(pool)
    document_repository = DocumentRepository(pool)
    chunk_fields = set(Chunk.model_fields)
    corpus = [
        Chunk.model_validate({key: value for key, value in row.items() if key in chunk_fields})
        for row in chunk_repository.list_children()
    ]
    embedder = BGEEmbedder()
    dense = DenseRetriever(
        embedder,
        persist_directory=settings.data_dir / "indexes" / "chroma",
        collection_name=settings.chroma_collection_name,
    )
    reranker = CrossEncoderReranker(
        model_factory=None if settings.enable_cross_encoder else _disabled_cross_encoder
    )
    retrieval = HybridRetriever(
        dense=dense,
        sparse=BM25Index(corpus),
        reranker=reranker,
        context=PostgresContextStore(chunk_repository),
    )
    return QueryWorkflow(
        analyzer=QueryAnalyzer(catalog),
        metric_lookup=lambda target: lookup_metrics(target, metric_repository),
        retrieval=retrieval,
        generator=DeterministicGroundedGenerator(),
        citation_resolver=CitationResolver(document_repository),
    )


@lru_cache(maxsize=1)
def get_runtime_services() -> ApplicationServices:
    settings = get_settings()
    catalog = MetricCatalog.from_json()
    pool = get_pool(settings)
    metric_reader = LazyMetricRepository(pool)
    return ApplicationServices(
        comparison=ComparisonService(metric_reader, catalog),
        questions=QuestionService(lambda: _build_workflow(settings, catalog, pool)),
        catalog=catalog,
    )
