"""Document registry and section schemas."""

from datetime import date
from enum import StrEnum

from pydantic import Field, HttpUrl, model_validator

from .common import CompanyId, Identifier, Provenance, StrictModel


class IngestionStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETE = "complete"
    COMPLETE_WITH_WARNINGS = "complete_with_warnings"
    FAILED = "failed"


class DocumentRecordInput(StrictModel):
    company_id: CompanyId
    company_name: str = Field(min_length=1)
    report_title: str = Field(min_length=1)
    report_year: str = Field(min_length=1)
    reporting_period_start: date
    reporting_period_end: date
    original_filename: str = Field(min_length=1)
    source_url: HttpUrl
    local_file_path: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_reporting_period(self) -> "DocumentRecordInput":
        if self.reporting_period_end < self.reporting_period_start:
            raise ValueError("reporting period end must not precede its start")
        return self


class DocumentRecord(DocumentRecordInput):
    document_id: Identifier
    file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    page_count: int = Field(gt=0)
    parser_name: str = Field(min_length=1)
    parser_version: str = Field(min_length=1)
    parser_config_hash: str = Field(min_length=1)
    ingestion_status: IngestionStatus = IngestionStatus.PENDING


class Section(StrictModel):
    section_id: Identifier
    parent_section_id: Identifier | None = None
    title: str = Field(min_length=1)
    level: int = Field(ge=0)
    reading_order: int = Field(ge=0)
    provenance: list[Provenance] = Field(min_length=1)
