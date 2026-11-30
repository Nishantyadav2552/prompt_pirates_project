from datetime import date
from pathlib import Path

import pymupdf as fitz

from src.preprocessing.pipeline import (
    PreprocessingConfig,
    parse_document,
    preprocessing_fingerprint,
)
from src.schemas import DocumentRecordInput


def _pdf(path: Path) -> Path:
    document = fitz.open()
    first = document.new_page()
    first.insert_text((72, 72), "FINANCIAL HIGHLIGHTS", fontsize=16)
    first.insert_text((72, 110), "Revenue from operations INR crore 267021", fontsize=10)
    second = document.new_page()
    second.insert_text((72, 72), "Business strategy", fontsize=14)
    second.insert_text((72, 110), "The company continued investing in AI capabilities.")
    document.save(path)
    document.close()
    return path


def _metadata(path: Path) -> DocumentRecordInput:
    return DocumentRecordInput(
        company_id="tcs",
        company_name="Tata Consultancy Services",
        report_title="Integrated Annual Report 2025-26",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename=path.name,
        source_url="https://example.com/tcs-report.pdf",
        local_file_path=path.as_posix(),
    )


def test_pipeline_exports_valid_json_and_reuses_final_cache(tmp_path):
    pdf = _pdf(tmp_path / "report.pdf")
    config = PreprocessingConfig(
        data_dir=tmp_path / "data",
        enable_docling=False,
        enable_ocr=False,
        extract_visuals=False,
        use_cache=True,
    )

    first = parse_document(pdf, _metadata(pdf), config=config)
    second = parse_document(pdf, _metadata(pdf), config=config)

    assert first.cache_hit is False
    assert first.manifest is not None and first.manifest.json_path.is_file()
    assert first.document.document.page_count == 2
    assert first.document.text_blocks
    assert all(source.pdf_page >= 1 for block in first.document.text_blocks for source in block.provenance)
    assert second.cache_hit is True
    assert second.document == first.document


def test_pipeline_page_subset_preserves_physical_page_numbers(tmp_path):
    pdf = _pdf(tmp_path / "report.pdf")
    result = parse_document(
        pdf,
        _metadata(pdf),
        config=PreprocessingConfig(
            data_dir=tmp_path / "data",
            page_numbers=(2,),
            enable_docling=False,
            enable_ocr=False,
            extract_visuals=False,
            use_cache=False,
        ),
    )

    pages = {source.pdf_page for block in result.document.text_blocks for source in block.provenance}
    assert pages == {2}
    assert result.document.document.page_count == 2


def test_final_cache_is_invalidated_when_parser_configuration_changes(tmp_path):
    pdf = _pdf(tmp_path / "report.pdf")
    base = dict(
        data_dir=tmp_path / "data",
        enable_docling=False,
        enable_ocr=False,
        extract_visuals=False,
        use_cache=True,
    )

    first = parse_document(
        pdf,
        _metadata(pdf),
        config=PreprocessingConfig(**base, docling_config={"profile": "one"}),
    )
    changed = parse_document(
        pdf,
        _metadata(pdf),
        config=PreprocessingConfig(**base, docling_config={"profile": "two"}),
    )

    assert first.cache_hit is False
    assert changed.cache_hit is False
    assert (
        first.document.document.parser_config_hash
        != changed.document.document.parser_config_hash
    )


def test_final_cache_is_invalidated_when_extraction_options_change(tmp_path):
    pdf = _pdf(tmp_path / "report.pdf")
    base = dict(
        data_dir=tmp_path / "data",
        enable_docling=False,
        enable_ocr=False,
        use_cache=True,
    )

    first = parse_document(
        pdf,
        _metadata(pdf),
        config=PreprocessingConfig(**base, extract_visuals=False),
    )
    changed = parse_document(
        pdf,
        _metadata(pdf),
        config=PreprocessingConfig(**base, extract_visuals=True),
    )

    assert first.cache_hit is False
    assert changed.cache_hit is False
    assert (
        first.document.document.parser_config_hash
        != changed.document.document.parser_config_hash
    )


def test_preprocessing_fingerprint_includes_parser_package_version():
    class Parser:
        config_hash = "same-config"

        def __init__(self, version):
            self.version = version

        def parser_version(self):
            return self.version

    config = PreprocessingConfig(
        enable_docling=False,
        enable_ocr=False,
        extract_visuals=False,
    )

    assert preprocessing_fingerprint(config, Parser("1.0")) != preprocessing_fingerprint(
        config, Parser("2.0")
    )
