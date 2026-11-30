"""Common identifiers, enums, and provenance contracts."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class StrictModel(BaseModel):
    """Base contract that rejects accidental or misspelled fields."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class CompanyId(StrEnum):
    TCS = "tcs"
    INFOSYS = "infosys"
    HCLTECH = "hcltech"


class ReportingScope(StrEnum):
    CONSOLIDATED = "consolidated"
    STANDALONE = "standalone"
    SEGMENT = "segment"
    UNKNOWN = "unknown"


class BoundingBox(StrictModel):
    x0: float
    y0: float
    x1: float
    y1: float

    @model_validator(mode="after")
    def validate_dimensions(self) -> "BoundingBox":
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError("bounding box must have positive width and height")
        return self


class Provenance(StrictModel):
    document_id: Identifier
    pdf_page: int = Field(ge=1)
    printed_page: str | None = None
    section_path: list[str] = Field(default_factory=list)
    block_id: Identifier | None = None
    bbox: BoundingBox | None = None
    table_id: Identifier | None = None
    row_indices: list[int] = Field(default_factory=list)
    column_indices: list[int] = Field(default_factory=list)
    source_excerpt: str | None = None

    @model_validator(mode="after")
    def validate_indices(self) -> "Provenance":
        if any(index < 0 for index in self.row_indices + self.column_indices):
            raise ValueError("row and column indices must be zero-based non-negative values")
        return self
