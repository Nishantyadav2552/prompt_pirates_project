"""Grounded LLM answer generation and evidence-checked calculations."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from rag.citations import Citation, NOT_FOUND_ANSWER, validate_answer_citations
from rag.config import RAGSettings
from rag.financial import CalculationType, calculate


class FinancialDatum(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    metric: str
    period: str
    citation_id: str
    evidence_quote: str


class FinancialExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calculation_type: Literal["growth", "ratio", "margin"]
    current: FinancialDatum | None = None
    prior: FinancialDatum | None = None
    numerator: FinancialDatum | None = None
    denominator: FinancialDatum | None = None


class GroundedAnswerGenerator:
    def __init__(self, settings: RAGSettings) -> None:
        if settings.llm_api_key is None:
            raise RuntimeError(
                "Set OPENAI_API_KEY or OPENROUTER_API_KEY and configure "
                "OPENAI_BASE_URL/OPENROUTER_BASE_URL before asking questions."
            )
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise RuntimeError(
                "langchain-openai is required for answer generation. "
                "Install the project requirements first."
            ) from exc
        self._llm = ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.llm_api_key.get_secret_value(),
            base_url=settings.llm_base_url,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )

    def answer(
        self,
        question: str,
        context: str,
        citations: list[Citation],
        *,
        calculation_type: str | None = None,
    ) -> tuple[str, list[Citation]]:
        if calculation_type:
            response = self._calculate_from_evidence(
                question, context, citations, calculation_type
            )
            if response is None:
                return NOT_FOUND_ANSWER, []
            answer, used_citations = response
            return answer, used_citations

        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [
            SystemMessage(
                content=(
                    "You answer questions only from the supplied annual-report "
                    "evidence. Do not use prior knowledge or infer missing financial "
                    "facts. If the evidence does not explicitly support the answer, "
                    f"reply exactly: {NOT_FOUND_ANSWER} Every factual claim must "
                    "include one or more citation labels exactly as given, such as "
                    "[C1]. Never create a citation label, page number, company, or "
                    "financial value."
                )
            ),
            HumanMessage(content=f"Question: {question}\n\nEvidence:\n{context}"),
        ]
        result = self._llm.invoke(messages)
        answer = _message_text(result.content).strip()
        if answer == NOT_FOUND_ANSWER:
            return NOT_FOUND_ANSWER, []
        used = validate_answer_citations(answer, citations)
        if used is None:
            return NOT_FOUND_ANSWER, []
        return answer, used

    def _calculate_from_evidence(
        self,
        question: str,
        context: str,
        citations: list[Citation],
        calculation_type: str,
    ) -> tuple[str, list[Citation]] | None:
        structured_llm = self._llm.with_structured_output(FinancialExtraction)
        extraction: FinancialExtraction = structured_llm.invoke(
            [
                (
                    "system",
                    "Extract only the numeric values needed for this calculation "
                    "from the provided annual-report evidence. Copy a short exact "
                    "evidence quote containing each value and its metric/period. "
                    "Return no value if the report does not explicitly provide it. "
                    "Do not calculate. Select only citation IDs present in context.",
                ),
                (
                    "human",
                    f"Calculation requested: {calculation_type}\nQuestion: {question}"
                    f"\n\nEvidence:\n{context}",
                ),
            ]
        )
        if extraction.calculation_type != calculation_type:
            return None

        by_id = {citation.citation_id: citation for citation in citations}
        required = (
            (extraction.current, extraction.prior)
            if calculation_type == "growth"
            else (extraction.numerator, extraction.denominator)
        )
        if any(value is None for value in required):
            return None
        values = [value for value in required if value is not None]
        for value in values:
            citation = by_id.get(value.citation_id)
            if (
                citation is None
                or not value.evidence_quote.strip()
                or value.evidence_quote.casefold()
                not in citation.evidence_text.casefold()
                or not _value_occurs_in_quote(value.value, value.evidence_quote)
            ):
                return None

        try:
            if calculation_type == "growth":
                result = calculate(
                    CalculationType.GROWTH,
                    current_value=values[0].value,
                    prior_value=values[1].value,
                    evidence_citations=tuple(value.citation_id for value in values),
                )
                answer = (
                    f"{values[0].metric} growth from {values[1].period} to "
                    f"{values[0].period} was {result.value:.2f}% "
                    f"[{values[0].citation_id}] [{values[1].citation_id}]"
                )
            else:
                result = calculate(
                    CalculationType(calculation_type),
                    numerator=values[0].value,
                    denominator=values[1].value,
                    evidence_citations=tuple(value.citation_id for value in values),
                )
                answer = (
                    f"{values[0].metric} {calculation_type} for "
                    f"{values[0].period} was {result.value:.2f}{result.unit} "
                    f"[{values[0].citation_id}] [{values[1].citation_id}]"
                )
        except ValueError:
            return None
        used = validate_answer_citations(answer, citations)
        return (answer, used) if used else None


def _value_occurs_in_quote(value: str, quote: str) -> bool:
    try:
        expected = Decimal(value.replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return False
    numbers = re.findall(r"\(?-?\d[\d,]*(?:\.\d+)?\)?", quote)
    for candidate in numbers:
        normalized = candidate.strip("()").replace(",", "")
        try:
            actual = Decimal(normalized)
        except (InvalidOperation, ValueError):
            continue
        if candidate.startswith("(") and candidate.endswith(")"):
            actual = -actual
        if actual == expected:
            return True
    return False


def _message_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(item.get("text", "")) if isinstance(item, dict) else str(item)
            for item in content
        )
    return str(content)
