from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.schemas.metrics_schema import (
    CompanyMetricDetail,
    ExtractedDocument,
    MatrixResponse,
    MatrixRow,
    PlotlyCompanyPoint,
    PlotlyComparisonResponse,
    RawExtractedPayload,
)

TARGET_COMPANIES: List[str] = ["TCS", "Infosys", "HCLTech"]
NOT_FOUND_TEXT = "Not found in reports"

# Maps normalized raw metric labels to canonical keys.
CANONICAL_ALIASES: Dict[str, str] = {
    # Attrition
    "attrition": "attrition_rate",
    "attrition rate": "attrition_rate",
    "it services attrition": "attrition_rate",
    "ltm attrition": "attrition_rate",
    "voluntary attrition": "attrition_rate",
    "annualized attrition": "attrition_rate",
    "employee attrition": "attrition_rate",
    # Operating Margin
    "operating margin": "operating_margin",
    "ebit margin": "operating_margin",
    "operating profit margin": "operating_margin",
    "ebit": "operating_margin",
    "adjusted operating margin": "operating_margin",
    "reported operating margin": "operating_margin",
    # Consolidated Revenue
    "revenue": "revenue_consolidated",
    "consolidated revenue": "revenue_consolidated",
    "revenue from operations": "revenue_consolidated",
    "total revenue": "revenue_consolidated",
    "operating revenue": "revenue_consolidated",
    "total income from operations": "revenue_consolidated",
    # Net Profit
    "net profit": "net_profit",
    "profit after tax": "net_profit",
    "pat": "net_profit",
    "net income": "net_profit",
    "profit for the year": "net_profit",
    "consolidated net profit": "net_profit",
    # Total Headcount
    "headcount": "total_headcount",
    "total headcount": "total_headcount",
    "total employees": "total_headcount",
    "employee count": "total_headcount",
    "number of employees": "total_headcount",
    "workforce": "total_headcount",
    "closing headcount": "total_headcount",
    # Total Contract Value
    "total contract value": "total_contract_value",
    "tcv": "total_contract_value",
    "deal wins": "total_contract_value",
    "large deal tcv": "total_contract_value",
    "order book": "total_contract_value",
    "net new deal wins": "total_contract_value",
    # AI Revenue
    "ai revenue": "ai_revenue",
    "genai revenue": "ai_revenue",
    "generative ai revenue": "ai_revenue",
    "ai led revenue": "ai_revenue",
    "artificial intelligence revenue": "ai_revenue",
    "advanced ai revenue": "ai_revenue",
    # Free Cash Flow
    "free cash flow": "free_cash_flow",
    "fcf": "free_cash_flow",
}

CANONICAL_DISPLAY_NAMES: Dict[str, str] = {
    "attrition_rate": "Attrition Rate",
    "operating_margin": "Operating Margin",
    "revenue_consolidated": "Revenue (Consolidated)",
    "net_profit": "Net Profit",
    "total_headcount": "Total Headcount",
    "total_contract_value": "Total Contract Value (TCV)",
    "ai_revenue": "AI Revenue",
    "free_cash_flow": "Free Cash Flow",
}

COMPANY_ALIASES: Dict[str, str] = {
    "tcs": "TCS",
    "tata consultancy services": "TCS",
    "tata consultancy services limited": "TCS",
    "tata consultancy services ltd": "TCS",
    "infosys": "Infosys",
    "infosys limited": "Infosys",
    "infosys ltd": "Infosys",
    "infy": "Infosys",
    "hcltech": "HCLTech",
    "hcl tech": "HCLTech",
    "hcl technologies": "HCLTech",
    "hcl technologies limited": "HCLTech",
    "hcl technologies ltd": "HCLTech",
    "hcl": "HCLTech",
}

OPERATING_METRIC_KEYS = {
    "operating_margin",
    "net_profit",
    "revenue_consolidated",
    "free_cash_flow",
}

_QUALIFIER_PATTERN = re.compile(
    r"\((?:consolidated|standalone|adjusted|reported|ltm|fy\d{2,4}|[^)]*one-off[^)]*|[^)]*labour[^)]*|[^)]*labor[^)]*)\)",
    re.IGNORECASE,
)

_VALUE_UNIT_PATTERN = re.compile(
    r"(?P<currency>₹|rs\.?|inr|\$|usd|eur|€)?\s*"
    r"(?P<number>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
    r"\s*(?P<suffix>%|percent|pct|crore|crores|cr|billion|bn|b|million|mn|m|employees|headcount|lakhs|lakh)?",
    re.IGNORECASE,
)

