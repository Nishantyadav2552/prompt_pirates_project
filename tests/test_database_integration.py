import os

import pytest
from psycopg_pool import ConnectionPool

from src.database.initialize import initialize_database


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")


@pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not configured")
def test_schema_initialization_is_idempotent():
    pool = ConnectionPool(conninfo=TEST_DATABASE_URL, min_size=1, max_size=2)
    try:
        initialize_database(pool)
        initialize_database(pool)
        with pool.connection() as conn:
            existing = conn.execute(
                """SELECT tablename FROM pg_tables
                WHERE schemaname = 'public' AND tablename = 'financial_facts'"""
            ).fetchone()
        assert existing is not None
    finally:
        pool.close()
