from datetime import date
from pathlib import Path

import pytest

fitz = pytest.importorskip("fitz")

from src.preprocessing.models import LoadedDocument, PDFInspection, PageInspection, RawTextBlock
from src.preprocessing.visuals import extract_visual_assets
from src.schemas import BoundingBox, CompanyId, DocumentRecordInput


def _metadata(path: Path) -> DocumentRecordInput:
    return DocumentRecordInput(
        company_id=CompanyId.TCS,
        company_name="TCS",
        report_title="Test annual report",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename=path.name,
        source_url="https://example.com/report.pdf",
        local_file_path=path.as_posix(),
    )


def _dashboard_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page(width=400, height=400)
    page.insert_text((45, 60), "Revenue Dashboard", fontsize=16)
    page.insert_text((55, 115), "Revenue INR 100 crore", fontsize=12)
    page.insert_text((55, 145), "Operating margin 20%", fontsize=12)
    page.insert_text((55, 175), "FY2026", fontsize=12)
    page.draw_rect(fitz.Rect(35, 80, 300, 210), color=(0, 0, 0), width=2)
    page.draw_line(fitz.Point(55, 190), fitz.Point(270, 100), color=(0, 0, 1), width=3)
    document.save(path)
    document.close()


def _inspection(path: Path) -> PDFInspection:
    loaded = LoadedDocument(
        path=path,
        metadata=_metadata(path),
        document_id="doc-test",
        file_sha256="a" * 64,
        page_count=1,
        printed_page_labels={1: "1"},
    )
    blocks = [
        RawTextBlock(
            block_id="text-title",
            pdf_page=1,
            reading_order=0,
            original_text="Revenue Dashboard",
            bbox=BoundingBox(x0=40, y0=40, x1=250, y1=70),
        ),
        RawTextBlock(
            block_id="text-kpi-1",
            pdf_page=1,
            reading_order=1,
            original_text="Revenue INR 100 crore",
            bbox=BoundingBox(x0=45, y0=90, x1=250, y1=125),
        ),
        RawTextBlock(
            block_id="text-kpi-2",
            pdf_page=1,
            reading_order=2,
            original_text="Operating margin 20%",
            bbox=BoundingBox(x0=45, y0=125, x1=250, y1=160),
        ),
        RawTextBlock(
            block_id="text-year",
            pdf_page=1,
            reading_order=3,
            original_text="FY2026",
            bbox=BoundingBox(x0=45, y0=160, x1=150, y1=190),
        ),
    ]
    page = PageInspection(
        pdf_page=1,
        printed_page="1",
        width=400,
        height=400,
        text_blocks=blocks,
        drawing_count=2,
    )
    return PDFInspection(document=loaded, pages=[page], text_blocks=blocks)


def test_extract_visual_assets_preserves_labels_without_inventing_values(tmp_path):
    pdf_path = tmp_path / "dashboard.pdf"
    _dashboard_pdf(pdf_path)

    result = extract_visual_assets(_inspection(pdf_path), tmp_path / "assets")

    assert len(result.charts) == 1
    chart = result.charts[0]
    assert chart.interpretation_status == "unverified"
    assert chart.data_points == []
    assert "Revenue Dashboard" in chart.available_labels
    assert chart.provenance[0].pdf_page == 1
    assert chart.provenance[0].printed_page == "1"
    assert Path(chart.asset_path).exists()
    assert len(chart.asset_sha256) == 64
    assert any(kpi.original_label.lower().startswith("revenue") for kpi in result.kpis)
    assert all(kpi.verification_status == "candidate" for kpi in result.kpis)


def test_dashboard_text_creates_rendered_candidate_without_geometry_values(tmp_path):
    pdf_path = tmp_path / "dashboard.pdf"
    _dashboard_pdf(pdf_path)
    inspection = _inspection(pdf_path)
    inspection.pages[0].drawing_count = 0

    result = extract_visual_assets(inspection, tmp_path / "assets")

    assert result.charts
    assert result.charts[0].data_points == []
    assert result.asset_paths[0].suffix == ".png"
