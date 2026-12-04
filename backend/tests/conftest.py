"""Offline test setup: unit tests make no network call and no database query.

app modules read the environment and create the connection pool at import time, so both are replaced first.
"""
import os

import psycopg_pool

os.environ.setdefault("OPENAI_API_KEY", "not-used-in-tests")
os.environ.setdefault("APP_SECRET", "test-secret")
os.environ.setdefault("APP_ENV", "dev")
os.environ.setdefault("KEY_ENCRYPTION_KEY", "dGVzdC1rZXktdGVzdC1rZXktdGVzdC1rZXktdGVzdDE=")
os.environ.setdefault("DATABASE_URL", "postgresql://localhost/not-used-in-tests")


class _NoDatabase:
    def __class_getitem__(cls, item):  # libraries write ConnectionPool[...] in type hints
        return cls

    def __init__(self, *args, **kwargs):
        pass

    def connection(self):
        raise AssertionError("unit tests must not query the database")

    def close(self):
        pass


psycopg_pool.ConnectionPool = _NoDatabase
