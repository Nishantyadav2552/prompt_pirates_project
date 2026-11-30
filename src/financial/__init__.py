"""Evidence-grounded financial extraction and comparison services."""

from .catalog import MetricCatalog
from .comparison import build_comparison, calculate_difference, calculate_percentage_change
from .extraction import extract_metric_candidates
from .lookup import lookup_metrics
from .pipeline import extract_financial_facts, persist_extraction

__all__ = [
    "MetricCatalog",
    "build_comparison",
    "calculate_difference",
    "calculate_percentage_change",
    "extract_financial_facts",
    "extract_metric_candidates",
    "lookup_metrics",
    "persist_extraction",
]
