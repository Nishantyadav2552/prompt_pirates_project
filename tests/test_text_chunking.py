from datetime import date

from src.chunking.config import ChunkingConfig
from src.chunking.text import chunk_text_document, estimate_tokens, group_text_by_section
from src.schemas import (
    DocumentRecord,
    ExtractionSummary,
    ParsedDocument,
    Provenance,
    Section,
    TextBlock,
)


def _parsed_document(paragraph_count: int = 48) -> ParsedDocument:
    document_id = "doc-tcs-fy26"
    sections = [
        Section(
            section_id="sec-financial",
            title="Financial review",
            level=1,
            reading_order=0,
            provenance=[Provenance(document_id=document_id, pdf_page=10)],
        ),
        Section(
            section_id="sec-revenue",
            parent_section_id="sec-financial",
            title="Revenue",
            level=2,
            reading_order=1,
            provenance=[Provenance(document_id=document_id, pdf_page=11)],
        ),
    ]
    blocks = [
        TextBlock(
            block_id="heading-revenue",
            block_type="heading",
            section_id="sec-revenue",
            reading_order=0,
            original_text="Revenue",
            cleaned_text="Revenue",
            extraction_method="pymupdf",
            provenance=[
                Provenance(
                    document_id=document_id,
                    pdf_page=11,
                    printed_page="9",
                    section_path=["Financial review", "Revenue"],
                    block_id="heading-revenue",
                )
            ],
        )
    ]
    for index in range(paragraph_count):
        text = (
            f"Sentence{index} reports a carefully preserved annual report statement "
            "with enough contextual words for deterministic boundary testing. "
            f"Detail{index} remains grounded in the same cited source and reporting period "
            "without adding external interpretation or invented financial values."
        )
        blocks.append(
            TextBlock(
                block_id=f"paragraph-{index}",
                block_type="paragraph",
                section_id="sec-revenue",
                reading_order=index + 1,
                original_text=text,
                cleaned_text=text,
                extraction_method="pymupdf",
                provenance=[
                    Provenance(
                        document_id=document_id,
                        pdf_page=11 + index // 6,
                        printed_page=str(9 + index // 6),
                        section_path=["Financial review", "Revenue"],
                        block_id=f"paragraph-{index}",
                        source_excerpt=text[:80],
                    )
                ],
            )
        )
    return ParsedDocument(
        document=DocumentRecord(
            document_id=document_id,
            company_id="tcs",
            company_name="Tata Consultancy Services",
            report_title="Integrated Annual Report 2025-26",
            report_year="FY2026",
            reporting_period_start=date(2025, 4, 1),
            reporting_period_end=date(2026, 3, 31),
            original_filename="tcs.pdf",
            source_url="https://example.com/tcs.pdf",
            local_file_path="data/raw/tcs.pdf",
            file_sha256="a" * 64,
            page_count=24,
            parser_name="combined",
            parser_version="test",
            parser_config_hash="test-config",
        ),
        sections=sections,
        text_blocks=blocks,
        extraction_summary=ExtractionSummary(status="complete", page_count=24),
    )


def test_section_grouping_preserves_hierarchy_and_reading_order():
    groups = group_text_by_section(_parsed_document(2))

    assert len(groups) == 1
    assert groups[0].section_path == ("Financial review", "Revenue")
    assert [block.block_id for block in groups[0].blocks] == [
        "heading-revenue",
        "paragraph-0",
        "paragraph-1",
    ]


def test_parent_child_chunks_preserve_links_metadata_and_size_targets():
    config = ChunkingConfig(parent_tokens=800, child_tokens=250, child_overlap_tokens=30)
    parents, children = chunk_text_document(_parsed_document(), config)

    assert len(parents) >= 2
    assert children
    parent_ids = {parent.parent_id for parent in parents}
    assert all(child.parent_id in parent_ids for child in children)
    assert all(parent.parent_type == "text" for parent in parents)
    assert all(estimate_tokens(parent.content or "") <= 1200 for parent in parents)
    assert all(estimate_tokens(child.content) <= 350 for child in children)

    first = children[0]
    assert first.company_id == "tcs"
    assert first.report_year == "FY2026"
    assert first.section == "Revenue"
    assert first.metadata["section_path"] == "Financial review > Revenue"
    assert first.page_start >= 11
    assert first.page_end >= first.page_start
    assert first.provenance
    assert "Section: Financial review > Revenue" in first.embedding_text


def test_child_overlap_and_ids_are_deterministic():
    parsed = _parsed_document()
    config = ChunkingConfig(parent_tokens=800, child_tokens=250, child_overlap_tokens=40)
    first_parents, first_children = chunk_text_document(parsed, config)
    second_parents, second_children = chunk_text_document(parsed, config)

    assert [item.parent_id for item in first_parents] == [item.parent_id for item in second_parents]
    assert [item.chunk_id for item in first_children] == [item.chunk_id for item in second_children]

    siblings = [item for item in first_children if item.parent_id == first_children[0].parent_id]
    assert len(siblings) >= 2
    first_source_ids = set(str(siblings[0].metadata["source_block_ids"]).split(","))
    second_source_ids = set(str(siblings[1].metadata["source_block_ids"]).split(","))
    assert first_source_ids & second_source_ids
