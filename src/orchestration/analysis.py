"""Deterministic query decomposition for the three-report project scope."""

from hashlib import sha256
import re

from src.financial.catalog import MetricCatalog, normalize_label
from src.financial.normalization import normalize_period
from src.schemas import CompanyId, ReportingScope

from .models import QueryPlan, QueryRequest


_COMPANIES = {
    CompanyId.TCS: ("tcs", "tata consultancy services"),
    CompanyId.INFOSYS: ("infosys", "infy"),
    CompanyId.HCLTECH: ("hcltech", "hcl tech", "hcl technologies"),
}


class QueryAnalyzer:
    def __init__(self, catalog: MetricCatalog) -> None:
        self.catalog = catalog

    def analyze(self, request: QueryRequest) -> QueryPlan:
        question = request.question.strip()
        lowered = question.casefold()
        companies = [company for company, aliases in _COMPANIES.items() if any(re.search(rf"\b{re.escape(alias)}\b", lowered) for alias in aliases)]
        if not companies and re.search(r"\b(compare|comparison|versus|vs\.?)\b", lowered):
            companies = list(_COMPANIES)
        periods = list(dict.fromkeys(filter(None, (normalize_period(match.group()) for match in re.finditer(r"FY\s*\d{2,4}(?:\s*[-/]\s*\d{2,4})?", question, re.I)))))
        normalized_question = normalize_label(question)
        metric_ids = list(
            dict.fromkeys(
                metric_id
                for alias, metric_id in sorted(self.catalog.aliases.items(), key=lambda item: len(item[0]), reverse=True)
                if f" {alias} " in f" {normalized_question} "
            )
        )
        qualitative_signal = bool(re.search(r"\b(why|how|describe|explain|strategy|risk|governance|initiative|approach|outlook)\b", lowered))
        if metric_ids and qualitative_signal:
            intent = "mixed"
        elif metric_ids or re.search(r"\b(how much|value|margin|profit|revenue|percentage|headcount|attrition)\b", lowered):
            intent = "metric"
        else:
            intent = "qualitative"
        scope = ReportingScope.CONSOLIDATED if "consolidated" in lowered else (ReportingScope.STANDALONE if "standalone" in lowered else None)
        calculation = "percentage_change" if re.search(r"\b(growth|percentage change|change percent)\b", lowered) else ("difference" if re.search(r"\b(difference|gap)\b", lowered) else None)
        subqueries = [part.strip() for part in re.split(r"[?;]|\band\b", question, flags=re.I) if part.strip()]
        query_id = "query-" + sha256(question.encode("utf-8")).hexdigest()[:20]
        return QueryPlan(
            query_id=query_id,
            question=question,
            intent=intent,
            company_ids=companies,
            financial_periods=periods,
            metric_ids=metric_ids,
            reporting_scope=scope,
            calculation=calculation,
            subqueries=subqueries or [question],
        )
