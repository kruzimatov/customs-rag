import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "text-embedding-3-small")
EMBED_DIMENSIONS = int(os.environ.get("EMBED_DIMENSIONS", "1536"))
EMBED_COLUMN = os.environ.get("EMBED_COLUMN", "embedding")  # chunks column holding EMBED_MODEL vectors
CHAT_MODEL = os.environ.get("CHAT_MODEL", "gpt-4.1-mini")
HNSW_EF_SEARCH = int(os.environ.get("HNSW_EF_SEARCH", "100"))
# USD per 1M tokens for CHAT_MODEL; used to report the cost of eval runs
CHAT_PRICE_INPUT = float(os.environ.get("CHAT_PRICE_INPUT", "0.40"))
CHAT_PRICE_OUTPUT = float(os.environ.get("CHAT_PRICE_OUTPUT", "1.60"))
