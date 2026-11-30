"""Structure-aware text chunking for validated preprocessing output.

This module deliberately consumes :class:`ParsedDocument`; it never opens or
parses the source PDF.  The lightweight token estimate is deterministic and is
intended for chunk sizing, not model billing.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import re
from typing import Iterable

from src.schemas.chunk import Chunk, ParentChunk
from src.schemas.common import Provenance
from src.schemas.content import ParsedDocument, TextBlock
from src.schemas.document import Section

from .config import ChunkingConfig, stable_chunk_id


_TOKEN_RE = re.compile(r"\w+(?:[-'’]\w+)*|[^\w\s]", re.UNICODE)
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])|\n+")


@dataclass(frozen=True, slots=True)
class SectionTextGroup:
    """Level-1 grouping of text blocks under one document section."""

    section_id: str | None
    section_title: str
    section_path: tuple[str, ...]
    blocks: tuple[TextBlock, ...]


@dataclass(frozen=True, slots=True)
class _Segment:
    text: str
    provenance: tuple[Provenance, ...]
    block_id: str


def estimate_tokens(text: str) -> int:
    """Return a stable, dependency-free approximation of tokenizer length."""

    return len(_TOKEN_RE.findall(text))


def group_text_by_section(document: ParsedDocument) -> list[SectionTextGroup]:
    """Group ordered text blocks by section while retaining section ancestry."""

    sections = {section.section_id: section for section in document.sections}
    grouped: OrderedDict[str | None, list[TextBlock]] = OrderedDict()
    for block in sorted(document.text_blocks, key=lambda item: item.reading_order):
        grouped.setdefault(block.section_id, []).append(block)

    result: list[SectionTextGroup] = []
    for section_id, blocks in grouped.items():
        section = sections.get(section_id) if section_id else None
        path = _section_path(section, sections)
        result.append(
            SectionTextGroup(
                section_id=section_id,
                section_title=section.title if section else "Unsectioned",
                section_path=path,
                blocks=tuple(blocks),
            )
        )
    return result


def chunk_text_document(
    document: ParsedDocument,
    config: ChunkingConfig | None = None,
) -> tuple[list[ParentChunk], list[Chunk]]:
    """Create level-2 parents and level-3 children from parsed text blocks."""

    config = config or ChunkingConfig()
    parents: list[ParentChunk] = []
    children: list[Chunk] = []

    for group in group_text_by_section(document):
        segments = _segments_for_blocks(group.blocks, config.parent_tokens)
        for parent_number, parent_segments in enumerate(
            _pack_segments(segments, config.parent_tokens, minimum=800)
        ):
            parent_content = _join_segments(parent_segments)
            parent_provenance = _unique_provenance(parent_segments)
            parent_id = stable_chunk_id(
                "parent",
                document.document.document_id,
                "text",
                group.section_id or "unsectioned",
                parent_number,
                parent_content,
            )
            parents.append(
                ParentChunk(
                    parent_id=parent_id,
                    document_id=document.document.document_id,
                    parent_type="text",
                    section_id=group.section_id,
                    content=parent_content,
                    provenance=parent_provenance,
                )
            )

            child_groups = _pack_children(
                parent_segments,
                target=config.child_tokens,
                overlap=config.child_overlap_tokens,
            )
            for child_number, child_segments in enumerate(child_groups):
                content = _join_segments(child_segments)
                provenance = _unique_provenance(child_segments)
                pages = [source.pdf_page for source in provenance]
                block_ids = list(dict.fromkeys(segment.block_id for segment in child_segments))
                child_id = stable_chunk_id("chunk", parent_id, child_number, content)
                metadata: dict[str, str | int | float | bool | None] = {
                    "section_path": " > ".join(group.section_path),
                    "source_block_ids": ",".join(block_ids),
                    "parent_sequence": parent_number,
                    "child_sequence": child_number,
                    "estimated_tokens": estimate_tokens(content),
                    "printed_pages": ",".join(
                        dict.fromkeys(source.printed_page for source in provenance if source.printed_page)
                    ),
                }
                children.append(
                    Chunk(
                        chunk_id=child_id,
                        document_id=document.document.document_id,
                        parent_id=parent_id,
                        company_id=document.document.company_id,
                        company_name=document.document.company_name,
                        report_year=document.document.report_year,
                        chunk_type="text",
                        section_id=group.section_id,
                        section=group.section_title,
                        content=content,
                        embedding_text=_embedding_text(group, content),
                        page_start=min(pages),
                        page_end=max(pages),
                        provenance=provenance,
                        metadata=metadata,
                    )
                )

    return parents, children


def _section_path(section: Section | None, sections: dict[str, Section]) -> tuple[str, ...]:
    if section is None:
        return ("Unsectioned",)
    path: list[str] = []
    seen: set[str] = set()
    current: Section | None = section
    while current is not None and current.section_id not in seen:
        seen.add(current.section_id)
        path.append(current.title)
        current = sections.get(current.parent_section_id) if current.parent_section_id else None
    return tuple(reversed(path))


def _segments_for_blocks(blocks: Iterable[TextBlock], maximum: int) -> list[_Segment]:
    segments: list[_Segment] = []
    for block in blocks:
        text = block.cleaned_text.strip()
        if not text:
            continue
        # Headings and list entries remain atomic when possible. Paragraphs are
        # split at sentence boundaries before the word-level last resort.
        pieces = [text] if block.block_type in {"heading", "list"} else _split_sentences(text)
        for piece in pieces:
            for bounded_piece in _split_oversized(piece, maximum):
                segments.append(
                    _Segment(
                        text=bounded_piece,
                        provenance=tuple(block.provenance),
                        block_id=block.block_id,
                    )
                )
    return segments


def _split_sentences(text: str) -> list[str]:
    return [piece.strip() for piece in _SENTENCE_RE.split(text) if piece.strip()]


def _split_oversized(text: str, maximum: int) -> list[str]:
    if estimate_tokens(text) <= maximum:
        return [text]
    words = text.split()
    pieces: list[str] = []
    current: list[str] = []
    for word in words:
        if current and estimate_tokens(" ".join([*current, word])) > maximum:
            pieces.append(" ".join(current))
            current = []
        current.append(word)
    if current:
        pieces.append(" ".join(current))
    return pieces


def _pack_segments(
    segments: list[_Segment], target: int, *, minimum: int
) -> list[list[_Segment]]:
    groups: list[list[_Segment]] = []
    current: list[_Segment] = []
    current_tokens = 0
    for segment in segments:
        size = estimate_tokens(segment.text)
        if current and current_tokens >= minimum and current_tokens + size > target:
            groups.append(current)
            current = []
            current_tokens = 0
        current.append(segment)
        current_tokens += size
    if current:
        # Avoid a tiny trailing parent when it can be folded into the previous
        # one without exceeding the contract maximum.
        if groups and current_tokens < minimum:
            combined = estimate_tokens(_join_segments([*groups[-1], *current]))
            if combined <= 1200:
                groups[-1].extend(current)
            else:
                groups.append(current)
        else:
            groups.append(current)
    return groups


def _pack_children(segments: list[_Segment], target: int, overlap: int) -> list[list[_Segment]]:
    expanded: list[_Segment] = []
    for segment in segments:
        expanded.extend(
            _Segment(text=piece, provenance=segment.provenance, block_id=segment.block_id)
            for piece in _split_oversized(segment.text, target)
        )

    groups: list[list[_Segment]] = []
    cursor = 0
    while cursor < len(expanded):
        group: list[_Segment] = []
        size = 0
        end = cursor
        while end < len(expanded):
            candidate_size = estimate_tokens(expanded[end].text)
            if group and size + candidate_size > target:
                break
            group.append(expanded[end])
            size += candidate_size
            end += 1
        if not group:  # Defensive; oversized segments were already bounded.
            group = [expanded[cursor]]
            end = cursor + 1
        groups.append(group)
        if end >= len(expanded):
            break

        # Resume at a sentence/segment boundary while retaining approximately
        # the requested trailing context. Always advance at least one segment.
        overlap_size = 0
        next_cursor = end
        while next_cursor > cursor + 1:
            candidate = estimate_tokens(expanded[next_cursor - 1].text)
            if overlap_size + candidate > overlap and overlap_size:
                break
            overlap_size += candidate
            next_cursor -= 1
            if overlap_size >= overlap:
                break
        cursor = max(cursor + 1, next_cursor)
    return groups


def _join_segments(segments: Iterable[_Segment]) -> str:
    return "\n\n".join(segment.text.strip() for segment in segments if segment.text.strip())


def _unique_provenance(segments: Iterable[_Segment]) -> list[Provenance]:
    unique: OrderedDict[str, Provenance] = OrderedDict()
    for segment in segments:
        for source in segment.provenance:
            key = source.model_dump_json(exclude_none=True)
            unique.setdefault(key, source)
    return list(unique.values())


def _embedding_text(group: SectionTextGroup, content: str) -> str:
    heading = " > ".join(group.section_path)
    return f"Section: {heading}\n\n{content}"
