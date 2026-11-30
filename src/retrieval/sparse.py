"""Dependency-light BM25 retrieval over authoritative child chunks."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from hashlib import sha256
import json
import math
import re

from src.schemas import Chunk, RetrievalTarget

from .config import SearchHit


_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[.'/-][A-Za-z0-9]+)*", re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Tokenize deterministically while retaining financial periods/numbers."""

    return [token.casefold() for token in _TOKEN_RE.findall(text)]


def _metadata_values(value: object) -> set[str]:
    if value is None:
        return set()
    text = str(value)
    return {
        item.strip().casefold()
        for item in re.split(r"[|,;]", text)
        if item.strip()
    }


def chunk_matches(
    chunk: Chunk,
    target: RetrievalTarget,
    *,
    financial_periods: Sequence[str] = (),
    document_ids: Sequence[str] = (),
) -> bool:
    """Apply the same explicit filters before ranking a child chunk."""

    if target.company_ids and chunk.company_id not in target.company_ids:
        return False
    if target.report_years and chunk.report_year not in target.report_years:
        return False
    if target.chunk_types and chunk.chunk_type not in target.chunk_types:
        return False
    if target.reporting_scope is not None and chunk.reporting_scope != target.reporting_scope:
        return False
    if document_ids and chunk.document_id not in document_ids:
        return False
    if financial_periods:
        available = _metadata_values(chunk.metadata.get("financial_period"))
        available.update(_metadata_values(chunk.metadata.get("financial_periods")))
        # Narrative chunks often have no block-level period. In that case the
        # report year is authoritative; explicit periods still take priority.
        if not available:
            available.add(chunk.report_year.casefold())
        requested = {value.casefold() for value in financial_periods}
        if not available.intersection(requested):
            return False
    return True


class BM25Index:
    """Rebuildable BM25 index whose keys are stable Stage 3 child IDs."""

    def __init__(self, chunks: Iterable[Chunk] = (), *, k1: float = 1.5, b: float = 0.75):
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("BM25 requires k1 > 0 and 0 <= b <= 1")
        self.k1 = k1
        self.b = b
        self._chunks: dict[str, Chunk] = {}
        self._terms: dict[str, Counter[str]] = {}
        self._document_frequency: Counter[str] = Counter()
        self._average_length = 0.0
        self.version = "empty"
        self.rebuild(chunks)

    @property
    def chunk_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._chunks))

    def rebuild(self, chunks: Iterable[Chunk]) -> str:
        """Replace the derived index; identical input yields the same version."""

        records = list(chunks)
        identifiers = [chunk.chunk_id for chunk in records]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("BM25 corpus chunk IDs must be unique")
        self._chunks = {chunk.chunk_id: chunk for chunk in records}
        self._terms = {
            chunk.chunk_id: Counter(tokenize(chunk.embedding_text)) for chunk in records
        }
        self._document_frequency = Counter()
        for terms in self._terms.values():
            self._document_frequency.update(terms.keys())
        self._average_length = (
            sum(sum(terms.values()) for terms in self._terms.values()) / len(records)
            if records
            else 0.0
        )
        payload = [
            (chunk.chunk_id, chunk.embedding_text)
            for chunk in sorted(records, key=lambda item: item.chunk_id)
        ]
        self.version = sha256(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return self.version

    def search(
        self,
        target: RetrievalTarget,
        *,
        top_k: int = 20,
        financial_periods: Sequence[str] = (),
        document_ids: Sequence[str] = (),
    ) -> list[SearchHit]:
        if top_k < 1:
            raise ValueError("top_k must be positive")
        query_terms = tokenize(target.query)
        if not query_terms or not self._chunks:
            return []
        corpus_size = len(self._chunks)
        scores: list[tuple[str, float]] = []
        for chunk_id, chunk in self._chunks.items():
            if not chunk_matches(
                chunk,
                target,
                financial_periods=financial_periods,
                document_ids=document_ids,
            ):
                continue
            terms = self._terms[chunk_id]
            length = sum(terms.values())
            score = 0.0
            for term in query_terms:
                frequency = terms.get(term, 0)
                if not frequency:
                    continue
                document_frequency = self._document_frequency.get(term, 0)
                inverse_frequency = math.log(
                    1.0
                    + (corpus_size - document_frequency + 0.5)
                    / (document_frequency + 0.5)
                )
                normalization = frequency + self.k1 * (
                    1.0
                    - self.b
                    + self.b * length / (self._average_length or 1.0)
                )
                score += inverse_frequency * frequency * (self.k1 + 1.0) / normalization
            if score > 0:
                scores.append((chunk_id, score))
        scores.sort(key=lambda item: (-item[1], item[0]))
        return [
            SearchHit(chunk_id=chunk_id, score=score, rank=rank, method="bm25")
            for rank, (chunk_id, score) in enumerate(scores[:top_k], start=1)
        ]
