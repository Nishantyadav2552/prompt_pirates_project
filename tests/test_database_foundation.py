from pathlib import Path

from src.database.pool import create_pool
from src.settings import Settings


def test_create_pool_is_lazy_and_closed():
    pool = create_pool(
        Settings(
            _env_file=None,
            database_url="postgresql://postgres:postgres@localhost:5432/test_db",
        )
    )
    try:
        assert pool.closed
    finally:
        pool.close()


def test_sql_schema_contains_required_tables_and_indexes():
    sql = (Path(__file__).parents[1] / "sql" / "001_initial.sql").read_text(
        encoding="utf-8"
    )

    for table in (
        "documents",
        "parent_chunks",
        "child_chunks",
        "report_tables",
        "visual_assets",
        "metric_definitions",
        "financial_facts",
    ):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in sql
    assert "CREATE INDEX IF NOT EXISTS" in sql
    assert "company_id IN ('tcs', 'infosys', 'hcltech')" in sql
