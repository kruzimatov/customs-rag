"""Settings used only by eval tools; the app reads app/config.py."""
import os

from app import config  # noqa: F401  loads .env first

# USD per 1M tokens (input, output) per model, for eval cost reports; models not listed use CHAT_PRICE_*
CHAT_PRICE_INPUT = float(os.environ.get("CHAT_PRICE_INPUT", "0.40"))
CHAT_PRICE_OUTPUT = float(os.environ.get("CHAT_PRICE_OUTPUT", "1.60"))
MODEL_PRICES = {"gpt-4.1-mini": (0.40, 1.60), "gpt-4.1": (2.00, 8.00), "gpt-5-mini": (0.25, 2.00),
                "gemini-3.8-flash": (0.75, 3.75), "gemini-4-carbon": (2.00, 10.00),
                "gemini-embedding-2": (0.15, 0.0)}  # Gemini: Google pricing page 25 Nov; carbon doubles 1 Dec; embedding at the R77 rate
# eval/cite_judge.py: characters of each cited пункт shown to the judge, output tokens per citation for the cost estimate
CITE_JUDGE_CHARS = int(os.environ.get("CITE_JUDGE_CHARS", "3000"))
CITE_JUDGE_OUT_TOKENS = int(os.environ.get("CITE_JUDGE_OUT_TOKENS", "40"))
HYDE_OUT_TOKENS = int(os.environ.get("HYDE_OUT_TOKENS", "200"))  # cap on the made-up пункт the HyDE check writes
DECOMPOSE_MAX = int(os.environ.get("DECOMPOSE_MAX", "3"))  # most sub-questions one question is split into
DECOMPOSE_OUT_TOKENS = int(os.environ.get("DECOMPOSE_OUT_TOKENS", "150"))  # cap on the sub-question list
# eval/ce_data.py: cross-encoder training data (made-up questions on non-golden пункты, negatives from our search)
CE_TRAIN_N = int(os.environ.get("CE_TRAIN_N", "3000"))  # пункты sampled
CE_MIN_CHARS = int(os.environ.get("CE_MIN_CHARS", "120"))  # shorter пункты (headings, stubs) are not asked about
CE_NEGATIVES = int(os.environ.get("CE_NEGATIVES", "7"))  # wrong пункты per question, taken from the search top 30
CE_SEED = int(os.environ.get("CE_SEED", "13"))
CE_BATCH = int(os.environ.get("CE_BATCH", "50"))  # пункты per chat batch and per saved chunk of the output
CE_QUESTION_OUT_TOKENS = int(os.environ.get("CE_QUESTION_OUT_TOKENS", "80"))
CE_NEIGHBOUR_SPAN = int(os.environ.get("CE_NEIGHBOUR_SPAN", "2"))  # пункты this close to the positive are not used as negatives
CONTEXT_PREV_CHARS = int(os.environ.get("CONTEXT_PREV_CHARS", "500"))  # eval/context_embed.py: end of the previous пункт embedded with each пункт
GAP_CONTROL = int(os.environ.get("GAP_CONTROL", "30"))  # eval/gap_search.py: single-act questions sampled as a control
