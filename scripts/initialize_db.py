"""Initialize the PostgreSQL foundation schema."""

from src.database import close_pool, initialize_database, open_pool


def main() -> None:
    pool = open_pool(wait=True)
    try:
        initialize_database(pool)
    finally:
        close_pool()


if __name__ == "__main__":
    main()
