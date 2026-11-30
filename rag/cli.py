"""CLI for indexing, querying, and evaluating the RAG subsystem."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from rag.config import RAGSettings
from rag.evaluation import evaluate_answer_citations, evaluate_answers, evaluate_retrieval
from rag.indexing import index_directory, read_manifest
from rag.retrieval import HybridRetriever
from rag.service import QueryRequest, RAGService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="annual-report-rag")
    commands = parser.add_subparsers(dest="command", required=True)

    index_parser = commands.add_parser("index", help="validate, chunk, and index reports")
    index_parser.add_argument("--reports", type=Path, required=True)
    index_parser.add_argument("--recursive", action="store_true")

    query_parser = commands.add_parser("query", help="ask a report-grounded question")
    query_parser.add_argument("--question", required=True)
    query_parser.add_argument("--company", action="append", default=[])
    query_parser.add_argument("--fiscal-year")
    query_parser.add_argument("--report-id")
    query_parser.add_argument("--top-k", type=int)

    eval_parser = commands.add_parser("evaluate", help="evaluate retrieval or answer citations")
    eval_parser.add_argument("--cases", type=Path, required=True)
    eval_parser.add_argument("--top-k", type=int, default=5)
    eval_parser.add_argument(
        "--metric",
        choices=("retrieval", "citations", "answers"),
        default="retrieval",
    )

    args = parser.parse_args(argv)
    settings = RAGSettings()
    try:
        if args.command == "index":
            result = index_directory(args.reports, settings, recursive=args.recursive)
        elif args.command == "query":
            service = RAGService.from_settings(settings)
            response = service.query(
                QueryRequest(
                    question=args.question,
                    companies=args.company,
                    fiscal_year=args.fiscal_year,
                    report_id=args.report_id,
                    top_k=args.top_k,
                )
            )
            result = response.model_dump(mode="json")
        else:
            result = _evaluate(args.cases, settings, args.top_k, args.metric)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _evaluate(
    path: Path,
    settings: RAGSettings,
    top_k: int,
    metric: str,
) -> dict[str, Any]:
    try:
        cases = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid evaluation JSON at {path}") from exc
    if not isinstance(cases, list):
        raise ValueError("evaluation file must contain a JSON array")
    if metric == "citations":
        return evaluate_answer_citations(cases)
    if metric == "answers":
        return evaluate_answers(cases)
    manifest = read_manifest(settings.index_dir)
    retriever = HybridRetriever(settings, manifest["chunks"])
    return evaluate_retrieval(retriever, cases, k=top_k)


if __name__ == "__main__":
    raise SystemExit(main())
