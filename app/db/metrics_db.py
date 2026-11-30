from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "metrics.db"

CATEGORY_FILTER_MAP: Dict[str, str] = {
    "common": "Common (3/3)",
    "partial": "Partial (2/3)",
    "unique": "Unique (1/3)",
}

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS company_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_key TEXT NOT NULL,
    metric_display_name TEXT NOT NULL,
    category TEXT NOT NULL,
    company TEXT NOT NULL,
    value REAL,
    unit TEXT,
    page_number INTEGER,
    source_file TEXT,
    exact_quote TEXT,
    status TEXT NOT NULL,
    variant_tag TEXT NOT NULL,
    is_primary INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    UNIQUE(canonical_key, company, variant_tag)
);
"""

CREATE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_company_metrics_key_primary
ON company_metrics (canonical_key, is_primary);
"""


def _get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Initialize the SQLite database and ensure the company_metrics table exists."""
    conn = _get_connection(db_path)
    try:
        conn.execute(CREATE_TABLE_SQL)
        conn.execute(CREATE_INDEX_SQL)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def upsert_metrics(
    records: List[Dict[str, Any]],
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Persist normalized metric records idempotently using INSERT OR REPLACE.

    Runs inside a single transaction and rolls back on any database error.
    """
    init_db(db_path)
    if not records:
        return 0

    now_iso = datetime.now(timezone.utc).isoformat()
    insert_sql = """
    INSERT OR REPLACE INTO company_metrics (
        canonical_key,
        metric_display_name,
        category,
        company,
        value,
        unit,
        page_number,
        source_file,
        exact_quote,
        status,
        variant_tag,
        is_primary,
        updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """

    conn = _get_connection(db_path)
    try:
        rows_to_insert = [
            (
                rec["canonical_key"],
                rec["metric_display_name"],
                rec["category"],
                rec["company"],
                rec.get("value"),
                rec.get("unit"),
                rec.get("page_number"),
                rec.get("source_file"),
                rec.get("exact_quote"),
                rec["status"],
                rec.get("variant_tag", "primary"),
                1 if rec.get("is_primary", True) else 0,
                now_iso,
            )
            for rec in records
        ]
        conn.executemany(insert_sql, rows_to_insert)
        conn.commit()
        return len(rows_to_insert)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_primary_metrics(
    category: Optional[str] = None,
    canonical_key: Optional[str] = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """Fetch primary company_metrics rows, optionally filtered by category or canonical_key."""
    init_db(db_path)
    query = """
    SELECT
        canonical_key,
        metric_display_name,
        category,
        company,
        value,
        unit,
        page_number,
        source_file,
        exact_quote,
        status,
        variant_tag,
        is_primary,
        updated_at
    FROM company_metrics
    WHERE is_primary = 1
    """
    params: List[Any] = []

    if category:
        normalized_cat = CATEGORY_FILTER_MAP.get(category.lower().strip(), category)
        query += " AND category = ?"
        params.append(normalized_cat)

    if canonical_key:
        query += " AND canonical_key = ?"
        params.append(canonical_key)

    query += " ORDER BY canonical_key ASC, company ASC;"

    conn = _get_connection(db_path)
    try:
        cursor = conn.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()
