import atexit

from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from app import config


def _configure(conn):
    register_vector(conn)
    # pgvector returns at most ef_search rows per vector query, so it must cover the search depth
    conn.execute(f"SET hnsw.ef_search = {max(int(config.HNSW_EF_SEARCH), 2 * config.SEARCH_DEPTH)}")
    conn.commit()


pool = ConnectionPool(config.DATABASE_URL, min_size=1, max_size=5, configure=_configure, open=True)
atexit.register(pool.close)
