"""Evidence-preserving metric candidate extraction from ParsedDocument."""

from hashlib import sha256
import re

from src.schemas import ParsedDocument, ReportingScope

from .catalog import MetricCatalog
from .models import MetricCandidate
from .normalization import infer_currency, infer_scale, normalize_period, parse_decimal


_VALUE_RE = re.compile(
    r"(?:₹|Rs\.?|INR|US\$|USD|€|EUR)?\s*\(?[-+]?\d[\d,]*(?:\.\d+)?\)?\s*(?:%|crore|cr\.?|lakh|million|mn|billion|bn)?",
    re.I,
)
_PERIOD_RE = re.compile(r"FY\s*\d{2,4}(?:\s*[-/]\s*\d{2,4})?|(?:31\s+March|March\s+31)[,\s]+20\d{2}", re.I)


def extract_metric_candidates(
    document: ParsedDocument, catalog: MetricCatalog
) -> list[MetricCandidate]:
    candidates: list[MetricCandidate] = []
    record = document.document
    for table in document.tables:
        columns = {item.column_index: item for item in table.columns}
        for row in table.rows:
            label = " > ".join(row.label_path).strip() or table.title or "Unlabelled table row"
            for cell in row.cells:
                column = columns[cell.column_index]
                try:
                    parse_decimal(cell.value_original)
                except ValueError:
                    continue
                # A numeric row-label cell is retained only when it has a period/value column.
                period = normalize_period(column.financial_period) or _period_from_text(" ".join(column.header_path))
                if cell.column_index == min(columns) and not period and len(columns) > 1:
                    continue
                candidates.append(
                    _candidate(
                        document,
                        source_kind="table",
                        source_id=table.table_id,
                        label=label,
                        value=cell.value_original,
                        currency=column.currency or table.currency,
                        unit=column.unit or table.unit,
                        scale=column.scale or table.scale,
                        period=period or (normalize_period(table.financial_periods[0]) if len(table.financial_periods) == 1 else None),
                        scope=table.reporting_scope,
                        provenance=cell.provenance,
                        extraction_method="structured_table",
                        source_verification_status=table.verification_status,
                        context=" ".join(filter(None, [table.title, table.caption, *table.footnotes])),
                    )
                )
    for kpi in document.kpis:
        try:
            parse_decimal(kpi.raw_value)
        except ValueError:
            continue
        candidates.append(
            _candidate(
                document,
                source_kind="kpi",
                source_id=kpi.kpi_id,
                label=kpi.original_label,
                value=kpi.raw_value,
                currency=kpi.currency,
                unit=kpi.unit,
                scale=kpi.scale,
                period=normalize_period(kpi.reporting_period),
                scope=_scope(kpi.context or ""),
                provenance=kpi.provenance,
                extraction_method="kpi_dashboard",
                source_verification_status=kpi.verification_status,
                context=kpi.context or "",
            )
        )
    for chart in document.charts:
        if chart.interpretation_status != "verified_labels":
            continue
        for point in chart.data_points:
            if point.verification_status != "explicit_label":
                continue
            label = " ".join(filter(None, [point.series, chart.title, point.label]))
            candidates.append(
                _candidate(
                    document,
                    source_kind="chart",
                    source_id=chart.chart_id,
                    label=label or "Chart data label",
                    value=point.value_original,
                    currency=None,
                    unit=chart.unit,
                    scale=None,
                    period=normalize_period(point.label),
                    scope=_scope(" ".join(filter(None, [chart.title, chart.caption]))),
                    provenance=chart.provenance,
                    extraction_method="verified_chart_label",
                    source_verification_status=point.verification_status,
                    context=" ".join(filter(None, [chart.title, chart.caption])),
                )
            )
    aliases = sorted(catalog.aliases, key=len, reverse=True)
    for block in document.text_blocks:
        candidates.extend(_text_candidates(document, block.block_id, block.cleaned_text, block.provenance, "narrative", aliases))
    for figure in document.figures:
        text = " ".join(filter(None, [figure.caption, figure.associated_text, figure.searchable_description]))
        candidates.extend(_text_candidates(document, figure.figure_id, text, figure.provenance, "figure", aliases))
    for block in document.fallback_blocks:
        if block.raw_text:
            candidates.extend(_text_candidates(document, block.block_id, block.raw_text, block.provenance, "fallback", aliases))
    unique = {item.candidate_id: item for item in candidates}
    return list(unique.values())


def _text_candidates(document, source_id, text, provenance, source_kind, aliases):
    results = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        matches = list(_VALUE_RE.finditer(sentence))
        for match in matches:
            value = match.group().strip()
            try:
                parse_decimal(value)
            except ValueError:
                continue
            prefix = sentence[: match.start()].strip(" :-–")
            known = next((alias for alias in aliases if re.search(rf"\b{re.escape(alias)}\b", prefix, re.I)), None)
            label = known or " ".join(prefix.split()[-8:])
            if not label or label.casefold() in {"fy", "year"}:
                continue
            context = sentence.strip()
            results.append(
                _candidate(
                    document,
                    source_kind=source_kind,
                    source_id=source_id,
                    label=label,
                    value=value,
                    currency=None,
                    unit="percent" if "%" in value else None,
                    scale=None,
                    period=_period_from_text(sentence),
                    scope=_scope(sentence),
                    provenance=provenance,
                    extraction_method=f"{source_kind}_rule",
                    source_verification_status=None,
                    context=context,
                )
            )
    return results


def _candidate(document, *, source_kind, source_id, label, value, currency, unit, scale, period, scope, provenance, extraction_method, source_verification_status, context):
    adjusted = re.search(
        r"\b(?:adjusted|underlying|excluding\s+(?:exceptional|one[- ]?time|one[- ]?off)|before\s+(?:exceptional|one[- ]?time|one[- ]?off))\b",
        context,
        re.I,
    )
    reported = re.search(
        r"\b(?:reported|including\s+(?:exceptional|one[- ]?time|one[- ]?off)|after\s+(?:exceptional|one[- ]?time|one[- ]?off))\b",
        context,
        re.I,
    )
    adjustment = "adjusted" if adjusted else ("reported" if reported else None)
    payload = "\x1f".join([document.document.document_id, source_kind, source_id, label, value, period or ""])
    return MetricCandidate(
        candidate_id=f"candidate-{sha256(payload.encode()).hexdigest()[:24]}",
        document_id=document.document.document_id,
        company_id=document.document.company_id,
        source_kind=source_kind,
        source_id=source_id,
        original_label=label.strip(),
        original_value=value.strip(),
        currency=infer_currency(value, currency),
        unit="percent" if unit and unit.casefold() in {"%", "percent", "percentage"} else unit,
        scale=infer_scale(value, scale),
        financial_period=period,
        reporting_scope=scope,
        adjustment_basis=adjustment,
        extraction_method=extraction_method,
        source_verification_status=source_verification_status,
        provenance=provenance,
    )


def _period_from_text(text: str) -> str | None:
    match = _PERIOD_RE.search(text)
    return normalize_period(match.group()) if match else None


def _scope(text: str) -> ReportingScope:
    if re.search(r"\bconsolidated\b", text, re.I):
        return ReportingScope.CONSOLIDATED
    if re.search(r"\bstandalone\b", text, re.I):
        return ReportingScope.STANDALONE
    if re.search(r"\bsegment\b", text, re.I):
        return ReportingScope.SEGMENT
    return ReportingScope.UNKNOWN
