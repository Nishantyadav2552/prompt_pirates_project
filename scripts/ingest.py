"""Ingest parsed PDF documents into PostgreSQL and Chroma.

Usage:
    python scripts/ingest.py                     # ingest all parsed docs
    python scripts/ingest.py --doc-id doc-abc123  # ingest one specific doc

Runs after preprocess.py. Loads each parsed_document.v1.json from data/parsed/,
builds chunk bundles, persists parents/children to PostgreSQL, embeds with BGE,
and stores vectors in Chroma.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Pipeline imports
# ---------------------------------------------------------------------------
from src.chunking.pipeline import build_chunk_bundle
from src.database.pool import close_pool, open_pool
from src.database.repositories import ChunkRepository, DocumentRepository, MetricRepository
from src.financial.catalog import MetricCatalog
from src.financial.pipeline import extract_financial_facts, persist_extraction
from src.indexing.chroma_store import ChromaChunkIndex
from src.indexing.embedder import BGEEmbedder
from src.indexing.pipeline import index_chunk_bundle
from src.indexing.persistence import PostgresChunkPersistence
from src.schemas import ParsedDocument
from src.settings import get_settings


def find_parsed_jsons(data_dir: Path) -> list[Path]:
    return sorted((data_dir / "parsed").glob("*/parsed_document.v1.json"))


def load_parsed_document(json_path: Path) -> ParsedDocument:
    return ParsedDocument.model_validate_json(json_path.read_text(encoding="utf-8"))


def ingest_one(
    doc_path: Path,
    *,
    settings,
    pool,
    catalog: MetricCatalog,
    no_embed: bool = False,
    facts_only: bool = False,
) -> None:
    print(f"\n{'='*60}")
    print(f"Loading: {doc_path}")
    parsed = load_parsed_document(doc_path)
    doc = parsed.document
    print(f"  Company : {doc.company_name}  ({doc.company_id})")
    print(f"  Year    : {doc.report_year}")
    print(f"  Pages   : {doc.page_count}")

    # 1 — persist document record
    doc_repo = DocumentRepository(pool)
    existing = doc_repo.get(doc.document_id)
    if existing is None:
        try:
            doc_repo.create(doc)
            print(f"  Document record created: {doc.document_id}")
        except Exception as e:
            if "duplicate key" in str(e) or "UniqueViolation" in type(e).__name__:
                print(f"  WARNING: Duplicate file SHA256 — this PDF matches an already-ingested document.")
                print(f"  Skipping {doc.company_name} ({doc.document_id}) — replace with the real PDF.")
                return
            raise
    else:
        print(f"  Document record already exists: {doc.document_id}")

    if not facts_only:
        # 2 — build chunks
        print("  Building chunks...")
        bundle = build_chunk_bundle(parsed)
        print(f"  Parents: {len(bundle.parents)}  Children: {len(bundle.children)}")

        if not bundle.children:
            print("  WARNING: no child chunks produced — skipping embedding/indexing")
        else:
            # 3 — persist to PostgreSQL; optionally embed + store in Chroma
            chunk_repo = ChunkRepository(pool)
            persistence = PostgresChunkPersistence(chunk_repo)

            if no_embed:
                persistence.persist(bundle)
                print(f"  Persisted  — parents: {len(bundle.parents)}, children: {len(bundle.children)}")
                print("  Embedding SKIPPED (--no-embed). BM25 sparse retrieval will be used.")
            else:
                embedder = BGEEmbedder()
                vector_index = ChromaChunkIndex(
                    persist_directory=settings.data_dir / "indexes" / "chroma",
                    collection_name=settings.chroma_collection_name,
                )
                print("  Embedding and indexing...")
                result = index_chunk_bundle(
                    bundle,
                    persistence=persistence,
                    embedder=embedder,
                    vector_index=vector_index,
                )
                print(f"  Persisted  — parents: {result.parent_count}, children: {result.child_count}")
                print(f"  Embedded   — {result.embedded_count} vectors")
                print(f"  Upserted   — {result.upserted_count} into Chroma '{result.collection_name}'")

    # 4 — extract and persist structured financial facts (for R1 & R2)
    print("  Extracting financial facts...")
    extraction = extract_financial_facts(parsed, catalog)
    metric_repo = MetricRepository(pool)
    def_count, fact_count, cand_count = persist_extraction(extraction, catalog, metric_repo)
    print(f"  Facts      — definitions: {def_count}, facts: {fact_count}, candidates: {cand_count}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--doc-id",
        help="Ingest only the document with this ID (e.g. doc-892b79d767cb3bcc14f1)",
    )
    parser.add_argument(
        "--no-embed",
        action="store_true",
        help="Skip BGE embedding and Chroma indexing. Only persists chunks to PostgreSQL.",
    )
    parser.add_argument(
        "--facts-only",
        action="store_true",
        help="Only extract and persist financial facts (skip chunking and embedding).",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Root data directory (default: data/)",
    )
    args = parser.parse_args()

    settings = get_settings()
    data_dir = args.data_dir
    catalog = MetricCatalog.from_json()

    all_jsons = find_parsed_jsons(data_dir)
    if not all_jsons:
        print(f"No parsed documents found in {data_dir / 'parsed'}. Run preprocess.py first.")
        sys.exit(1)

    if args.doc_id:
        all_jsons = [p for p in all_jsons if args.doc_id in str(p)]
        if not all_jsons:
            print(f"No parsed document found with ID matching '{args.doc_id}'")
            sys.exit(1)

    print(f"Found {len(all_jsons)} parsed document(s) to ingest.")

    pool = open_pool(wait=True)
    try:
        for json_path in all_jsons:
            ingest_one(
                json_path,
                settings=settings,
                pool=pool,
                catalog=catalog,
                no_embed=args.no_embed,
                facts_only=args.facts_only,
            )
    finally:
        close_pool()

    print(f"\n{'='*60}")
    print("Ingestion complete. The API and UI should now return real data.")


if __name__ == "__main__":
    main()
