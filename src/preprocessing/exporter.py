"""Atomic ParsedDocument JSON export and artifact manifests."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from src.schemas import ParsedDocument

from .cache import atomic_write_text
from .validation import ValidationReport, require_valid, validate_parsed_document


@dataclass(frozen=True, slots=True)
class ArtifactManifest:
    json_path: Path
    json_sha256: str
    visual_assets: tuple[Path, ...]
    validation: ValidationReport


def export_parsed_document(
    document: ParsedDocument,
    output_dir: Path,
    *,
    project_root: Path | None = None,
    verify_assets: bool = True,
) -> ArtifactManifest:
    report = validate_parsed_document(
        document, project_root=project_root, verify_assets=verify_assets
    )
    require_valid(report)
    output_path = output_dir / "parsed_document.v1.json"
    payload = document.model_dump_json(indent=2)
    atomic_write_text(output_path, payload + "\n")
    digest = sha256(output_path.read_bytes()).hexdigest()
    assets = tuple(Path(item.asset_path) for item in [*document.charts, *document.figures])
    return ArtifactManifest(output_path, digest, assets, report)
