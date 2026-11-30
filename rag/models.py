"""Provisional Pydantic models for preprocessing schema version 1.0.0.

The official schema documents were not present in the workspace when this
subsystem was implemented. Unknown fields are retained to avoid changing the
preprocessor's contract during initial integration.
"""

from __future__ import annotations

from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator


ContentType = Literal[
    "text",
    "table",
    "metric",
    "kpi",
    "dashboard",
    "chart",
    "image",
    "diagram",
    "timeline",
    "risk_matrix",
    "map",
    "organization_chart",
    "case_study",
    "footnote",
    "recognition",
    "glossary",
    "assurance_statement",
    "unclassified_visual",
    "other",
]
SUPPORTED_CONTENT_TYPES = get_args(ContentType)


class ExtensibleModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class ReportMetadata(ExtensibleModel):
    report_id: str = Field(min_length=1)
    company: str = Field(min_length=1)
    company_full_name: str | None = None
    report_title: str | None = None
    fiscal_year: str | int
    reporting_period: str | None = None
    total_pages: int | None = Field(default=None, ge=0)
    currency: str | None = None
    report_type: str | None = None
    source_file: str | None = None
    language: str | None = None


class Relationships(ExtensibleModel):
    parent_block_id: str | None = None
    related_block_ids: list[str] = Field(default_factory=list)
    logical_group_id: str | None = None


class Extraction(ExtensibleModel):
    method: str | None = None
    status: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)
    verified: bool | None = None


class ContentBlock(ExtensibleModel):
    block_id: str = Field(min_length=1)
    content_type: ContentType
    title: str | None = None
    content: Any
    source: Any = None
    relationships: Relationships = Field(default_factory=Relationships)
    extraction: Extraction = Field(default_factory=Extraction)


class Page(ExtensibleModel):
    pdf_page: int = Field(ge=1)
    printed_page: str | int | None = None
    section: str | None = None
    subsection: str | None = None
    page_metadata: dict[str, Any] = Field(default_factory=dict)
    content_blocks: list[ContentBlock] = Field(default_factory=list)


class Report(ExtensibleModel):
    schema_version: Literal["1.0.0"]
    document_metadata: ReportMetadata
    pages: list[Page] = Field(min_length=1)
    extraction_summary: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def block_ids_are_unique(self) -> Report:
        identifiers = [
            block.block_id
            for page in self.pages
            for block in page.content_blocks
        ]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("block_id values must be unique within a report")
        return self
