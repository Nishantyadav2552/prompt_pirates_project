"""Programmatically resolvable citation contracts."""

from pydantic import Field

from .common import CompanyId, Identifier, StrictModel


class Citation(StrictModel):
    citation_id: Identifier
    evidence_id: Identifier
    company_id: CompanyId
    company_name: str = Field(min_length=1)
    document_id: Identifier
    report_name: str = Field(min_length=1)
    pdf_pages: list[int] = Field(min_length=1)
    printed_pages: list[str] = Field(default_factory=list)
    section_path: list[str] = Field(default_factory=list)
    source_excerpt: str = Field(min_length=1)
    source_url: str | None = None
