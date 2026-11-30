"""Deterministic financial arithmetic; values must come from report evidence."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum


class CalculationType(StrEnum):
    GROWTH = "growth"
    RATIO = "ratio"
    MARGIN = "margin"


@dataclass(frozen=True)
class CalculationResult:
    calculation_type: CalculationType
    value: Decimal
    formula: str
    unit: str
    evidence_citations: tuple[str, ...]


def calculate(
    calculation_type: CalculationType,
    *,
    current_value: Decimal | int | float | str | None = None,
    prior_value: Decimal | int | float | str | None = None,
    numerator: Decimal | int | float | str | None = None,
    denominator: Decimal | int | float | str | None = None,
    evidence_citations: tuple[str, ...] = (),
) -> CalculationResult:
    """Calculate a ratio/growth rate from explicit, cited source values."""
    try:
        if calculation_type == CalculationType.GROWTH:
            current = _decimal(current_value, "current_value")
            prior = _decimal(prior_value, "prior_value")
            if prior == 0:
                raise ValueError("prior_value cannot be zero for growth")
            value = (current - prior) / prior * Decimal(100)
            formula = "(current - prior) / prior * 100"
            unit = "%"
        else:
            top = _decimal(numerator, "numerator")
            bottom = _decimal(denominator, "denominator")
            if bottom == 0:
                raise ValueError("denominator cannot be zero")
            value = top / bottom
            if calculation_type == CalculationType.MARGIN:
                value *= Decimal(100)
                formula = "numerator / denominator * 100"
                unit = "%"
            else:
                formula = "numerator / denominator"
                unit = "x"
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("financial inputs must be valid decimal values") from exc

    if not evidence_citations:
        raise ValueError("at least one report citation is required")
    return CalculationResult(
        calculation_type=calculation_type,
        value=value,
        formula=formula,
        unit=unit,
        evidence_citations=evidence_citations,
    )


def _decimal(value: Decimal | int | float | str | None, name: str) -> Decimal:
    if value is None:
        raise ValueError(f"{name} is required")
    parsed = Decimal(str(value).replace(",", "").strip())
    if not parsed.is_finite():
        raise ValueError(f"{name} must be a finite decimal value")
    return parsed
