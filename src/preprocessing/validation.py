"""Cross-artifact validation beyond the Pydantic wire contract."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

from src.schemas import ParsedDocument


@dataclass(slots=True)
class ValidationReport:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_parsed_document(
    document: ParsedDocument,
    *,
    project_root: Path | None = None,
    verify_assets: bool = True,
) -> ValidationReport:
    """Validate page references and generated visual assets."""

    errors: list[str] = []
    warnings: list[str] = []
    page_count = document.document.page_count

    for page in (
        document.extraction_summary.empty_pages
        + document.extraction_summary.scanned_pages
        + document.extraction_summary.fallback_pages
    ):
        if page < 1 or page > page_count:
            errors.append(f"summary references invalid PDF page {page}")

    root = project_root or Path.cwd()
    if verify_assets:
        for visual in [*document.charts, *document.figures]:
            asset = Path(visual.asset_path)
            resolved = asset if asset.is_absolute() else root / asset
            if not resolved.is_file():
                errors.append(f"missing visual asset: {visual.asset_path}")
                continue
            digest = sha256(resolved.read_bytes()).hexdigest()
            if digest != visual.asset_sha256:
                errors.append(f"visual checksum mismatch: {visual.asset_path}")
            if visual.interpretation_status == "unverified":
                warnings.append(f"unverified visual interpretation: {visual.asset_path}")

    return ValidationReport(valid=not errors, errors=errors, warnings=warnings)


def require_valid(report: ValidationReport) -> None:
    if not report.valid:
        raise ValueError("parsed document validation failed: " + "; ".join(report.errors))