_LINE_COLON_PATTERN = re.compile(
    r"^(?P<label>[A-Za-z0-9\s\-/&(),.%]{2,80}?)\s*[:\-–]\s*(?P<rest>.+)$"
)

_PROSE_METRIC_PATTERN = re.compile(
    r"^(?P<label>[A-Za-z0-9\s\-/&(),]{3,70}?)\s+"
    r"(?:was|were|stood at|is|at|of|reached|reported at|came in at)\s+"
    r"(?P<rest>.+)$",
    re.IGNORECASE,
)


@dataclass
class MetricCandidate:
    """Internal representation of an extracted metric before disambiguation."""

    company: str
    canonical_key: str
    metric_display_name: str
    value: float
    unit: Optional[str]
    page_number: Optional[int]
    source_file: Optional[str]
    exact_quote: str
    scope: str  # 'consolidated' | 'standalone' | 'unspecified'
    adjustment: str  # 'adjusted' | 'reported' | 'unspecified'
    variant_tag: str


def normalize_company_name(raw_company: Optional[str], source_file: Optional[str] = None) -> Optional[str]:
    """Normalize company name variations to one of TCS, Infosys, or HCLTech."""
    for candidate in (raw_company, source_file):
        if not candidate:
            continue
        cleaned = re.sub(r"[^a-z0-9\s]", " ", candidate.lower()).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned in COMPANY_ALIASES:
            return COMPANY_ALIASES[cleaned]
        for alias, canonical in COMPANY_ALIASES.items():
            if re.search(rf"\b{re.escape(alias)}\b", cleaned):
                return canonical
    return None


