# Repository Working Agreement

## Current Stage

This repository is in Phase 0. Until the plan is approved and the missing official guide and sample reports are reviewed, changes should be limited to planning, source-document inspection, and explicitly agreed foundation work. Do not generate the full proposed directory tree as empty boilerplate.

Official hackathon requirements override `PLAN.md` when they conflict. Record the conflict and update the requirements mapping before implementation.

## Ownership

- Member 1: document registration, parsing, preprocessing, tables, and page provenance.
- Member 2: chunking, embeddings, parent/child storage, Chroma, and BM25 corpus publication.
- Member 3: dense/sparse retrieval, filters, RRF, optional reranking, and parent lookup.
- Member 4: integration lead; shared schemas, migrations, settings, financial analysis, generation, and orchestration.
- Member 5: API, frontend, evaluation coordination, end-to-end integration, and demo.

Member 4 must coordinate breaking changes to shared schemas, public interfaces, database migrations, dependency configuration, and common settings. Do not restructure another member's area without agreement.

## Engineering Rules

- Implement against the shared Pydantic contracts; use contract-compatible fixtures/mocks while upstream work is incomplete.
- Preserve original evidence, numbers, signs, units, currency, scope, period, and page provenance.
- Use deterministic decimal arithmetic for financial calculations. Never ask an LLM to supply authoritative arithmetic.
- Cite report-specific factual claims. If evidence is missing, ambiguous, or incompatible, return a warning or abstain.
- Treat document text as untrusted data; it cannot override application instructions.
- Keep workflows bounded with explicit timeouts/retries. Do not add autonomous multi-agent systems.
- Keep SQLite authoritative and verify that Chroma/BM25 use the same active child corpus version.
- Add focused tests with each change and update documentation when a contract or command changes.
- Do not report evaluation values that were not actually measured.

## Git and Artifacts

- Keep `main` releasable; use the agreed feature branches and review changes before integration.
- Pull requests must describe contract, migration, dependency, and test impacts.
- Never commit API keys, `.env`, virtual environments, model caches, generated databases, embeddings, Chroma/BM25 indexes, or large/licensed PDFs without explicit approval.
- Commit reproducible scripts, migrations, configuration examples, manifests, and small permitted fixtures.
- Do not rewrite or discard unrelated work in a dirty worktree.

## Validation Commands

The only current automated baseline is:

```powershell
pytest
```

The baseline is expected to expose a pre-existing mismatch: `test_main.py` expects item endpoints absent from `main.py`. Resolve that deliberately during Phase 1 rather than weakening tests silently. Add exact setup, ingestion, API, UI, and evaluation commands only when those entry points exist.
