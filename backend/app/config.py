import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "text-embedding-3-large")
EMBED_DIMENSIONS = int(os.environ.get("EMBED_DIMENSIONS", "1536"))
EMBED_COLUMN = os.environ.get("EMBED_COLUMN", "embedding_large_v2")  # chunks column holding EMBED_MODEL vectors
# "openai" (paid API) or "local" (sentence-transformers on this machine, e.g. BAAI/bge-m3 into embedding_bge)
EMBED_PROVIDER = os.environ.get("EMBED_PROVIDER", "openai")
EMBED_MAX_TOKENS = int(os.environ.get("EMBED_MAX_TOKENS", "1024"))  # local model: longer text is cut
EMBED_BATCH = int(os.environ.get("EMBED_BATCH", "16"))  # local model: texts per forward pass
EMBED_BACKEND = os.environ.get("EMBED_BACKEND", "modal")  # local model runs on: modal (modal_embedder.py) or machine (this computer)
MODAL_EMBED_APP = os.environ.get("MODAL_EMBED_APP", "customs-rag-embedder")
CHAT_MODEL = os.environ.get("CHAT_MODEL", "gpt-4.1-mini")  # rewrite and LLM reranker
ANSWER_MODEL = os.environ.get("ANSWER_MODEL", "gpt-4.1")  # answer step: decides found or not, writes and cites
HNSW_EF_SEARCH = int(os.environ.get("HNSW_EF_SEARCH", "100"))
# USD per 1M tokens for CHAT_MODEL; used to report the cost of eval runs
CHAT_PRICE_INPUT = float(os.environ.get("CHAT_PRICE_INPUT", "0.40"))
CHAT_PRICE_OUTPUT = float(os.environ.get("CHAT_PRICE_OUTPUT", "1.60"))
# USD per 1M tokens (input, output) per model, for eval cost reports; models not listed use CHAT_PRICE_*
MODEL_PRICES = {"gpt-4.1-mini": (0.40, 1.60), "gpt-4.1": (2.00, 8.00), "gpt-5-mini": (0.25, 2.00)}
CHAT_TIMEOUT = float(os.environ.get("CHAT_TIMEOUT", "60"))  # seconds per chat call (app and eval tools)
EMBED_TIMEOUT = float(os.environ.get("EMBED_TIMEOUT", "30"))  # seconds per OpenAI embedding call
# eval/cite_judge.py: characters of each cited пункт shown to the judge, output tokens per citation for the cost estimate
CITE_JUDGE_CHARS = int(os.environ.get("CITE_JUDGE_CHARS", "3000"))
CITE_JUDGE_OUT_TOKENS = int(os.environ.get("CITE_JUDGE_OUT_TOKENS", "40"))
HYDE_OUT_TOKENS = int(os.environ.get("HYDE_OUT_TOKENS", "200"))  # cap on the made-up пункт the HyDE check writes
SPLIT_SEARCH = os.environ.get("SPLIT_SEARCH", "0") == "1"  # rewrite also returns sub-questions; each is searched, pools shared round-robin, set-mode rerank
DECOMPOSE_MAX = int(os.environ.get("DECOMPOSE_MAX", "3"))  # most sub-questions one question is split into
DECOMPOSE_OUT_TOKENS = int(os.environ.get("DECOMPOSE_OUT_TOKENS", "150"))  # cap on the sub-question list
# eval/ce_data.py: cross-encoder training data (made-up questions on non-golden пункты, negatives from our search)
CE_TRAIN_N = int(os.environ.get("CE_TRAIN_N", "3000"))  # пункты sampled
CE_MIN_CHARS = int(os.environ.get("CE_MIN_CHARS", "120"))  # shorter пункты (headings, stubs) are not asked about
CE_NEGATIVES = int(os.environ.get("CE_NEGATIVES", "7"))  # wrong пункты per question, taken from the search top 30
CE_SEED = int(os.environ.get("CE_SEED", "13"))
CE_BATCH = int(os.environ.get("CE_BATCH", "50"))  # пункты per chat batch and per saved chunk of the output
CE_QUESTION_OUT_TOKENS = int(os.environ.get("CE_QUESTION_OUT_TOKENS", "80"))
CONTEXT_PREV_CHARS = int(os.environ.get("CONTEXT_PREV_CHARS", "500"))  # eval/context_embed.py: end of the previous пункт embedded with each пункт

