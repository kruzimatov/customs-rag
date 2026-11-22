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

## Experiments in code (keeps the code from piling up)
- New ideas are built in `eval/` first. They enter `app/` only to run on the real graph, as a switch whose comment names the R-number, the date and the keep rule set before the run.
- Each switch is decided in its own round. Kept: it becomes the default and the switch is deleted. Dropped: its code is deleted the same day and the R-note names the commit it can be recovered from.
- At most 3 open switches in `app/config.py`. A switch adds at most one `if`, in one place.

## Logic
- Only the `after_*` routers in `app/graph.py` choose a status. Nodes return data. Routers make no LLM or DB calls.
- Each pipeline step exists once (e.g. `retrieval.candidates()`). Never copy a chain of calls.
- The model proposes, code decides: every LLM output is parsed into a Pydantic model and checked by code (cited IDs must have been shown).
- One prompt per step, in `app/prompts.py`, no variant dicts. Eval-only prompts in `eval/prompts.py`. A prompt change gets an R-note.

## Schemas and API
- Pydantic for every shape that crosses a boundary: API request and response, LLM output, JSONL rows, answer sentences. Graph state stays a typed TypedDict.
- API contract: status is one of answered, not_found, clarification_needed; every sentence has at least one citation; citations come only from shown пункты. A test guards it.
- `app/config.py` holds only what the running app needs; eval settings in `eval/settings.py`. `app/` never imports from `eval/`.
- Query vectors and the stored column come from the same embedding model; check at startup. Text cut for length is logged, never cut silently.

## Proof and size
- A refactor must pass replay: `python -m eval.replay` reruns a saved run from caches only (invalid API key, cached query vectors) and must give identical rows with 0 new tokens.
- Functions under about 40 lines, files under 300; bigger means split.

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
- Every reported number is measured. Research notes go to `docs/RAG_RESEARCH.md`.

## Working
- Explain what and why before writing code; ask before each new file or function.
- Never kill or restart running servers or jobs.
- Git: commit only when the user says, at most 5 commits a day, no per-step or log commits, no AI attribution lines. Research and fixes go on branch `research-fixes`.
- No em dashes in any text. Talk to the user in English.
