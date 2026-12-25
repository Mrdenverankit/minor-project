from contextlib import contextmanager

import mysql.connector
from mysql.connector import pooling

from config import Config

_pool = None


def _get_pool():
    """Create the connection pool once, on first use."""
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="hms_pool",
            pool_size=Config.DB_POOL_SIZE,
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            charset="utf8mb4",
            autocommit=False,
        )
    return _pool


def get_connection():
    return _get_pool().get_connection()


@contextmanager
def transaction():
    """Yield a cursor inside a transaction. Commits on success, rolls back on error."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def query_all(sql, params=None):
    """Run a parameterized SELECT and return a list of dict rows."""
    with transaction() as cur:
        cur.execute(sql, params or ())
        return cur.fetchall()


def query_one(sql, params=None):
    """Run a parameterized SELECT and return one dict row or None."""
    with transaction() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone()


def execute(sql, params=None):
    """Run a parameterized INSERT/UPDATE/DELETE. Returns lastrowid."""
    with transaction() as cur:
        cur.execute(sql, params or ())
        return cur.lastrowid


def check_connection():
    """Return True if MySQL answers a trivial query."""
    try:
        row = query_one("SELECT 1 AS ok")
        return bool(row and row["ok"] == 1)
    except mysql.connector.Error:
        return False
