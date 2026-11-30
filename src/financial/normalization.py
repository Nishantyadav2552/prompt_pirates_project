"""Deterministic financial value, scale, period, and unit normalization."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re


SCALE_FACTORS = {
    None: Decimal(1),
    "unit": Decimal(1),
    "lakh": Decimal(100_000),
    "crore": Decimal(10_000_000),
    "million": Decimal(1_000_000),
    "billion": Decimal(1_000_000_000),
}


@dataclass(frozen=True, slots=True)
class NormalizedValue:
    value: Decimal
    currency: str | None
    unit: str
    scale: str | None


def parse_decimal(value: str) -> Decimal:
    text = value.strip()
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").replace(",", "")
    text = re.sub(r"(?:₹|Rs\.?|INR|US\$|USD|€|EUR|%|crore|cr\.?|lakh|million|mn|billion|bn)", "", text, flags=re.I)
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        raise ValueError(f"no explicit numeric value in {value!r}")
    try:
        number = Decimal(match.group())
    except InvalidOperation as exc:
        raise ValueError(f"invalid numeric value: {value!r}") from exc
    return -abs(number) if negative else number


def infer_currency(value: str, supplied: str | None = None) -> str | None:
    if supplied:
        return supplied.upper()
    if "₹" in value or re.search(r"\b(?:INR|Rs\.?)\b", value, re.I):
        return "INR"
    if "US$" in value or re.search(r"\bUSD\b", value, re.I):
        return "USD"
    if "€" in value or re.search(r"\bEUR\b", value, re.I):
        return "EUR"
    return None


def infer_scale(value: str, supplied: str | None = None) -> str | None:
    if supplied:
        key = supplied.casefold().rstrip("s")
        return {"cr": "crore", "mn": "million", "bn": "billion"}.get(key, key)
    for pattern, scale in ((r"\bcrores?\b|\bcr\.?\b", "crore"), (r"\blakhs?\b", "lakh"), (r"\bmillions?\b|\bmn\b", "million"), (r"\bbillions?\b|\bbn\b", "billion")):
        if re.search(pattern, value, re.I):
            return scale
    return None


def normalize_value(
    original: str,
    *,
    currency: str | None = None,
    unit: str | None = None,
    scale: str | None = None,
    target_scale: str | None = None,
) -> NormalizedValue:
    value = parse_decimal(original)
    is_percent = unit == "percent" or "%" in original
    normalized_unit = "percent" if is_percent else (unit or ("currency" if infer_currency(original, currency) else "count"))
    source_scale = None if is_percent else infer_scale(original, scale)
    destination = None if is_percent else (infer_scale("", target_scale) if target_scale else source_scale)
    if destination is not None and source_scale is None:
        raise ValueError("source financial scale is absent")
    if source_scale not in SCALE_FACTORS or destination not in SCALE_FACTORS:
        raise ValueError("unsupported financial scale")
    if source_scale != destination:
        value = value * SCALE_FACTORS[source_scale] / SCALE_FACTORS[destination]
    return NormalizedValue(value, infer_currency(original, currency), normalized_unit, destination)


def normalize_period(period: str | None) -> str | None:
    if not period:
        return None
    text = period.strip().upper().replace("–", "-")
    match = re.search(r"FY\s*(\d{2,4})(?:\s*[-/]\s*(\d{2,4}))?", text)
    if match:
        ending = match.group(2) or match.group(1)
        year = int(ending)
        if year < 100:
            year += 2000
        return f"FY{year}"
    match = re.search(r"(?:31\s+MARCH|MARCH\s+31)[,\s]+(20\d{2})", text)
    return f"FY{match.group(1)}" if match else period.strip()


def convert_scale(value: Decimal, source: str | None, target: str | None) -> Decimal:
    if source not in SCALE_FACTORS or target not in SCALE_FACTORS:
        raise ValueError("unsupported financial scale")
    return value * SCALE_FACTORS[source] / SCALE_FACTORS[target]
