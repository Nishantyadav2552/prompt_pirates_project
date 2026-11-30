from datetime import date
from pathlib import Path

import pytest

fitz = pytest.importorskip("fitz")

from src.preprocessing.loader import PDFLoadError, inspect_with_pymupdf, load_document
from src.preprocessing.text import clean_text, process_text
from src.schemas import CompanyId, DocumentRecordInput


def metadata(path: Path) -> DocumentRecordInput:
    return DocumentRecordInput(
        company_id=CompanyId.INFOSYS,
        company_name="Infosys",
        report_title="Integrated Annual Report",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename=path.name,
        source_url="https://example.com/report.pdf",
        local_file_path=str(path),
    )


def make_pdf(path: Path) -> None:
    pdf = fitz.open()
    first = pdf.new_page()
    first.insert_text((72, 80), "FINANCIAL PERFORMANCE", fontsize=18)
    first.insert_text((72, 125), "Revenue from operations: INR 1,78,650 crore (FY 2026).", fontsize=10)
    first.insert_text((72, 160), "Operating mar-\ngin remained 21.0%.", fontsize=10)
    pdf.new_page()  # deliberately empty to exercise non-fatal fallback
    pdf.save(path)
    pdf.close()


def test_load_inspect_and_process_text(tmp_path):
    path = tmp_path / "report.pdf"
    make_pdf(path)

    loaded = load_document(path, metadata(path))
    inspection = inspect_with_pymupdf(loaded, enable_ocr=False)
    sections, blocks, fallbacks, warnings = process_text(inspection)

    assert loaded.page_count == 2
    assert len(loaded.file_sha256) == 64
    assert inspection.pages[0].pdf_page == 1
    assert inspection.pages[0].text_blocks[0].bbox is not None
    assert sections[0].title == "FINANCIAL PERFORMANCE"
    assert any("1,78,650" in block.original_text for block in blocks)
    assert all(block.provenance[0].pdf_page >= 1 for block in blocks)
    assert fallbacks[0].provenance[0].pdf_page == 2
    assert warnings


def test_clean_text_preserves_financial_symbols_and_repairs_line_wrap():
    result = clean_text("Revenue ₹ (1,200.50)\nOperating mar-\ngin 21.0%")

    assert "₹" in result
    assert "(1,200.50)" in result
    assert "margin 21.0%" in result


def test_page_selection_is_one_based(tmp_path):
    path = tmp_path / "report.pdf"
    make_pdf(path)
    loaded = load_document(path, metadata(path))

    inspection = inspect_with_pymupdf(loaded, page_numbers=[2], enable_ocr=False)

    assert [page.pdf_page for page in inspection.pages] == [2]
    with pytest.raises(ValueError, match="one-based"):
        inspect_with_pymupdf(loaded, page_numbers=[0])


def test_loader_rejects_non_pdf(tmp_path):
    path = tmp_path / "report.txt"
    path.write_text("not a PDF", encoding="utf-8")

    with pytest.raises(PDFLoadError):
        load_document(path, metadata(path))
