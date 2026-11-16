import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "text-embedding-3-small")
EMBED_DIMENSIONS = int(os.environ.get("EMBED_DIMENSIONS", "1536"))
EMBED_COLUMN = os.environ.get("EMBED_COLUMN", "embedding")  # chunks column holding EMBED_MODEL vectors
# "openai" (paid API) or "local" (sentence-transformers on this machine, e.g. BAAI/bge-m3 into embedding_bge)
EMBED_PROVIDER = os.environ.get("EMBED_PROVIDER", "openai")
EMBED_MAX_TOKENS = int(os.environ.get("EMBED_MAX_TOKENS", "1024"))  # local model: longer text is cut
EMBED_BATCH = int(os.environ.get("EMBED_BATCH", "16"))  # local model: texts per forward pass
CHAT_MODEL = os.environ.get("CHAT_MODEL", "gpt-4.1-mini")
HNSW_EF_SEARCH = int(os.environ.get("HNSW_EF_SEARCH", "100"))
# USD per 1M tokens for CHAT_MODEL; used to report the cost of eval runs
CHAT_PRICE_INPUT = float(os.environ.get("CHAT_PRICE_INPUT", "0.40"))
CHAT_PRICE_OUTPUT = float(os.environ.get("CHAT_PRICE_OUTPUT", "1.60"))

# Staged search (measured on dev, RAG_RESEARCH.md rounds 18 and 19)
KEYWORD_WEIGHT = float(os.environ.get("KEYWORD_WEIGHT", "1"))  # RRF weight of the full-text list
VECTOR_WEIGHT = float(os.environ.get("VECTOR_WEIGHT", "3"))  # RRF weight of the vector list
RRF_K = int(os.environ.get("RRF_K", "60"))
SEARCH_DEPTH = int(os.environ.get("SEARCH_DEPTH", "200"))  # chunk rows fetched per side
WIDE_POOL = int(os.environ.get("WIDE_POOL", "150"))  # пункты kept from the hybrid list for the local reranker
INSIDE_ACTS = int(os.environ.get("INSIDE_ACTS", "3"))  # best acts that get a second, act-only vector search
INSIDE_ACT_LIMIT = int(os.environ.get("INSIDE_ACT_LIMIT", "20"))  # rows taken from each of those acts
RERANK_POOL = int(os.environ.get("RERANK_POOL", "30"))  # пункты the LLM reranker chooses from
TOP_K = int(os.environ.get("TOP_K", "12"))  # пункты the answer step sees
RERANK_CHARS = int(os.environ.get("RERANK_CHARS", "500"))  # text per candidate shown to the LLM reranker
PATH_TAIL = int(os.environ.get("PATH_TAIL", "150"))  # end of the heading path shown to the LLM reranker
MIN_SIMILARITY = float(os.environ.get("MIN_SIMILARITY", "0.45"))  # evidence gate; off-topic question 0.31, real ones 0.61-0.66
MAX_ATTEMPTS = int(os.environ.get("MAX_ATTEMPTS", "2"))  # first answer + one retry
HISTORY = int(os.environ.get("HISTORY", "3"))  # messages the rewrite step sees: last exchange + the new message
# Local cross-encoder that sorts the wide pool; empty switches it off (search order is kept)
LOCAL_RERANK_MODEL = os.environ.get("LOCAL_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
LOCAL_RERANK_MAX_LENGTH = int(os.environ.get("LOCAL_RERANK_MAX_LENGTH", "512"))  # tokens per question + пункт pair
LOCAL_RERANK_BATCH = int(os.environ.get("LOCAL_RERANK_BATCH", "16"))
RERANK_WINDOW_CHARS = int(os.environ.get("RERANK_WINDOW_CHARS", "1500"))  # long пункты scored in overlapping slices of this size, best slice wins; 0 = off
RERANK_BACKEND = os.environ.get("RERANK_BACKEND", "local")  # local: this machine; modal: modal_reranker.py on a Modal GPU
MODAL_RERANK_APP = os.environ.get("MODAL_RERANK_APP", "customs-rag-reranker")
