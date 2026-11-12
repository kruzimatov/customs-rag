import atexit

from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from app import config


def _configure(conn):
    register_vector(conn)
    conn.execute(f"SET hnsw.ef_search = {int(config.HNSW_EF_SEARCH)}")  # default 40 caps vector hits below CANDIDATES
    conn.commit()


pool = ConnectionPool(config.DATABASE_URL, min_size=1, max_size=5, configure=_configure, open=True)
atexit.register(pool.close)
