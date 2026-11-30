"""Evidence context construction and strict citation validation."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict

from rag.retrieval import RetrievedChunk

NOT_FOUND_ANSWER = (
    "I couldn't find that information in the supplied annual reports."
)
_CITATION_PATTERN = re.compile(r"\[(C\d+)\]")


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citation_id: str
    report_id: str
    company: str
    report_title: str
    fiscal_year: str
    pdf_page: int
    printed_page: str | None = None
    section: str | None = None
    block_id: str
    block_title: str | None = None
    source_file: str | None = None
    evidence_text: str

    @property
    def page_reference(self) -> str:
        page = f"PDF p. {self.pdf_page}"
        if self.printed_page:
            page += f", printed p. {self.printed_page}"
        return (
            f"{self.company}, {self.report_title} ({self.fiscal_year}), {page}"
        )


def build_evidence(
    hits: list[RetrievedChunk],
    parent_store: dict[str, dict[str, Any]],
    *,
    limit: int = 8,
) -> tuple[str, list[Citation]]:
    citations: list[Citation] = []
    contexts: list[str] = []
    seen: set[str] = set()
    parent_lookup = _parent_lookup(parent_store)
    selected_hits: list[tuple[RetrievedChunk, str]] = []

    for hit in hits:
        key = hit.chunk_id.rsplit("#", 1)[0]
        if key not in seen:
            selected_hits.append((hit, key))
            seen.add(key)
        if len(selected_hits) >= limit:
            break
        parent = parent_store.get(key)
        if parent is None:
            continue
        block = parent["block"]
        relationship = block.get("relationships") or {}
        related_ids = [
            relationship.get("parent_block_id"),
            *(relationship.get("related_block_ids") or []),
        ]
        group_id = relationship.get("logical_group_id")
        for related_id in related_ids:
            related_key = parent_lookup.get((parent["report_id"], related_id))
            if related_key and related_key not in seen:
                selected_hits.append((hit, related_key))
                seen.add(related_key)
        if group_id:
            for candidate_key, candidate in parent_store.items():
                candidate_group = (
                    candidate["block"].get("relationships") or {}
                ).get("logical_group_id")
                if (
                    candidate["report_id"] == parent["report_id"]
                    and candidate_group == group_id
                    and candidate_key not in seen
                ):
                    selected_hits.append((hit, candidate_key))
                    seen.add(candidate_key)
        if len(selected_hits) >= limit:
            selected_hits = selected_hits[:limit]
            break

    for hit, parent_id in selected_hits[:limit]:
        parent = parent_store.get(parent_id)
        if not parent:
            continue
        page = parent["page"]
        block = parent["block"]
        metadata = parent["document_metadata"]
        citation_id = f"C{len(citations) + 1}"
        evidence = hit.text if hit.chunk_id.rsplit("#", 1)[0] == parent_id else parent["text"]
        citation = Citation(
            citation_id=citation_id,
            report_id=parent["report_id"],
            company=str(metadata["company"]),
            report_title=str(metadata.get("report_title") or metadata["report_id"]),
            fiscal_year=str(metadata["fiscal_year"]),
            pdf_page=int(page["pdf_page"]),
            printed_page=(
                str(page["printed_page"]) if page.get("printed_page") is not None else None
            ),
            section=page.get("section"),
            block_id=str(block["block_id"]),
            block_title=block.get("title"),
            source_file=metadata.get("source_file"),
            evidence_text=evidence,
        )
        citations.append(citation)
        contexts.append(
            f"[{citation_id}] {citation.page_reference}"
            f"{f' — {citation.section}' if citation.section else ''}\n"
            f"Block: {citation.block_title or citation.block_id}\n"
            f"Evidence:\n{evidence}"
        )
    return "\n\n".join(contexts), citations


def validate_answer_citations(
    answer: str,
    citations: list[Citation],
) -> list[Citation] | None:
    allowed = {citation.citation_id for citation in citations}
    referenced = _CITATION_PATTERN.findall(answer)
    if not referenced or any(citation_id not in allowed for citation_id in referenced):
        return None
    used = set(referenced)
    return [citation for citation in citations if citation.citation_id in used]


def _parent_lookup(
    parent_store: dict[str, dict[str, Any]],
) -> dict[tuple[str, str], str]:
    return {
        (parent["report_id"], str(parent["block"]["block_id"])): key
        for key, parent in parent_store.items()
    }
