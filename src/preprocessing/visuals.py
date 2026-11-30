"""Visual asset and explicit KPI candidate extraction.

This module consumes the shared PyMuPDF inspection and optional Docling result.
It never performs a Docling conversion and never estimates values from visual
geometry. Values are emitted as KPI candidates only when they are visible in
the PDF text layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import re
from typing import Iterable

from PIL import Image

from src.preprocessing.models import (
    DoclingParseResult,
    PDFInspection,
    PageInspection,
    RawTextBlock,
    VisualCandidate,
    stable_id,
)
from src.schemas import BoundingBox, ChartBlock, FigureBlock, KPIBlock, Provenance


_CHART_WORDS = {
    "chart",
    "graph",
    "trend",
    "revenue",
    "margin",
    "headcount",
    "attrition",
    "growth",
    "fy",
}
_DIAGRAM_WORDS = {
    "diagram",
    "framework",
    "model",
    "strategy",
    "process",
    "timeline",
    "matrix",
    "architecture",
}
_KPI_WORDS = {
    "kpi",
    "revenue",
    "margin",
    "profit",
    "headcount",
    "employees",
    "attrition",
    "cash flow",
    "earnings",
}
_KPI_PATTERN = re.compile(
    r"(?P<label>[A-Za-z][A-Za-z /&()\-]{2,60}?)\s*[:\-]?\s+"
    r"(?P<value>[₹$€]?\s*\(?[0-9][0-9,.]*\)?\s*(?:%|crore|cr|million|billion|mn|bn)?)"
    r"(?=\s|$)",
    re.IGNORECASE,
)


@dataclass(slots=True)
class VisualExtractionResult:
    charts: list[ChartBlock] = field(default_factory=list)
    figures: list[FigureBlock] = field(default_factory=list)
    kpis: list[KPIBlock] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    asset_paths: list[Path] = field(default_factory=list)


def extract_visual_assets(
    inspection: PDFInspection,
    output_dir: Path,
    docling: DoclingParseResult | None = None,
) -> VisualExtractionResult:
    """Render visual regions and return schema-validated metadata.

    `docling` is accepted only to share warnings/exported metadata in future
    extensions. It is deliberately not converted or reparsed here.
    """

    try:
        import pymupdf as fitz
    except ImportError as exc:  # pragma: no cover - dependency error path
        raise RuntimeError("PyMuPDF is required for visual extraction") from exc

    del docling  # the conversion belongs to DoclingParser, never this processor
    output_dir = Path(output_dir)
    charts_dir = output_dir / "charts"
    figures_dir = output_dir / "figures"
    charts_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    result = VisualExtractionResult()
    page_map = {page.pdf_page: page for page in inspection.pages}
    with fitz.open(inspection.document.path) as pdf:
        for page_number, page_info in page_map.items():
            page = pdf[page_number - 1]
            candidates = _page_candidates(page, page_info)
            if not candidates:
                candidates = _dashboard_candidates(page_info)
            for candidate in _deduplicate_candidates(candidates):
                context_blocks = _context_blocks(page_info, candidate.bbox)
                context = _join_context(context_blocks)
                labels = _visible_labels(context_blocks)
                visual_type = _classify_visual(candidate, context)
                caption = candidate.caption or _caption(context_blocks, visual_type)
                candidate.labels = labels
                candidate.context = context or None
                candidate.candidate_type = visual_type

                target_dir = charts_dir if visual_type == "chart" else figures_dir
                asset_id = stable_id(
                    visual_type,
                    inspection.document.document_id,
                    candidate.pdf_page,
                    candidate.bbox.x0,
                    candidate.bbox.y0,
                    candidate.bbox.x1,
                    candidate.bbox.y1,
                )
                asset_path = target_dir / f"{asset_id}.png"
                try:
                    _render_region(page, candidate.bbox, asset_path)
                except Exception as exc:  # preserve other candidates
                    result.warnings.append(
                        f"page {page_number} visual {asset_id} could not be rendered: {exc}"
                    )
                    continue

                provenance = _provenance(inspection, candidate, asset_id, context)
                checksum = _file_sha256(asset_path)
                if visual_type == "chart":
                    result.charts.append(
                        ChartBlock(
                            chart_id=asset_id,
                            chart_type=None,
                            title=caption,
                            caption=caption,
                            available_labels=labels,
                            legend_labels=[],
                            data_points=[],
                            asset_path=asset_path.as_posix(),
                            asset_sha256=checksum,
                            interpretation_status="unverified",
                            provenance=[provenance],
                            warnings=[
                                "Visual values were not inferred; only visible text labels were preserved."
                            ],
                        )
                    )
                else:
                    result.figures.append(
                        FigureBlock(
                            figure_id=asset_id,
                            figure_type=visual_type,
                            title=caption,
                            caption=caption,
                            associated_text=context or None,
                            available_labels=labels,
                            searchable_description=context or caption,
                            asset_path=asset_path.as_posix(),
                            asset_sha256=checksum,
                            interpretation_status="metadata_only",
                            provenance=[provenance],
                            warnings=["Visual meaning was not inferred from pixels."],
                        )
                    )
                result.asset_paths.append(asset_path)
                result.kpis.extend(
                    _explicit_kpis(
                        inspection.document.document_id,
                        context,
                        provenance,
                        existing_ids={item.kpi_id for item in result.kpis},
                    )
                )
    return result


def _page_candidates(page: object, page_info: PageInspection) -> list[VisualCandidate]:
    """Identify embedded images and a consolidated vector-drawing region."""

    candidates: list[VisualCandidate] = []
    page_area = max(page_info.width * page_info.height, 1.0)
    try:
        for image in page.get_images(full=True):
            xref = image[0]
            for rect in page.get_image_rects(xref):
                bbox = _bbox(rect.x0, rect.y0, rect.x1, rect.y1)
                if _area(bbox) < page_area * 0.02:
                    continue
                candidates.append(
                    VisualCandidate(
                        candidate_id=stable_id("image", page_info.pdf_page, xref, *rect),
                        pdf_page=page_info.pdf_page,
                        bbox=bbox,
                        candidate_type="figure",
                    )
                )
    except Exception:
        pass

    drawing_rects = []
    try:
        for drawing in page.get_drawings():
            rect = drawing.get("rect")
            if rect and rect.width > 2 and rect.height > 2:
                drawing_rects.append(rect)
    except Exception:
        drawing_rects = []
    if len(drawing_rects) >= 2:
        union = drawing_rects[0]
        for rect in drawing_rects[1:]:
            union |= rect
        bbox = _bbox(union.x0, union.y0, union.x1, union.y1)
        if _area(bbox) >= page_area * 0.02:
            candidates.append(
                VisualCandidate(
                    candidate_id=stable_id("drawing", page_info.pdf_page, *union),
                    pdf_page=page_info.pdf_page,
                    bbox=bbox,
                    candidate_type="chart",
                )
            )
    return candidates


def _dashboard_candidates(page: PageInspection) -> list[VisualCandidate]:
    matching = [block for block in page.text_blocks if _has_kpi_text(block.original_text)]
    if len(matching) < 2:
        return []
    boxes = [block.bbox for block in matching if block.bbox]
    if not boxes:
        return []
    bbox = _union_boxes(boxes, page.width, page.height, padding=8)
    return [
        VisualCandidate(
            candidate_id=stable_id("dashboard", page.pdf_page, bbox.x0, bbox.y0, bbox.x1, bbox.y1),
            pdf_page=page.pdf_page,
            bbox=bbox,
            candidate_type="dashboard",
            caption="KPI dashboard",
        )
    ]


def _context_blocks(page: PageInspection, bbox: BoundingBox) -> list[RawTextBlock]:
    nearby: list[RawTextBlock] = []
    margin = max(36.0, (bbox.y1 - bbox.y0) * 0.15)
    expanded = BoundingBox(
        x0=max(0.0, bbox.x0 - margin),
        y0=max(0.0, bbox.y0 - margin),
        x1=min(page.width, bbox.x1 + margin),
        y1=min(page.height, bbox.y1 + margin),
    )
    for block in page.text_blocks:
        if block.bbox and _intersection_area(block.bbox, expanded) > 0:
            nearby.append(block)
    return sorted(nearby, key=lambda block: block.reading_order)


def _join_context(blocks: Iterable[RawTextBlock]) -> str:
    return "\n".join(block.original_text.strip() for block in blocks if block.original_text.strip())


def _visible_labels(blocks: Iterable[RawTextBlock]) -> list[str]:
    labels: list[str] = []
    for block in blocks:
        for line in block.original_text.splitlines():
            label = " ".join(line.split())
            if label and label not in labels:
                labels.append(label)
            if len(labels) >= 40:
                return labels
    return labels


def _caption(blocks: list[RawTextBlock], visual_type: str) -> str | None:
    keywords = _CHART_WORDS if visual_type == "chart" else _DIAGRAM_WORDS
    for block in blocks:
        text = " ".join(block.original_text.split())
        lowered = text.lower()
        if any(word in lowered for word in keywords) and len(text) <= 180:
            return text
    return None


def _classify_visual(candidate: VisualCandidate, context: str) -> str:
    lowered = context.lower()
    diagram_score = sum(word in lowered for word in _DIAGRAM_WORDS)
    chart_score = sum(word in lowered for word in _CHART_WORDS)
    if candidate.candidate_type == "dashboard" or chart_score > diagram_score:
        return "chart"
    if diagram_score:
        return "diagram"
    return "figure"


def _explicit_kpis(
    document_id: str,
    context: str,
    provenance: Provenance,
    existing_ids: set[str],
) -> list[KPIBlock]:
    if not _has_kpi_text(context):
        return []
    results: list[KPIBlock] = []
    for match in _KPI_PATTERN.finditer(" ".join(context.split())):
        label = " ".join(match.group("label").split()).strip(" -:")
        value = " ".join(match.group("value").split())
        if not any(word in label.lower() for word in _KPI_WORDS):
            continue
        kpi_id = stable_id("kpi", document_id, provenance.pdf_page, label, value)
        if kpi_id in existing_ids:
            continue
        existing_ids.add(kpi_id)
        results.append(
            KPIBlock(
                kpi_id=kpi_id,
                original_label=label,
                raw_value=value,
                context=context[:500] or None,
                extraction_method="pymupdf_visible_label",
                verification_status="candidate",
                provenance=[provenance],
                warnings=["Candidate copied from visible text; financial validation is pending."],
            )
        )
    return results


def _has_kpi_text(text: str) -> bool:
    lowered = text.lower()
    return any(word in lowered for word in _KPI_WORDS) and bool(re.search(r"\d", text))


def _render_region(page: object, bbox: BoundingBox, output_path: Path) -> None:
    import pymupdf as fitz

    page_rect = page.rect
    clip = fitz.Rect(bbox.x0, bbox.y0, bbox.x1, bbox.y1) & page_rect
    if clip.is_empty or clip.width < 1 or clip.height < 1:
        raise ValueError("visual bounding box is outside the PDF page")
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=clip, alpha=False)
    pixmap.save(output_path)
    with Image.open(output_path) as image:
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        image.save(output_path, format="PNG", optimize=True)


def _provenance(
    inspection: PDFInspection,
    candidate: VisualCandidate,
    asset_id: str,
    context: str,
) -> Provenance:
    return Provenance(
        document_id=inspection.document.document_id,
        pdf_page=candidate.pdf_page,
        printed_page=inspection.document.printed_page_labels.get(candidate.pdf_page),
        block_id=asset_id,
        bbox=candidate.bbox,
        source_excerpt=context[:500] or None,
    )


def _deduplicate_candidates(candidates: list[VisualCandidate]) -> list[VisualCandidate]:
    kept: list[VisualCandidate] = []
    for candidate in sorted(candidates, key=lambda item: _area(item.bbox), reverse=True):
        if any(_iou(candidate.bbox, existing.bbox) > 0.85 for existing in kept):
            continue
        kept.append(candidate)
    return kept


def _bbox(x0: float, y0: float, x1: float, y1: float) -> BoundingBox:
    return BoundingBox(x0=max(0.0, x0), y0=max(0.0, y0), x1=x1, y1=y1)


def _area(box: BoundingBox) -> float:
    return max(0.0, box.x1 - box.x0) * max(0.0, box.y1 - box.y0)


def _intersection_area(first: BoundingBox, second: BoundingBox) -> float:
    width = max(0.0, min(first.x1, second.x1) - max(first.x0, second.x0))
    height = max(0.0, min(first.y1, second.y1) - max(first.y0, second.y0))
    return width * height


def _iou(first: BoundingBox, second: BoundingBox) -> float:
    intersection = _intersection_area(first, second)
    union = _area(first) + _area(second) - intersection
    return intersection / union if union else 0.0


def _union_boxes(
    boxes: list[BoundingBox], page_width: float, page_height: float, padding: float
) -> BoundingBox:
    return BoundingBox(
        x0=max(0.0, min(box.x0 for box in boxes) - padding),
        y0=max(0.0, min(box.y0 for box in boxes) - padding),
        x1=min(page_width, max(box.x1 for box in boxes) + padding),
        y1=min(page_height, max(box.y1 for box in boxes) + padding),
    )


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
