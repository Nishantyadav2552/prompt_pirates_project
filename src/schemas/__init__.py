"""Stable public import surface for all shared contracts."""

from .chunk import Chunk, ChunkBundle, ParentChunk
from .citation import Citation
from .common import BoundingBox, CompanyId, Provenance, ReportingScope
from .content import (
    ChartBlock,
    ChartDataPoint,
    ExtractionSummary,
    ExtractionWarning,
    FallbackBlock,
    FigureBlock,
    KPIBlock,
    ParsedDocument,
    ParsedTable,
    ProcessedDocument,
    TableCell,
    TableColumn,
    TableRow,
    TextBlock,
)
from .document import DocumentRecord, DocumentRecordInput, IngestionStatus, Section
from .financial import FinancialFact, MetricDefinition
from .retrieval import RetrievalTarget, RetrievedEvidence

__all__ = [
    "BoundingBox",
    "ChartBlock",
    "ChartDataPoint",
    "Chunk",
    "ChunkBundle",
    "Citation",
    "CompanyId",
    "DocumentRecord",
    "DocumentRecordInput",
    "ExtractionSummary",
    "ExtractionWarning",
    "FallbackBlock",
    "FigureBlock",
    "FinancialFact",
    "IngestionStatus",
    "KPIBlock",
    "MetricDefinition",
    "ParentChunk",
    "ParsedDocument",
    "ParsedTable",
    "ProcessedDocument",
    "Provenance",
    "ReportingScope",
    "RetrievalTarget",
    "RetrievedEvidence",
    "Section",
    "TableCell",
    "TableColumn",
    "TableRow",
    "TextBlock",
]
