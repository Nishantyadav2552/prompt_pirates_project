"""Shared module protocols; implementations belong to later phases."""

from pathlib import Path
from typing import Protocol, Sequence

from .schemas import (
    ChunkBundle,
    DocumentRecordInput,
    FinancialFact,
    ParsedDocument,
    RetrievalTarget,
    RetrievedEvidence,
)


class DocumentParser(Protocol):
    def parse(self, path: Path, metadata: DocumentRecordInput) -> ParsedDocument: ...


class DocumentChunker(Protocol):
    def chunk(self, document: ParsedDocument) -> ChunkBundle: ...


class ChunkIndexer(Protocol):
    def index(self, bundle: ChunkBundle) -> str: ...


class MetricLookup(Protocol):
    def lookup(self, targets: Sequence[RetrievalTarget]) -> list[FinancialFact]: ...


class EvidenceRetriever(Protocol):
    def retrieve(self, target: RetrievalTarget) -> list[RetrievedEvidence]: ...
