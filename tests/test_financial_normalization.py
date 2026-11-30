from decimal import Decimal

import pytest

from src.financial.normalization import convert_scale, normalize_period, normalize_value, parse_decimal


def test_decimal_sign_currency_percent_and_scale_normalization():
    assert parse_decimal("(1,234.50)") == Decimal("-1234.50")
    assert normalize_value("₹ 1,250 crore", target_scale="crore").value == Decimal("1250")
    assert normalize_value("1,000 million", currency="INR", unit="currency", target_scale="crore").value == Decimal("100")
    percent = normalize_value("24.5%", unit="percent", target_scale="crore")
    assert percent.value == Decimal("24.5") and percent.unit == "percent" and percent.scale is None
    assert convert_scale(Decimal("1"), "billion", "crore") == Decimal("100")


def test_financial_year_is_normalized_without_using_publication_year():
    assert normalize_period("FY 2024-25") == "FY2025"
    assert normalize_period("Year ended 31 March 2026") == "FY2026"


def test_missing_or_invalid_numbers_are_rejected_not_fabricated():
    with pytest.raises(ValueError, match="no explicit"):
        parse_decimal("not disclosed")
    with pytest.raises(ValueError, match="unsupported"):
        normalize_value("10 quadrillion", scale="quadrillion")
    with pytest.raises(ValueError, match="scale is absent"):
        normalize_value(
            "1000", currency="INR", unit="currency", target_scale="crore"
        )
