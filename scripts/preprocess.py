"""CLI entry point for preprocessing one registered annual report."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from src.preprocessing.pipeline import PreprocessingConfig, parse_document
from src.schemas import CompanyId, DocumentRecordInput


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf", type=Path)
    cli.add_argument("--company", required=True, choices=[item.value for item in CompanyId])
    cli.add_argument("--company-name", required=True)
    cli.add_argument("--report-title", required=True)
    cli.add_argument("--report-year", required=True)
    cli.add_argument("--period-start", required=True, type=date.fromisoformat)
    cli.add_argument("--period-end", required=True, type=date.fromisoformat)
    cli.add_argument("--source-url", required=True)
    cli.add_argument("--data-dir", type=Path, default=Path("data"))
    cli.add_argument("--pages", nargs="+", type=int)
    cli.add_argument("--no-docling", action="store_true")
    cli.add_argument("--no-ocr", action="store_true")
    cli.add_argument("--no-visuals", action="store_true")
    cli.add_argument("--no-cache", action="store_true")
    return cli


def main() -> None:
    args = parser().parse_args()
    metadata = DocumentRecordInput(
        company_id=args.company,
        company_name=args.company_name,
        report_title=args.report_title,
        report_year=args.report_year,
        reporting_period_start=args.period_start,
        reporting_period_end=args.period_end,
        original_filename=args.pdf.name,
        source_url=args.source_url,
        local_file_path=args.pdf.as_posix(),
    )
    result = parse_document(
        args.pdf,
        metadata,
        config=PreprocessingConfig(
            data_dir=args.data_dir,
            page_numbers=tuple(args.pages) if args.pages else None,
            enable_docling=not args.no_docling,
            enable_ocr=not args.no_ocr,
            extract_visuals=not args.no_visuals,
            use_cache=not args.no_cache,
        ),
    )
    output = result.manifest.json_path if result.manifest else "cached artifact"
    print(f"document_id={result.document.document.document_id}")
    print(f"output={output}")
    print(f"cache_hit={result.cache_hit}")


if __name__ == "__main__":
    main()
