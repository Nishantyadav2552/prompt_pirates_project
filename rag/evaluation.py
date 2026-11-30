"""Small retrieval and answer-citation evaluation helpers."""

from __future__ import annotations

from typing import Any

from rag.citations import (
    Citation,
    NOT_FOUND_ANSWER,
    validate_answer_citations,
)
from rag.retrieval import HybridRetriever, RetrievalFilter


def evaluate_retrieval(
    retriever: HybridRetriever,
    cases: list[dict[str, Any]],
    *,
    k: int = 5,
) -> dict[str, float | int]:
    if not cases:
        raise ValueError("evaluation cases must not be empty")
    hits = 0
    reciprocal_rank_sum = 0.0
    for case in cases:
        expected = set(case.get("expected_report_ids", []))
        if not expected:
            raise ValueError("each case needs expected_report_ids")
        filters = RetrievalFilter(
            companies=tuple(case.get("companies", [])),
            fiscal_year=case.get("fiscal_year"),
        )
        results = retriever.search(case["question"], top_k=k, filters=filters)
        ranks = [
            rank
            for rank, result in enumerate(results, start=1)
            if result.metadata.get("report_id") in expected
        ]
        if ranks:
            hits += 1
            reciprocal_rank_sum += 1 / min(ranks)
    return {
        "cases": len(cases),
        f"recall_at_{k}": hits / len(cases),
        "mrr_at_k": reciprocal_rank_sum / len(cases),
    }


def evaluate_answer_citations(
    records: list[dict[str, Any]],
) -> dict[str, float | int]:
    if not records:
        raise ValueError("answer records must not be empty")
    valid = 0
    total_citations = 0
    for record in records:
        citations = [Citation.model_validate(item) for item in record.get("citations", [])]
        total_citations += len(citations)
        if validate_answer_citations(record.get("answer", ""), citations) is not None:
            valid += 1
    return {
        "answers": len(records),
        "citation_validity_rate": valid / len(records),
        "citations": total_citations,
    }


def evaluate_answers(records: list[dict[str, Any]]) -> dict[str, float | int]:
    """Score citation validity and any supplied answer/abstention expectations."""
    if not records:
        raise ValueError("answer records must not be empty")
    citation_valid = 0
    expected_found_count = 0
    correct_found = 0
    expected_phrases: list[tuple[str, str]] = []
    expected_citations: list[tuple[set[str], set[str]]] = []

    for record in records:
        answer = str(record.get("answer", ""))
        citations = [Citation.model_validate(item) for item in record.get("citations", [])]
        if validate_answer_citations(answer, citations) is not None:
            citation_valid += 1
        is_found = answer.strip() != NOT_FOUND_ANSWER
        if "expected_found" in record:
            expected_found_count += 1
            correct_found += is_found == bool(record["expected_found"])
        expected_phrases.extend(
            (phrase.casefold(), answer.casefold())
            for phrase in record.get("expected_answer_substrings", [])
        )
        if "expected_citation_ids" in record:
            actual_ids = {citation.citation_id for citation in citations}
            expected_citations.append((set(record["expected_citation_ids"]), actual_ids))

    result: dict[str, float | int] = {
        "answers": len(records),
        "citation_validity_rate": citation_valid / len(records),
    }
    if expected_found_count:
        result["found_accuracy"] = correct_found / expected_found_count
    if expected_phrases:
        result["expected_phrase_recall"] = sum(
            phrase in answer for phrase, answer in expected_phrases
        ) / len(expected_phrases)
    if expected_citations:
        expected_total = sum(len(expected) for expected, _ in expected_citations)
        matched = sum(
            len(expected & actual) for expected, actual in expected_citations
        )
        result["expected_citation_recall"] = (
            matched / expected_total if expected_total else 1.0
        )
    return result
