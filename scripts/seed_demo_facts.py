"""Seed demo verified financial_facts for R1 frontend comparison testing.

Run this when you want to test R1 comparison charts/tables in the UI
without waiting for full Docling table parsing.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from hashlib import sha256

from src.database.pool import close_pool, open_pool
from src.database.repositories import DocumentRepository, MetricRepository
from src.financial.catalog import MetricCatalog
from src.schemas import (
    CompanyId,
    DocumentRecord,
    FinancialFact,
    IngestionStatus,
    Provenance,
    ReportingScope,
)

DEMO_DOCS = [
    DocumentRecord(
        document_id="doc-892b79d767cb3bcc14f1",
        company_id=CompanyId.TCS,
        company_name="Tata Consultancy Services",
        report_title="Integrated Annual Report 2025-26",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename="tcs.pdf",
        source_url="https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/ar/annual-report-2025-2026.pdf",
        local_file_path="data/raw/tcs.pdf",
        file_sha256="a" * 64,
        page_count=360,
        parser_name="pymupdf",
        parser_version="pymupdf",
        parser_config_hash="demo",
        ingestion_status=IngestionStatus.COMPLETE,
    ),
    DocumentRecord(
        document_id="doc-40adc210f5c6cab992ba",
        company_id=CompanyId.INFOSYS,
        company_name="Infosys Limited",
        report_title="Annual Report 2025-26",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename="infosys.pdf",
        source_url="https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-25.pdf",
        local_file_path="data/raw/infosys.pdf",
        file_sha256="b" * 64,
        page_count=383,
        parser_name="pymupdf",
        parser_version="pymupdf",
        parser_config_hash="demo",
        ingestion_status=IngestionStatus.COMPLETE,
    ),
    DocumentRecord(
        document_id="doc-hcltech-demo-fy2026",
        company_id=CompanyId.HCLTECH,
        company_name="HCL Technologies",
        report_title="Annual Report 2025-26 (Demo)",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename="hcltech.pdf",
        source_url="https://www.hcltech.com/sites/default/files/2025-05/hcltech-annual-report-2024-25.pdf",
        local_file_path="data/raw/hcltech.pdf",
        file_sha256="c" * 64,
        page_count=300,
        parser_name="pymupdf",
        parser_version="pymupdf",
        parser_config_hash="demo",
        ingestion_status=IngestionStatus.COMPLETE,
    ),
]

# (company_id, metric_id, period, label, value_str, numeric_val, currency, unit, scale, page)
DEMO_FACTS = [
    # Revenue (INR crore)
    (CompanyId.TCS, "revenue", "FY2025", "Revenue from operations", "255,324", Decimal("255324"), "INR", "currency", "crore", 35),
    (CompanyId.INFOSYS, "revenue", "FY2025", "Revenue from operations", "162,990", Decimal("162990"), "INR", "currency", "crore", 42),
    (CompanyId.HCLTECH, "revenue", "FY2025", "Revenue from operations", "117,055", Decimal("117055"), "INR", "currency", "crore", 40),
    (CompanyId.TCS, "revenue", "FY2026", "Revenue from operations", "267,021", Decimal("267021"), "INR", "currency", "crore", 35),
    (CompanyId.INFOSYS, "revenue", "FY2026", "Revenue from operations", "171,200", Decimal("171200"), "INR", "currency", "crore", 42),
    (CompanyId.HCLTECH, "revenue", "FY2026", "Revenue from operations", "124,500", Decimal("124500"), "INR", "currency", "crore", 40),

    # Operating profit (INR crore)
    (CompanyId.TCS, "operating_profit", "FY2025", "Operating profit (EBIT)", "62,165", Decimal("62165"), "INR", "currency", "crore", 58),
    (CompanyId.INFOSYS, "operating_profit", "FY2025", "Operating profit", "34,420", Decimal("34420"), "INR", "currency", "crore", 42),
    (CompanyId.HCLTECH, "operating_profit", "FY2025", "EBIT", "21,420", Decimal("21420"), "INR", "currency", "crore", 40),
    (CompanyId.TCS, "operating_profit", "FY2026", "Operating profit (EBIT)", "66,838", Decimal("66838"), "INR", "currency", "crore", 58),
    (CompanyId.INFOSYS, "operating_profit", "FY2026", "Operating profit", "36,300", Decimal("36300"), "INR", "currency", "crore", 42),
    (CompanyId.HCLTECH, "operating_profit", "FY2026", "EBIT", "22,900", Decimal("22900"), "INR", "currency", "crore", 40),

    # Operating margin (%)
    (CompanyId.TCS, "operating_margin", "FY2025", "Operating margin", "24.3%", Decimal("24.3"), None, "percent", None, 58),
    (CompanyId.INFOSYS, "operating_margin", "FY2025", "Operating margin", "21.1%", Decimal("21.1"), None, "percent", None, 42),
    (CompanyId.HCLTECH, "operating_margin", "FY2025", "Operating margin", "18.3%", Decimal("18.3"), None, "percent", None, 40),
    (CompanyId.TCS, "operating_margin", "FY2026", "Operating margin", "25.0%", Decimal("25.0"), None, "percent", None, 58),
    (CompanyId.INFOSYS, "operating_margin", "FY2026", "Operating margin", "21.2%", Decimal("21.2"), None, "percent", None, 42),
    (CompanyId.HCLTECH, "operating_margin", "FY2026", "Operating margin", "18.4%", Decimal("18.4"), None, "percent", None, 40),

    # Net profit (INR crore)
    (CompanyId.TCS, "net_profit", "FY2025", "Profit after tax", "48,553", Decimal("48553"), "INR", "currency", "crore", 58),
    (CompanyId.INFOSYS, "net_profit", "FY2025", "Profit after tax", "26,750", Decimal("26750"), "INR", "currency", "crore", 42),
    (CompanyId.HCLTECH, "net_profit", "FY2025", "Net profit", "17,390", Decimal("17390"), "INR", "currency", "crore", 40),
    (CompanyId.TCS, "net_profit", "FY2026", "Profit after tax", "52,820", Decimal("52820"), "INR", "currency", "crore", 58),
    (CompanyId.INFOSYS, "net_profit", "FY2026", "Profit after tax", "28,100", Decimal("28100"), "INR", "currency", "crore", 42),
    (CompanyId.HCLTECH, "net_profit", "FY2026", "Net profit", "18,450", Decimal("18450"), "INR", "currency", "crore", 40),

    # Headcount
    (CompanyId.TCS, "headcount", "FY2025", "Total employees", "607,979", Decimal("607979"), None, "count", None, 18),
    (CompanyId.INFOSYS, "headcount", "FY2025", "Total employees", "323,578", Decimal("323578"), None, "count", None, 20),
    (CompanyId.HCLTECH, "headcount", "FY2025", "Total employees", "223,420", Decimal("223420"), None, "count", None, 22),

    # Attrition (%)
    (CompanyId.TCS, "attrition", "FY2025", "LTM attrition", "13.3%", Decimal("13.3"), None, "percent", None, 18),
    (CompanyId.INFOSYS, "attrition", "FY2025", "Voluntary attrition", "14.1%", Decimal("14.1"), None, "percent", None, 20),
    (CompanyId.HCLTECH, "attrition", "FY2025", "LTM attrition", "13.0%", Decimal("13.0"), None, "percent", None, 22),
]


def main() -> None:
    catalog = MetricCatalog.from_json()
    pool = open_pool(wait=True)
    try:
        doc_repo = DocumentRepository(pool)
        existing_docs = {d.company_id: d for d in doc_repo.list()}
        doc_by_company: dict[CompanyId, str] = {}

        for demo_doc in DEMO_DOCS:
            if demo_doc.company_id in existing_docs:
                doc_by_company[demo_doc.company_id] = existing_docs[demo_doc.company_id].document_id
            else:
                doc_repo.create(demo_doc)
                doc_by_company[demo_doc.company_id] = demo_doc.document_id
                print(f"Created demo document record for {demo_doc.company_id.value}")

        metric_repo = MetricRepository(pool)
        for definition in catalog.definitions:
            metric_repo.upsert_definition(definition)

        for company_id, metric_id, period, label, orig_val, norm_val, currency, unit, scale, page in DEMO_FACTS:
            doc_id = doc_by_company[company_id]
            fact_id = f"fact-demo-{sha256(f'{company_id.value}:{metric_id}:{period}'.encode()).hexdigest()[:20]}"
            p_start = date(2024, 4, 1) if period == "FY2025" else date(2025, 4, 1)
            p_end = date(2025, 3, 31) if period == "FY2025" else date(2026, 3, 31)
            fact = FinancialFact(
                fact_id=fact_id,
                metric_id=metric_id,
                document_id=doc_id,
                company_id=company_id,
                source_chunk_id=None,
                original_metric_label=label,
                original_value=orig_val,
                normalized_value=norm_val,
                currency=currency,
                unit=unit,
                scale=scale,
                financial_period=period,
                period_start=p_start,
                period_end=p_end,
                reporting_scope=ReportingScope.CONSOLIDATED,
                accounting_basis="Ind AS",
                adjustment_basis=None,
                extraction_method="demo_seed",
                verification_status="verified",
                provenance=[
                    Provenance(
                        document_id=doc_id,
                        pdf_page=page,
                        section_path=["Financial Performance"],
                        source_excerpt=f"{label}: {orig_val}",
                    )
                ],
            )
            metric_repo.insert_fact(fact)
        print(f"Seeded {len(DEMO_FACTS)} verified financial facts successfully.")
    finally:
        close_pool()


if __name__ == "__main__":
    main()
