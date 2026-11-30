"""Idempotent database-schema initialization."""

from pathlib import Path

from psycopg_pool import ConnectionPool

from .pool import get_pool


DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "sql" / "001_initial.sql"


def initialize_database(
    pool: ConnectionPool | None = None,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> None:
    """Execute the foundation DDL in one transaction."""

    sql = schema_path.read_text(encoding="utf-8")
    active_pool = pool or get_pool()
    with active_pool.connection() as conn:
        with conn.transaction():
            conn.execute(sql)
