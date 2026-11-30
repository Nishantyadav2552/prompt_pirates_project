"""Lazy PostgreSQL connection-pool lifecycle."""

from contextlib import contextmanager
from threading import Lock
from typing import Iterator

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.settings import Settings, get_settings


_pool: ConnectionPool | None = None
_pool_lock = Lock()


def create_pool(settings: Settings | None = None) -> ConnectionPool:
    """Create a closed pool without connecting to PostgreSQL."""

    config = settings or get_settings()
    return ConnectionPool(
        conninfo=str(config.database_url),
        min_size=config.db_pool_min_size,
        max_size=config.db_pool_max_size,
        timeout=config.db_pool_timeout_seconds,
        kwargs={"row_factory": dict_row},
        reconnect_timeout=30,
        reconnect_failed=None,
        open=False,
    )


def get_pool(settings: Settings | None = None) -> ConnectionPool:
    """Return the process pool, creating it lazily without opening it."""

    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = create_pool(settings)
    return _pool


def open_pool(settings: Settings | None = None, *, wait: bool = True) -> ConnectionPool:
    """Open the process pool explicitly."""

    pool = get_pool(settings)
    pool.open(wait=wait)
    return pool


def close_pool() -> None:
    """Close and discard the process pool if one exists."""

    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


@contextmanager
def connection(pool: ConnectionPool | None = None) -> Iterator[Connection]:
    """Yield a pooled connection; callers control transaction scope via context use."""

    active_pool = pool or get_pool()
    with active_pool.connection() as conn:
        yield conn
