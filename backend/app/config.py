import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "gemini-embedding-2")
EMBED_DIMENSIONS = int(os.environ.get("EMBED_DIMENSIONS", "1536"))
EMBED_COLUMN = os.environ.get("EMBED_COLUMN", "embedding_gemini2")  # chunks column holding EMBED_MODEL vectors
# "gemini" (default), "openai" (only for the old embedding_large columns), or "local" (sentence-transformers)
EMBED_PROVIDER = os.environ.get("EMBED_PROVIDER", "gemini")
GEMINI_API_KEY_ENV = os.environ.get("GEMINI_API_KEY_ENV", "GEMINI_API_KEY")
GEMINI_EMBED_BATCH = int(os.environ.get("GEMINI_EMBED_BATCH", "100"))
GEMINI_EMBED_PIECE_CHARS = int(os.environ.get("GEMINI_EMBED_PIECE_CHARS", "13000"))
GEMINI_EMBED_RETRIES = int(os.environ.get("GEMINI_EMBED_RETRIES", "6"))
GEMINI_EMBED_ROUTE = os.environ.get("GEMINI_EMBED_ROUTE", "openrouter")  # openrouter (one key for everything) or google (GEMINI_API_KEY); same vectors
OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_API_KEY_ENV = os.environ.get("OPENROUTER_API_KEY_ENV", "OPENROUTER_API_KEY")
EMBED_MAX_TOKENS = int(os.environ.get("EMBED_MAX_TOKENS", "1024"))  # local model: longer text is cut
EMBED_BATCH = int(os.environ.get("EMBED_BATCH", "16"))  # local model: texts per forward pass
# local model: put before questions only (Qwen3-Embedding wants "Instruct: <task>\nQuery: "); documents get none
EMBED_QUERY_PREFIX = os.environ.get("EMBED_QUERY_PREFIX", "").replace("\\n", "\n")
EMBED_BACKEND = os.environ.get("EMBED_BACKEND", "modal")  # local model runs on: modal (gpu/embedder.py) or machine (this computer)
MODAL_EMBED_APP = os.environ.get("MODAL_EMBED_APP", "customs-rag-embedder")
# All chat models go through one OpenAI-compatible endpoint, OpenRouter by default (R150, 30 Nov)
CHAT_MODEL = os.environ.get("CHAT_MODEL", "openai/gpt-4.1-mini")  # rewrite, LLM reranker, gap judge
ANSWER_MODEL = os.environ.get("ANSWER_MODEL", "google/gemini-3.8-flash")  # decide and answer steps
CHAT_BASE_URL = os.environ.get("CHAT_BASE_URL", OPENROUTER_BASE_URL)
CHAT_API_KEY_ENV = os.environ.get("CHAT_API_KEY_ENV", OPENROUTER_API_KEY_ENV)
ANSWER_BASE_URL = os.environ.get("ANSWER_BASE_URL", OPENROUTER_BASE_URL)
ANSWER_API_KEY_ENV = os.environ.get("ANSWER_API_KEY_ENV", OPENROUTER_API_KEY_ENV)
HNSW_EF_SEARCH = int(os.environ.get("HNSW_EF_SEARCH", "100"))
CHAT_TIMEOUT = float(os.environ.get("CHAT_TIMEOUT", "60"))  # seconds per chat call (app and eval tools)
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "8000"))  # cap per chat call; Gemini counts its thinking in it, so keep it high
# Thinking of the decide/answer model. "minimal": same quality within noise on dev, 3.6x faster, about 10x cheaper
# (Gemini 3.8 flash via OpenRouter, 30 Nov). Empty sends no setting (the provider default thinks a lot).
ANSWER_REASONING_EFFORT = os.environ.get("ANSWER_REASONING_EFFORT", "minimal") or None
EMBED_TIMEOUT = float(os.environ.get("EMBED_TIMEOUT", "60"))  # seconds per embedding call
LEX_TIMEOUT = float(os.environ.get("LEX_TIMEOUT", "30"))  # seconds per lex.uz page fetch (admin: add an act by link)

# Staged search (measured on dev, docs/RAG_RESEARCH.md rounds 18 and 19)
KEYWORD_WEIGHT = float(os.environ.get("KEYWORD_WEIGHT", "1"))  # RRF weight of the full-text list
VECTOR_WEIGHT = float(os.environ.get("VECTOR_WEIGHT", "3"))  # RRF weight of the vector list
RRF_K = int(os.environ.get("RRF_K", "60"))
SEARCH_DEPTH = int(os.environ.get("SEARCH_DEPTH", "200"))  # chunk rows fetched per side
WIDE_POOL = int(os.environ.get("WIDE_POOL", "250"))  # пункты kept from the hybrid list for the local reranker
INSIDE_ACTS = int(os.environ.get("INSIDE_ACTS", "5"))  # best acts that get a second, act-only vector search
INSIDE_ACT_LIMIT = int(os.environ.get("INSIDE_ACT_LIMIT", "50"))  # rows taken from each of those acts
RERANK_POOL = int(os.environ.get("RERANK_POOL", "30"))  # пункты the LLM reranker chooses from
TOP_K = int(os.environ.get("TOP_K", "12"))  # пункты shown to the decide step
RERANK_CHARS = int(os.environ.get("RERANK_CHARS", "1500"))  # text per candidate shown to the LLM reranker: its best window
PATH_TAIL = int(os.environ.get("PATH_TAIL", "150"))  # end of the heading path shown to the LLM reranker
# R122, 27 Nov: current-law retrieval excludes only acts verified as repealed. Keep unless the
# dev/val current-law review finds a required current answer in a repealed act. Set to 1 only for
# an explicitly historical-law query or evaluation.
RETRIEVE_REPEALED = os.environ.get("RETRIEVE_REPEALED", "0") == "1"

