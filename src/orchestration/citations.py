"""Resolve retrieval citations from trusted document and chunk metadata."""

from typing import Protocol

from src.schemas import Citation, DocumentRecord, RetrievedEvidence


class DocumentReader(Protocol):
    def get(self, document_id: str) -> DocumentRecord | None: ...


class CitationResolver:
    def __init__(self, documents: DocumentReader) -> None:
        self.documents = documents

    def resolve(self, evidence: RetrievedEvidence) -> Citation:
        chunk = evidence.chunk
        document = self.documents.get(chunk.document_id)
        if document is None:
            raise LookupError(f"document metadata missing for {chunk.document_id}")
        pages = list(dict.fromkeys(item.pdf_page for item in chunk.provenance))
        printed = list(dict.fromkeys(item.printed_page for item in chunk.provenance if item.printed_page))
        path = next((item.section_path for item in chunk.provenance if item.section_path), [])
        excerpt = next((item.source_excerpt for item in chunk.provenance if item.source_excerpt), None) or chunk.content[:500]
        return Citation(
            citation_id=f"citation-{evidence.evidence_id}",
            evidence_id=evidence.evidence_id,
            company_id=chunk.company_id,
            company_name=document.company_name,
            document_id=chunk.document_id,
            report_name=document.report_title,
            pdf_pages=pages,
            printed_pages=printed,
            section_path=path,
            source_excerpt=excerpt,
            source_url=str(document.source_url),
        )
