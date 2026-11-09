import atexit

from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from app import config

pool = ConnectionPool(config.DATABASE_URL, min_size=1, max_size=5, configure=register_vector, open=True)
atexit.register(pool.close)
