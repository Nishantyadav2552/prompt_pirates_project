"""Public application service for indexing and grounded annual-report Q&A."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from rag.analysis import QueryPlan, analyze_query
from rag.answering import GroundedAnswerGenerator
from rag.citations import Citation, NOT_FOUND_ANSWER, build_evidence
from rag.config import RAGSettings
from rag.indexing import index_directory, read_manifest
from rag.retrieval import HybridRetriever, RetrievalFilter, RetrievedChunk


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=4000)
    companies: list[str] = Field(default_factory=list)
    fiscal_year: str | None = None
    report_id: str | None = None
    section: str | None = None
    content_types: list[str] = Field(default_factory=list)
    top_k: int | None = Field(default=None, ge=1, le=50)


class QueryResponse(BaseModel):
    answer: str
    found: bool
    citations: list[Citation] = Field(default_factory=list)
    query_plan: QueryPlan


class RAGService:
    def __init__(
        self,
        settings: RAGSettings,
        retriever: HybridRetriever,
        parent_store: dict[str, dict[str, Any]],
        answer_generator: GroundedAnswerGenerator | None = None,
    ) -> None:
        self.settings = settings
        self.retriever = retriever
        self.parent_store = parent_store
        self._answer_generator = answer_generator

    @classmethod
    def from_settings(cls, settings: RAGSettings | None = None) -> RAGService:
        selected_settings = settings or RAGSettings()
        manifest = read_manifest(selected_settings.index_dir)
        retriever = HybridRetriever(selected_settings, manifest["chunks"])
        return cls(
            selected_settings,
            retriever,
            manifest["parents"],
        )

    def index(self, report_directory: Path, *, recursive: bool = False) -> dict[str, int]:
        return index_directory(report_directory, self.settings, recursive=recursive)

    def query(self, request: QueryRequest) -> QueryResponse:
        plan = analyze_query(request.question)
        requested_companies = request.companies or list(plan.companies)
        if request.companies:
            plan = QueryPlan(
                question=plan.question,
                companies=tuple(request.companies),
                scoped_queries=tuple(
                    (company, plan.question) for company in request.companies
                ),
                calculation=plan.calculation,
            )
        retrieval_filters = RetrievalFilter(
            companies=tuple(requested_companies),
            fiscal_year=request.fiscal_year,
            report_id=request.report_id,
            section=request.section,
            content_types=tuple(request.content_types),
        )
        hits = self._retrieve_decomposed(
            plan,
            retrieval_filters,
            request.top_k or self.settings.retrieval_top_k,
        )
        relevant = [
            hit
            for hit in hits
            if hit.relevance >= self.settings.min_relevance_score
        ]
        if not relevant:
            return QueryResponse(
                answer=NOT_FOUND_ANSWER,
                found=False,
                citations=[],
                query_plan=plan,
            )

        context, citations = build_evidence(
            relevant,
            self.parent_store,
            limit=request.top_k or self.settings.retrieval_top_k,
        )
        if not citations:
            return QueryResponse(
                answer=NOT_FOUND_ANSWER,
                found=False,
                citations=[],
                query_plan=plan,
            )
        generator = self._answer_generator or GroundedAnswerGenerator(self.settings)
        answer, used_citations = generator.answer(
            plan.question,
            context,
            citations,
            calculation_type=plan.calculation,
        )
        return QueryResponse(
            answer=answer,
            found=answer != NOT_FOUND_ANSWER,
            citations=used_citations,
            query_plan=plan,
        )

    def _retrieve_decomposed(
        self,
        plan: QueryPlan,
        filters: RetrievalFilter,
        top_k: int,
    ) -> list[RetrievedChunk]:
        if not plan.scoped_queries:
            return self.retriever.search(
                plan.question,
                top_k=top_k,
                filters=filters,
            )

        merged: dict[str, RetrievedChunk] = {}
        company_leaders: list[RetrievedChunk] = []
        for company, subquery in plan.scoped_queries:
            scoped_filter = RetrievalFilter(
                companies=(company,),
                fiscal_year=filters.fiscal_year,
                report_id=filters.report_id,
                section=filters.section,
                content_types=filters.content_types,
            )
            company_hits = self.retriever.search(
                subquery,
                top_k=top_k,
                filters=scoped_filter,
            )
            if company_hits:
                company_leaders.append(company_hits[0])
            for hit in company_hits:
                existing = merged.get(hit.chunk_id)
                if existing is None or hit.rrf_score > existing.rrf_score:
                    merged[hit.chunk_id] = hit
        ranked = sorted(
            merged.values(),
            key=lambda hit: (-hit.rrf_score, hit.chunk_id),
        )
        leaders = {hit.chunk_id: hit for hit in company_leaders}
        balanced = list(leaders.values())
        balanced.extend(hit for hit in ranked if hit.chunk_id not in leaders)
        return balanced[: max(top_k, len(plan.scoped_queries))]
