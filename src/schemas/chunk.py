"""Parent and child chunk contracts shared by storage and retrieval."""

from typing import Any, Literal

from pydantic import Field, model_validator

from .common import CompanyId, Identifier, Provenance, ReportingScope, StrictModel


class ParentChunk(StrictModel):
    parent_id: Identifier
    document_id: Identifier
    parent_type: Literal["text", "table", "visual"]
    section_id: Identifier | None = None
    content: str | None = None
    structured_content: dict[str, Any] | None = None
    provenance: list[Provenance] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_payload(self) -> "ParentChunk":
        if self.content is None and self.structured_content is None:
            raise ValueError("parent chunk requires text or structured content")
        return self


class Chunk(StrictModel):
    chunk_id: Identifier
    document_id: Identifier
    parent_id: Identifier
    company_id: CompanyId
    company_name: str = Field(min_length=1)
    report_year: str = Field(min_length=1)
    chunk_type: Literal["text", "table", "visual"]
    section_id: Identifier | None = None
    section: str | None = None
    content: str = Field(min_length=1)
    embedding_text: str = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    table_id: Identifier | None = None
    reporting_scope: ReportingScope | None = None
    provenance: list[Provenance] = Field(min_length=1)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_pages(self) -> "Chunk":
        if self.page_end < self.page_start:
            raise ValueError("chunk page_end must not precede page_start")
        if self.chunk_type == "table" and self.table_id is None:
            raise ValueError("table chunks require table_id")
        return self


class ChunkBundle(StrictModel):
    document_id: Identifier
    parents: list[ParentChunk] = Field(default_factory=list)
    children: list[Chunk] = Field(default_factory=list)
    configuration_fingerprint: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_links(self) -> "ChunkBundle":
        parent_ids = {parent.parent_id for parent in self.parents}
        if len(parent_ids) != len(self.parents):
            raise ValueError("parent chunk IDs must be unique")
        child_ids = {child.chunk_id for child in self.children}
        if len(child_ids) != len(self.children):
            raise ValueError("child chunk IDs must be unique")
        if any(child.parent_id not in parent_ids for child in self.children):
            raise ValueError("every child must reference a parent in the bundle")
        if any(item.document_id != self.document_id for item in [*self.parents, *self.children]):
            raise ValueError("bundle items must share the bundle document_id")
        return self