def canonicalize_metric_name(raw_name: str) -> Tuple[str, str]:
    """Map a raw metric name to a canonical key and display name.

    Uses standard target mappings first, falling back to a clean snake_case slug
    for unlisted metrics.
    """
    stripped = _QUALIFIER_PATTERN.sub("", raw_name).strip()
    normalized = re.sub(r"[^a-z0-9\s]", " ", stripped.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()

    if normalized in CANONICAL_ALIASES:
        key = CANONICAL_ALIASES[normalized]
        return key, CANONICAL_DISPLAY_NAMES[key]

    # Partial phrase match for standard targets (e.g., "FY25 IT Services Attrition Rate")
    for alias, key in sorted(CANONICAL_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", normalized):
            return key, CANONICAL_DISPLAY_NAMES[key]

    slug = re.sub(r"\s+", "_", normalized).strip("_")
    if not slug:
        slug = "unknown_metric"
    display = CANONICAL_DISPLAY_NAMES.get(slug) or " ".join(
        word.capitalize() for word in slug.split("_")
    )
    return slug, display


def _detect_scope_and_adjustment(text: str, explicit_variant: Optional[str] = None) -> Tuple[str, str]:
    """Detect Consolidated vs Standalone scope and Adjusted vs Reported basis."""
    combined = f"{text} {explicit_variant or ''}".lower()

    if "standalone" in combined:
        scope = "standalone"
    elif "consolidated" in combined:
        scope = "consolidated"
    else:
        scope = "unspecified"

    adjusted_markers = (
        "adjusted",
        "excluding one-off",
        "excluding one off",
        "ex-one-off",
        "one-off",
        "labour code",
        "labor code",
        "excluding exceptional",
        "normalized",
        "underlying",
    )
    if any(marker in combined for marker in adjusted_markers):
        adjustment = "adjusted"
    elif "reported" in combined or "statutory" in combined:
        adjustment = "reported"
    else:
        adjustment = "unspecified"

    return scope, adjustment


def _determine_variant_tag(scope: str, adjustment: str, is_primary: bool) -> str:
    """Assign a clean variant_tag ('primary', 'adjusted', 'reported', or 'standalone')."""
    if scope == "standalone":
        return "standalone"
    if adjustment == "adjusted":
        return "adjusted"
    if adjustment == "reported":
        return "reported"
    return "primary" if is_primary else "reported"


def _parse_value_and_unit(raw_value: Any, explicit_unit: Optional[str] = None) -> Tuple[Optional[float], Optional[str]]:
    """Parse numeric value and standardized unit from a raw string or number."""
    if raw_value is None:
        return None, explicit_unit

    if isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool):
        return float(raw_value), explicit_unit

    text = str(raw_value).strip()
    if not text or text.lower() in {"na", "n/a", "nil", "-", "--", "not disclosed", "not found"}:
        return None, None

    match = _VALUE_UNIT_PATTERN.search(text)
    if not match:
        return None, explicit_unit

    num_str = match.group("number").replace(",", "")
    try:
        value = float(num_str)
    except ValueError:
        return None, explicit_unit

    if explicit_unit:
        return value, explicit_unit.strip()

    currency = (match.group("currency") or "").lower().strip(".")
    suffix = (match.group("suffix") or "").lower()

    if suffix in {"%", "percent", "pct"}:
        return value, "%"

    curr_label = ""
    if currency in {"₹", "rs", "inr"}:
        curr_label = "INR"
    elif currency in {"$", "usd"}:
        curr_label = "USD"
    elif currency in {"€", "eur"}:
        curr_label = "EUR"

    scale_label = ""
    if suffix in {"crore", "crores", "cr"}:
        scale_label = "Crore"
    elif suffix in {"billion", "bn", "b"}:
        scale_label = "Billion"
    elif suffix in {"million", "mn", "m"}:
        scale_label = "Million"
    elif suffix in {"lakh", "lakhs"}:
        scale_label = "Lakh"
    elif suffix in {"employees", "headcount"}:
        return value, "Employees"

    unit_parts = [part for part in (curr_label, scale_label) if part]
    unit = " ".join(unit_parts) if unit_parts else None
    return value, unit


def _build_candidate(
    company: str,
    raw_metric: str,
    raw_value: Any,
    explicit_unit: Optional[str],
    page_number: Optional[int],
    source_file: Optional[str],
    exact_quote: Optional[str],
    explicit_variant: Optional[str] = None,
) -> Optional[MetricCandidate]:
    """Construct a MetricCandidate if a valid numeric value and quote exist."""
    value, unit = _parse_value_and_unit(raw_value, explicit_unit)
    if value is None:
        return None

    canonical_key, display_name = canonicalize_metric_name(raw_metric)
    quote_text = (exact_quote or f"{raw_metric}: {raw_value}").strip()
    scope, adjustment = _detect_scope_and_adjustment(f"{raw_metric} {quote_text}", explicit_variant)
    variant_tag = _determine_variant_tag(scope, adjustment, is_primary=True)

    return MetricCandidate(
        company=company,
        canonical_key=canonical_key,
        metric_display_name=display_name,
        value=value,
        unit=unit,
        page_number=page_number,
        source_file=source_file,
        exact_quote=quote_text,
        scope=scope,
        adjustment=adjustment,
        variant_tag=variant_tag,
    )


def _extract_from_tables(
    tables: List[Any],
    company: str,
    page_number: Optional[int],
    source_file: Optional[str],
) -> List[MetricCandidate]:
    """Extract metric candidates from structured table dicts or 2D cell arrays."""
    candidates: List[MetricCandidate] = []

    for table in tables:
        if isinstance(table, dict):
            if "headers" in table and "rows" in table and isinstance(table["rows"], list):
                headers = [str(h).strip() for h in table.get("headers", [])]
                for row in table["rows"]:
                    if not isinstance(row, list) or len(row) < 2:
                        continue
                    metric_label = str(row[0]).strip()
                    val_str = str(row[1]).strip()
                    quote = " | ".join(str(cell).strip() for cell in row if str(cell).strip())
                    if headers:
                        quote = f"{' | '.join(headers)} :: {quote}"
                    cand = _build_candidate(
                        company=company,
                        raw_metric=metric_label,
                        raw_value=val_str,
                        explicit_unit=None,
                        page_number=table.get("page_number", page_number),
                        source_file=source_file,
                        exact_quote=quote,
                        explicit_variant=table.get("variant"),
                    )
                    if cand:
                        candidates.append(cand)
            else:
                metric_label = (
                    table.get("metric")
                    or table.get("metric_name")
                    or table.get("name")
                    or table.get("particulars")
                    or table.get("label")
                )
                raw_val = table.get("value") if "value" in table else table.get("amount")
                if metric_label and raw_val is not None:
                    cand = _build_candidate(
                        company=company,
                        raw_metric=str(metric_label),
                        raw_value=raw_val,
                        explicit_unit=table.get("unit"),
                        page_number=table.get("page_number") or table.get("page_num") or page_number,
                        source_file=table.get("source_file") or source_file,
                        exact_quote=table.get("exact_quote") or table.get("quote"),
                        explicit_variant=table.get("variant") or table.get("variant_tag") or table.get("scope"),
                    )
                    if cand:
                        candidates.append(cand)
        elif isinstance(table, list):
            for idx, row in enumerate(table):
                if not isinstance(row, list) or len(row) < 2:
                    continue
                metric_label = str(row[0]).strip()
                val_str = str(row[1]).strip()
                if idx == 0 and metric_label.lower() in {"metric", "particulars", "indicator", "item"}:
                    continue
                quote = " | ".join(str(cell).strip() for cell in row if str(cell).strip())
                cand = _build_candidate(
                    company=company,
                    raw_metric=metric_label,
                    raw_value=val_str,
                    explicit_unit=None,
                    page_number=page_number,
                    source_file=source_file,
                    exact_quote=quote,
                )
                if cand:
                    candidates.append(cand)

    return candidates


def _extract_from_raw_text(
    raw_text: Optional[str],
    company: str,
    page_number: Optional[int],
    source_file: Optional[str],
) -> List[MetricCandidate]:
    """Extract metric candidates from zoned raw text lines and sentences."""
    if not raw_text:
        return []

    candidates: List[MetricCandidate] = []
    segments = [seg.strip() for seg in re.split(r"[\r\n]+|(?<=[.!?])\s+(?=[A-Z])", raw_text) if seg.strip()]

    for segment in segments:
        match = _LINE_COLON_PATTERN.match(segment) or _PROSE_METRIC_PATTERN.match(segment)
        if not match:
            continue
        label = match.group("label").strip()
        rest = match.group("rest").strip()
        cand = _build_candidate(
            company=company,
            raw_metric=label,
            raw_value=rest,
            explicit_unit=None,
            page_number=page_number,
            source_file=source_file,
            exact_quote=segment,
        )
        if cand:
            candidates.append(cand)

    return candidates


def extract_candidates(payload: RawExtractedPayload) -> List[MetricCandidate]:
    """Parse all documents (raw_text, tables, pages, extracted_metrics) into candidates."""
    candidates: List[MetricCandidate] = []

    def _process_chunk(
        company: str,
        source_file: Optional[str],
        page_number: Optional[int],
        raw_text: Optional[str],
        tables: List[Any],
        extracted_metrics: List[Dict[str, Any]],
    ) -> None:
        for item in extracted_metrics:
            metric_label = item.get("metric") or item.get("metric_name") or item.get("name")
            if not metric_label:
                continue
            cand = _build_candidate(
                company=company,
                raw_metric=str(metric_label),
                raw_value=item.get("value"),
                explicit_unit=item.get("unit"),
                page_number=item.get("page_number") or item.get("page_num") or page_number,
                source_file=item.get("source_file") or source_file,
                exact_quote=item.get("exact_quote") or item.get("quote"),
                explicit_variant=item.get("variant") or item.get("variant_tag") or item.get("scope"),
            )
            if cand:
                candidates.append(cand)

        candidates.extend(_extract_from_tables(tables, company, page_number, source_file))
        candidates.extend(_extract_from_raw_text(raw_text, company, page_number, source_file))

    for doc in payload.documents:
        company = normalize_company_name(doc.company, doc.source_file)
        if not company:
            continue

        if doc.pages:
            for page in doc.pages:
                page_company = normalize_company_name(page.get("company"), page.get("source_file")) or company
                _process_chunk(
                    company=page_company,
                    source_file=page.get("source_file") or doc.source_file,
                    page_number=page.get("page_number") or page.get("page_num") or doc.page_number,
                    raw_text=page.get("raw_text"),
                    tables=page.get("tables", []),
                    extracted_metrics=page.get("extracted_metrics", []),
                )
        else:
            _process_chunk(
                company=company,
                source_file=doc.source_file,
                page_number=doc.page_number,
                raw_text=doc.raw_text,
                tables=doc.tables,
                extracted_metrics=doc.extracted_metrics,
            )

    return candidates


def _disambiguation_rank(candidate: MetricCandidate) -> Tuple[int, int, int, int]:
    """Rank candidates according to the multi-value disambiguation hierarchy:

    1. Prefer Consolidated over Standalone (consolidated=2 > unspecified=1 > standalone=0).
    2. Prefer Adjusted (excluding one-offs / labour codes) over Reported for operating
       metrics (adjusted=2 > reported=1 > unspecified=0).
    3. Prefer candidates with explicit page_number and longer/richer citation quotes.
    """
    scope_score = {"consolidated": 2, "unspecified": 1, "standalone": 0}.get(candidate.scope, 1)

    if candidate.canonical_key in OPERATING_METRIC_KEYS:
        adj_score = {"adjusted": 2, "reported": 1, "unspecified": 0}.get(candidate.adjustment, 0)
    else:
        adj_score = {"adjusted": 2, "reported": 1, "unspecified": 0}.get(candidate.adjustment, 0)

    has_page = 1 if candidate.page_number is not None else 0
    quote_len = len(candidate.exact_quote or "")
    return (scope_score, adj_score, has_page, quote_len)


def disambiguate_and_normalize(
    candidates: List[MetricCandidate],
) -> Tuple[MatrixResponse, List[Dict[str, Any]]]:
    """Disambiguate multi-value candidates, enforce 3-company backfill, and build MatrixResponse.

    Citation & Refusal Constraint:
    - Every discovered canonical metric is evaluated across all 3 target companies
      (TCS, Infosys, HCLTech).
    - Missing companies are explicitly backfilled with value=None, unit=None,
      page_number=None, exact_quote=None, status='not_found', and
      display_value='Not found in reports'. No values are ever guessed or inferred.
    """
    grouped: Dict[str, Dict[str, List[MetricCandidate]]] = {}
    display_names: Dict[str, str] = {}

    for cand in candidates:
        grouped.setdefault(cand.canonical_key, {}).setdefault(cand.company, []).append(cand)
        display_names.setdefault(cand.canonical_key, cand.metric_display_name)

    matrix_rows: List[MatrixRow] = []
    db_records: List[Dict[str, Any]] = []
    counts = {"common": 0, "partial": 0, "unique": 0}

    for canonical_key in sorted(grouped.keys()):
        company_map = grouped[canonical_key]
        verified_count = sum(1 for comp in TARGET_COMPANIES if company_map.get(comp))

        if verified_count == 3:
            category = "Common (3/3)"
            counts["common"] += 1
        elif verified_count == 2:
            category = "Partial (2/3)"
            counts["partial"] += 1
        elif verified_count == 1:
            category = "Unique (1/3)"
            counts["unique"] += 1
        else:
            continue

        companies_detail: Dict[str, CompanyMetricDetail] = {}
        display_name = display_names[canonical_key]

        for company in TARGET_COMPANIES:
            comp_candidates = company_map.get(company, [])
            if not comp_candidates:
                detail = CompanyMetricDetail(
                    company=company,
                    value=None,
                    unit=None,
                    page_number=None,
                    source_file=None,
                    exact_quote=None,
                    status="not_found",
                    variant_tag="primary",
                    display_value=NOT_FOUND_TEXT,
                )
                companies_detail[company] = detail
                db_records.append(
                    {
                        "canonical_key": canonical_key,
                        "metric_display_name": display_name,
                        "category": category,
                        "company": company,
                        "value": None,
                        "unit": None,
                        "page_number": None,
                        "source_file": None,
                        "exact_quote": None,
                        "status": "not_found",
                        "variant_tag": "primary",
                        "is_primary": True,
                    }
                )
                continue

            ranked = sorted(comp_candidates, key=_disambiguation_rank, reverse=True)
            primary = ranked[0]
            primary_tag = _determine_variant_tag(primary.scope, primary.adjustment, is_primary=True)

            formatted_val = f"{primary.value:g} {primary.unit}".strip() if primary.unit else f"{primary.value:g}"
            companies_detail[company] = CompanyMetricDetail(
                company=company,
                value=primary.value,
                unit=primary.unit,
                page_number=primary.page_number,
                source_file=primary.source_file,
                exact_quote=primary.exact_quote,
                status="verified",
                variant_tag=primary_tag,
                display_value=formatted_val,
            )

            seen_tags = {primary_tag}
            db_records.append(
                {
                    "canonical_key": canonical_key,
                    "metric_display_name": display_name,
                    "category": category,
                    "company": company,
                    "value": primary.value,
                    "unit": primary.unit,
                    "page_number": primary.page_number,
                    "source_file": primary.source_file,
                    "exact_quote": primary.exact_quote,
                    "status": "verified",
                    "variant_tag": primary_tag,
                    "is_primary": True,
                }
            )

            for idx, variant in enumerate(ranked[1:], start=2):
                var_tag = _determine_variant_tag(variant.scope, variant.adjustment, is_primary=False)
                if var_tag in seen_tags:
                    var_tag = f"{var_tag}_{idx}"
                seen_tags.add(var_tag)
                db_records.append(
                    {
                        "canonical_key": canonical_key,
                        "metric_display_name": display_name,
                        "category": category,
                        "company": company,
                        "value": variant.value,
                        "unit": variant.unit,
                        "page_number": variant.page_number,
                        "source_file": variant.source_file,
                        "exact_quote": variant.exact_quote,
                        "status": "verified",
                        "variant_tag": var_tag,
                        "is_primary": False,
                    }
                )

        matrix_rows.append(
            MatrixRow(
                canonical_key=canonical_key,
                metric_display_name=display_name,
                category=category,
                companies=companies_detail,
            )
        )

    response = MatrixResponse(
        total_metrics=len(matrix_rows),
        counts=counts,
        matrix=matrix_rows,
    )
    return response, db_records


def build_matrix_from_rows(rows: List[Dict[str, Any]]) -> MatrixResponse:
    """Reconstruct a MatrixResponse from persisted primary SQLite rows."""
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(row["canonical_key"], []).append(row)

    matrix_rows: List[MatrixRow] = []
    counts = {"common": 0, "partial": 0, "unique": 0}

    for canonical_key in sorted(grouped.keys()):
        comp_rows = grouped[canonical_key]
        by_company = {r["company"]: r for r in comp_rows}
        display_name = comp_rows[0]["metric_display_name"]
        category = comp_rows[0]["category"]

        if category == "Common (3/3)":
            counts["common"] += 1
        elif category == "Partial (2/3)":
            counts["partial"] += 1
        elif category == "Unique (1/3)":
            counts["unique"] += 1

        companies_detail: Dict[str, CompanyMetricDetail] = {}
        for company in TARGET_COMPANIES:
            rec = by_company.get(company)
            if not rec or rec["status"] == "not_found":
                companies_detail[company] = CompanyMetricDetail(
                    company=company,
                    value=None,
                    unit=None,
                    page_number=None,
                    source_file=None,
                    exact_quote=None,
                    status="not_found",
                    variant_tag=rec["variant_tag"] if rec else "primary",
                    display_value=NOT_FOUND_TEXT,
                )
            else:
                val = rec["value"]
                unit = rec["unit"]
                formatted_val = f"{val:g} {unit}".strip() if (val is not None and unit) else (f"{val:g}" if val is not None else NOT_FOUND_TEXT)
                companies_detail[company] = CompanyMetricDetail(
                    company=company,
                    value=val,
                    unit=unit,
                    page_number=rec["page_number"],
                    source_file=rec["source_file"],
                    exact_quote=rec["exact_quote"],
                    status="verified",
                    variant_tag=rec["variant_tag"],
                    display_value=formatted_val,
                )

        matrix_rows.append(
            MatrixRow(
                canonical_key=canonical_key,
                metric_display_name=display_name,
                category=category,
                companies=companies_detail,
            )
        )

    return MatrixResponse(
        total_metrics=len(matrix_rows),
        counts=counts,
        matrix=matrix_rows,
    )


def build_plotly_comparison(
    canonical_key: str,
    rows: List[Dict[str, Any]],
) -> PlotlyComparisonResponse:
    """Format a single canonical metric across TCS, Infosys, and HCLTech for Plotly bar charts."""
    by_company = {r["company"]: r for r in rows}
    display_name = rows[0]["metric_display_name"]
    category = rows[0]["category"]

    data_points: List[PlotlyCompanyPoint] = []
    for company in TARGET_COMPANIES:
        rec = by_company.get(company)
        if not rec or rec["status"] == "not_found":
            data_points.append(
                PlotlyCompanyPoint(
                    company=company,
                    value=None,
                    unit=None,
                    page_num=None,
                    exact_quote=None,
                    source_file=None,
                    status="not_found",
                    variant_tag=rec["variant_tag"] if rec else "primary",
                    display_label=NOT_FOUND_TEXT,
                )
            )
        else:
            val = rec["value"]
            unit = rec["unit"]
            label = f"{val:g} {unit}".strip() if (val is not None and unit) else f"{val:g}"
            data_points.append(
                PlotlyCompanyPoint(
                    company=company,
                    value=val,
                    unit=unit,
                    page_num=rec["page_number"],
                    exact_quote=rec["exact_quote"],
                    source_file=rec["source_file"],
                    status="verified",
                    variant_tag=rec["variant_tag"],
                    display_label=label,
                )
            )

    return PlotlyComparisonResponse(
        canonical_key=canonical_key,
        metric_display_name=display_name,
        category=category,
        data=data_points,
    )
