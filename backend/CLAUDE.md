# customs-rag: project rules

RAG over Uzbekistan customs law (Russian text). Stack: FastAPI, LangGraph, LangChain OpenAI, Postgres + pgvector, hybrid search (Postgres full-text + vectors, RRF).

## Code
- Pydantic v2 for every data shape: API payloads, graph state, JSONL rows, LLM structured output. Load and save through models, never raw dicts.
- No hardcoding. Model names, prices, thresholds, top_k, paths come from config (target: pydantic-settings `BaseSettings` in `app/core/config.py`; today `app/config.py`).
- Full type hints, Python 3.12 syntax (`list[str]`, `str | None`, `Annotated`).
- Small files (200-400 lines, 800 max), one job each. General mechanisms, no special cases for single items.
- Routers stay thin; logic lives in services and `rag/` modules. Clients (DB, LLM) come in through `Depends`, not created inside handlers.
- Every external call (OpenAI, DB) has a timeout. Errors are logged, never swallowed: a silent fallback must be counted and visible.
- `app/` logs with `logging`, no `print`. `eval/` command-line reports may print.
- Non-trivial logic leaves one runnable offline check (unit test in `tests/` or `selftest()`), no API calls in tests.

## Layout (target; move files there only as their own change)
```
app/core/      config, logging, exceptions
app/api/       thin routes, dependencies
app/schemas/   request/response and graph state models
app/rag/       retrieval, rerank, generate, prompts, graph
app/db.py
ingest/        chunker, load
eval/          models, stats (paired clustered SE), stage checks, score, tune_retrieval
tests/         offline unit tests
```

## Retrieval
- Hybrid search is the target. Keyword and vector sides are each measured alone only to diagnose; fixes aim to make the keyword side earn its weight (BM25-style scoring, Russian act title and annex name in searchable text), not to drop it.

## Evaluation
- Final score: citation F1 against gold, deterministic. No LLM-as-judge for scoring.
- Order for every change: free offline check first (gold recall per stage on dev, cached query vectors, local SQL), with paired standard errors clustered by golden `group`. Only a change that beats noise goes to a paid end-to-end run.
- Paid API calls (OpenAI chat or embeddings) only after announcing a cost estimate and getting approval.
- Dev split for experiments. Val for confirmation. Test split is frozen: never read, tune on, or run without explicit approval.
- Every reported number is measured. Research notes go to `RAG_RESEARCH.md`.

## Working
- Explain what and why before writing code; ask before each new file or function.
- Never kill or restart running servers or jobs.
- Git: commit only when the user says, at most 5 commits a day, no per-step or log commits, no AI attribution lines. Research and fixes go on branch `research-fixes`.
- No em dashes in any text. Talk to the user in English.