# Staged search (measured on dev, RAG_RESEARCH.md rounds 18 and 19)
KEYWORD_WEIGHT = float(os.environ.get("KEYWORD_WEIGHT", "1"))  # RRF weight of the full-text list
VECTOR_WEIGHT = float(os.environ.get("VECTOR_WEIGHT", "3"))  # RRF weight of the vector list
RRF_K = int(os.environ.get("RRF_K", "60"))
SEARCH_USER_WORDS = os.environ.get("SEARCH_USER_WORDS", "0") == "1"  # also search the user's own words, fused with the rewrite (one more embedding per question)
SEARCH_DEPTH = int(os.environ.get("SEARCH_DEPTH", "200"))  # chunk rows fetched per side
WIDE_POOL = int(os.environ.get("WIDE_POOL", "250"))  # пункты kept from the hybrid list for the local reranker
INSIDE_ACTS = int(os.environ.get("INSIDE_ACTS", "5"))  # best acts that get a second, act-only vector search
INSIDE_ACT_LIMIT = int(os.environ.get("INSIDE_ACT_LIMIT", "50"))  # rows taken from each of those acts
RERANK_POOL = int(os.environ.get("RERANK_POOL", "30"))  # пункты the LLM reranker chooses from
TOP_K = int(os.environ.get("TOP_K", "12"))  # пункты the answer step sees
# Prompt strategies, each off until a paid run has scored it
RERANK_MODE = os.environ.get("RERANK_MODE", "rank")  # rank: best-first list; set: list what the question needs, then pick a covering set
CITE_RULE = os.environ.get("CITE_RULE", "minimal")  # minimal: today's rule; strict: cite only the пункт a fact is taken from; focused: one пункт per fact, drop repeats
ANSWER_NEIGHBOURS = int(os.environ.get("ANSWER_NEIGHBOURS", "0"))  # пункты on each side of an LLM-picked пункт added to the answer context
NEIGHBOURS_CITABLE = os.environ.get("NEIGHBOURS_CITABLE", "0") == "1"  # 0: neighbours are shown as context only, never cited
CITE_QUOTES = os.environ.get("CITE_QUOTES", "0") == "1"  # every citation carries words copied from its пункт; verify checks them
ANSWER_CHECK = os.environ.get("ANSWER_CHECK", "0") == "1"  # answer step first decides: sufficient, ask back, or not in context
CHECK_RULE = os.environ.get("CHECK_RULE", "check")  # with ANSWER_CHECK: check: first wording; decide: is the fact stated at all, then does it depend on the case; decide2: decide, but use a case the question already gives
CONTEXT_BY_ACT = os.environ.get("CONTEXT_BY_ACT", "0") == "1"  # answer context grouped under act titles, best-ranked act first
QUOTE_MATCH = float(os.environ.get("QUOTE_MATCH", "0.8"))  # share of a quote's words that must be in its пункт when not word for word
RERANK_CHARS = int(os.environ.get("RERANK_CHARS", "1500"))  # text per candidate shown to the LLM reranker: its best window
PATH_TAIL = int(os.environ.get("PATH_TAIL", "150"))  # end of the heading path shown to the LLM reranker
DECIDE = os.environ.get("DECIDE", "1") == "1"  # decide step after search: verdict and the пункты per asked item; generate cites only those
DECIDE_RULE = os.environ.get("DECIDE_RULE", "strict")  # strict: today's prompt; cover: every пункт the answer needs, other acts included; quote: each пункт with copied words, checked by code
DECIDE_NEIGHBOURS = int(os.environ.get("DECIDE_NEIGHBOURS", "0"))  # shown пункты within this many numbers of a Decide pick also go to generate
GAP_SEARCH = os.environ.get("GAP_SEARCH", "0") == "1"  # a judge names what the shown пункты miss; each gap is searched and its best new пункты are added
GAP_QUERIES = int(os.environ.get("GAP_QUERIES", "3"))  # most gap queries per question
GAP_PER_QUERY = int(os.environ.get("GAP_PER_QUERY", "2"))  # new пункты kept per gap query
GAP_LOOK = int(os.environ.get("GAP_LOOK", "5"))  # new пункты per gap query considered; unseen acts among them go first
GAP_MAX_ADD = int(os.environ.get("GAP_MAX_ADD", "4"))  # most пункты added to the shown ones
GAP_OUT_TOKENS = int(os.environ.get("GAP_OUT_TOKENS", "150"))  # cap on the judge's answer
GAP_CONTROL = int(os.environ.get("GAP_CONTROL", "30"))  # eval/gap_search.py: single-act questions sampled as a control
MIN_SIMILARITY = float(os.environ.get("MIN_SIMILARITY", "0.45"))  # evidence gate; off-topic question 0.31, real ones 0.61-0.66
MAX_ATTEMPTS = int(os.environ.get("MAX_ATTEMPTS", "2"))  # first answer + one retry
HISTORY = int(os.environ.get("HISTORY", "3"))  # messages the rewrite step sees: last exchange + the new message
# Local cross-encoder that sorts the wide pool; empty switches it off (search order is kept)
LOCAL_RERANK_MODEL = os.environ.get("LOCAL_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
LOCAL_RERANK_MAX_LENGTH = int(os.environ.get("LOCAL_RERANK_MAX_LENGTH", "512"))  # tokens per question + пункт pair
LOCAL_RERANK_BATCH = int(os.environ.get("LOCAL_RERANK_BATCH", "16"))
RERANK_WINDOW_CHARS = int(os.environ.get("RERANK_WINDOW_CHARS", "1500"))  # long пункты scored in overlapping slices of this size, best slice wins; 0 = off
RERANK_SEARCH_WEIGHT = float(os.environ.get("RERANK_SEARCH_WEIGHT", "0.3"))  # weight of the search rank next to the cross-encoder rank; 0 = cross-encoder only
RERANK_NEIGHBOUR_WEIGHT = float(os.environ.get("RERANK_NEIGHBOUR_WEIGHT", "0"))  # bonus from the best-scored neighbouring пункт; 0 = off
RERANK_NEIGHBOUR_SPAN = int(os.environ.get("RERANK_NEIGHBOUR_SPAN", "2"))  # how many пункт numbers away counts as a neighbour
RERANK_BACKEND = os.environ.get("RERANK_BACKEND", "modal")  # modal: modal_reranker.py on a Modal GPU; local: this machine
MODAL_RERANK_APP = os.environ.get("MODAL_RERANK_APP", "customs-rag-reranker")
