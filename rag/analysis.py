"""Lightweight deterministic query analysis and company-scoped decomposition."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class QueryPlan:
    question: str
    companies: tuple[str, ...]
    scoped_queries: tuple[tuple[str, str], ...]
    calculation: str | None


def analyze_query(question: str) -> QueryPlan:
    if not question.strip():
        raise ValueError("question must not be empty")
    found: list[str] = []
    aliases = (
        (r"\b(?:tcs|tata consultancy services)\b", "TCS"),
        (r"\binfosys(?: limited)?\b", "INFOSYS"),
        (r"\bhcl(?:tech| technologies)?\b", "HCL"),
    )
    for pattern, company in aliases:
        if re.search(pattern, question, flags=re.IGNORECASE):
            found.append(company)
    companies = tuple(dict.fromkeys(found))
    calculation = None
    if re.search(r"\bgrowth\b|\byoy\b|year[- ]over[- ]year", question, re.I):
        calculation = "growth"
    elif re.search(r"\bmargin\b", question, re.I):
        calculation = "margin"
    elif re.search(r"\bratio\b", question, re.I):
        calculation = "ratio"
    scoped = tuple((company, question) for company in companies)
    return QueryPlan(
        question=question.strip(),
        companies=companies,
        scoped_queries=scoped,
        calculation=calculation,
    )