# Small measured gains, off until a stacked run confirms them (docs/RAG_RESEARCH.md R54, R57, R64)
DECIDE_NEIGHBOURS = int(os.environ.get("DECIDE_NEIGHBOURS", "0"))  # shown пункты within this many numbers of a Decide pick also go to generate
GAP_SEARCH = os.environ.get("GAP_SEARCH", "0") == "1"  # a judge names what the shown пункты miss; each gap is searched and its best new пункты are added
GAP_QUERIES = int(os.environ.get("GAP_QUERIES", "3"))  # most gap queries per question
GAP_PER_QUERY = int(os.environ.get("GAP_PER_QUERY", "2"))  # new пункты kept per gap query
GAP_LOOK = int(os.environ.get("GAP_LOOK", "5"))  # new пункты per gap query considered; unseen acts among them go first
GAP_MAX_ADD = int(os.environ.get("GAP_MAX_ADD", "4"))  # most пункты added to the shown ones
GAP_OUT_TOKENS = int(os.environ.get("GAP_OUT_TOKENS", "150"))  # cap on the judge's answer
# R151, 1 Dec: a reader adds the matching lines of a long пункт's other pieces to the shown piece (app/rag/table_lines.py).
# Full runs: dev F1 +0.013 (CI -0.014 to +0.040), val -0.014 (CI -0.041 to +0.013): failed the keep rule, so off.
TABLE_LINES = os.environ.get("TABLE_LINES", "0") == "1"
TABLE_LINES_MODEL = os.environ.get("TABLE_LINES_MODEL", "google/gemini-2.5-flash-lite")  # on ANSWER_BASE_URL
TABLE_LINES_CHARS = int(os.environ.get("TABLE_LINES_CHARS", "8000"))  # most characters of header plus added lines per пункт
TABLE_LINES_BLOCK = int(os.environ.get("TABLE_LINES_BLOCK", "20000"))  # characters per read when the named lines are narrowed again
# share of a piece's lines above which the reader's pick is noise: over 241 val pieces it named 1-20% (specific rows)
# or 75-100% (whole piece); none fell between 0.60 and 0.75 (label-free, 1 Dec)
TABLE_LINES_MAX_SHARE = float(os.environ.get("TABLE_LINES_MAX_SHARE", "0.7"))
TABLE_LINES_WORKERS = int(os.environ.get("TABLE_LINES_WORKERS", "8"))  # pieces read at the same time
TABLE_LINES_OUT_TOKENS = int(os.environ.get("TABLE_LINES_OUT_TOKENS", "400"))  # cap on the reader's answer (a list of line numbers)

MIN_SIMILARITY = float(os.environ.get("MIN_SIMILARITY", "0.45"))  # evidence gate; off-topic question 0.31, real ones 0.61-0.66
MAX_ATTEMPTS = int(os.environ.get("MAX_ATTEMPTS", "2"))  # first answer + one retry
HISTORY = int(os.environ.get("HISTORY", "3"))  # messages the rewrite step sees: last exchange + the new message
# Cross-encoder that sorts the wide pool; empty (default) keeps search order. With gemini-embedding-2 it added only
# +0.012 gold@30 (R154). To turn it on: BAAI/bge-reranker-v2-m3 plus RERANK_BACKEND below.
LOCAL_RERANK_MODEL = os.environ.get("LOCAL_RERANK_MODEL", "")
LOCAL_RERANK_MAX_LENGTH = int(os.environ.get("LOCAL_RERANK_MAX_LENGTH", "512"))  # tokens per question + пункт pair
LOCAL_RERANK_BATCH = int(os.environ.get("LOCAL_RERANK_BATCH", "16"))
RERANK_WINDOW_CHARS = int(os.environ.get("RERANK_WINDOW_CHARS", "1500"))  # long пункты scored in overlapping slices of this size, best slice wins; 0 = off
RERANK_SEARCH_WEIGHT = float(os.environ.get("RERANK_SEARCH_WEIGHT", "0.3"))  # weight of the search rank next to the cross-encoder rank; 0 = cross-encoder only
RERANK_BACKEND = os.environ.get("RERANK_BACKEND", "modal")  # modal: gpu/reranker.py on a Modal GPU; local: this machine
MODAL_RERANK_APP = os.environ.get("MODAL_RERANK_APP", "customs-rag-reranker")
