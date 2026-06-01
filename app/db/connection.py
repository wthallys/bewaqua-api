import psycopg2
import psycopg2.extras
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_connection() -> psycopg2.extensions.connection:
    """Open a new database connection."""
    return psycopg2.connect(
        settings.database_url,
        cursor_factory=psycopg2.extras.RealDictCursor,
    )


@contextmanager
def db_cursor() -> Generator[psycopg2.extensions.cursor, None, None]:
    """
    Context manager that yields a cursor and commits on success,
    rolls back on any exception.

    Usage:
        with db_cursor() as cur:
            cur.execute("SELECT 1")
    """
    conn = get_connection()
    try:
        with conn:                  # transaction block — commits or rolls back
            with conn.cursor() as cur:
                yield cur
    finally:
        conn.close()


def initialize_schema() -> None:
    """Create tables and indexes from schema.sql if they don't exist."""
    schema_path = Path(__file__).parent / "schema.sql"
    sql = schema_path.read_text(encoding="utf-8")

    with db_cursor() as cur:
        cur.execute(sql)

    logger.info("Database schema initialized")
