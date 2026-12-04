# customs-rag-chatbot

Question answering over 301 Uzbek regulations from lex.uz (Russian text).
Answers only from the documents, cites the exact статья / пункт, says when the answer is not in the documents,
asks a short question when the request is unclear, and supports follow-up questions.

Demo version. Research log: `docs/RAG_RESEARCH.md`. Early design and plan (historical): `docs/SYSTEM_DESIGN.md`, `docs/PLAN.md`.

## Results

Current setup (gemini-embedding-2 search, gpt-4.1-mini rewrite and reranker, gemini-3.8-flash decide and answer,
all through one OpenRouter key), measured 30 Nov (R150, R146):

| Metric | val (69) | dev (100) |
|---|---|---|
| Citation F1 (cited пункты vs. the correct ones) | 0.64 | 0.67 |
| Status accuracy (answer, not found, or ask back) | 0.80 | 0.79 |

About 7 seconds and $0.008 per question. The current setup has not been run on the frozen test split.

Earlier setup (OpenAI embeddings and gpt-4.1, gap search on), held-out test set, 114 questions:
citation F1 0.64 (95% CI 0.57 to 0.70), status accuracy 0.87, about $0.031 per question.

Diagnostic ceiling (R158): when the model is given only the correct пункты instead of searching, F1 is 0.82
on 82 answerable dev questions (0.63 with real search). Most of the remaining loss is in finding the right пункты.

Known limitation: when an answer needs a second пункт (a condition, an exception, or another act),
the bot often misses it, because that пункт is worded differently from the question.

Development is paused. Experiment history: `docs/RAG_RESEARCH.md`.

## Requirements

- Python 3.13 and [uv](https://docs.astral.sh/uv/) (or pip)
- Docker (for Postgres + pgvector)
- An [OpenRouter](https://openrouter.ai) API key

## Run the demo

```bash
# 1. Python environment
uv venv -p 3.13 && uv pip install -r requirements.txt
#    Only to run the reranker or embedder on this machine (RERANK_BACKEND=local, EMBED_BACKEND=machine):
#    uv pip install -r requirements-local.txt

# 2. Settings: copy, then put your OpenRouter key into .env
cp .env.example .env

# 3. Database (Postgres 17 + pgvector on localhost:5433; tables are created automatically)
docker compose up -d

# 4. Load the corpus: chunk 301 files and embed them (one time)
.venv/bin/python -m ingest.load md_files
#    It prints the token count (~8.8M tokens) and asks before paying.

# 5. Chat
.venv/bin/streamlit run ui/streamlit_app.py
```

Open http://localhost:8501. Each question costs about $0.008 (measured on dev, R146).

The cross-encoder is off (`LOCAL_RERANK_MODEL=` empty): with gemini-embedding-2 it added only +0.012 gold@30 (R154).
To turn it on, set `LOCAL_RERANK_MODEL=BAAI/bge-reranker-v2-m3` and `RERANK_BACKEND=local` (GPU machine) or
`RERANK_BACKEND=modal` after a one-time `modal setup` and `modal deploy gpu/reranker.py`.

## Docker (API and database)

```bash
sh sql/dump_corpus.sh                    # once, from a machine with the loaded corpus: writes dump/*.csv.gz
docker compose --profile api up -d --build
```

On an empty volume Postgres loads `dump/` once (`sql/restore_corpus.sh`), then the API starts on 127.0.0.1:8000 with
`.env` (APP_SECRET, KEY_ENCRYPTION_KEY, APP_URL). `/health` checks the database. Plain `docker compose up -d` starts
only the database, as before.

## REST API

```bash
.venv/bin/uvicorn app.main:app
```

Interactive docs: http://localhost:8000/docs. The web app uses `/api/v1` (each user's own OpenRouter key). `POST /ask` below runs on the server's key and exists only with `APP_ENV=dev`.

```bash
curl -X POST http://localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "Какие виды таможенных пошлин существуют?"}'
```

Request: `question`, optional `conversation_id` (send it back for a follow-up), optional `as_of_date` (accepted, not applied yet).

Response:

```json
{
  "conversation_id": "…",
  "status": "answered | not_found | clarification_needed",
  "answer": "text with citation IDs",
  "sentences": [{"text": "…", "citation_ids": ["lex-2876352/main/st-290"]}],
  "citations": [{"id": "lex-2876352/main/st-290", "path": "Таможенный кодекс > … > Статья 290 …", "source_url": "https://lex.uz/docs/2876352"}],
  "notes": []
}
```

`GET /health` checks the database connection.

## How it works

```
md_files/*.md -> ingest/chunker.py   one chunk per пункт, citation ID like lex-2876352/main/st-18/p-1
              -> ingest/load.py      gemini-embedding-2 vectors -> Postgres (pgvector + Russian full-text)

question -> app/graph.py (LangGraph)
            rewrite (typos, abbreviations, follow-ups; asks back on one-word messages)
            -> app/retrieval.py: keyword + vector search merged with RRF (250 пункты),
               plus a vector search inside the 5 best acts
            -> optional cross-encoder (app/rag/rerank.py, off by default) scores each пункт
               by its best 1,500-char window, blended with the search rank
            -> LLM reranker picks the 12 пункты the answer sees, from the top 30
            -> not found for off-topic questions (best similarity under 0.45)
            -> decide (ANSWER_MODEL): verdict and the пункты that state each asked item;
               code routes ambiguous -> ask back, not in context -> not found, sufficient -> answer
            -> answer in Russian from the selected пункты only, each sentence cites пункт IDs
            -> verify IDs, retry once
         -> ui/streamlit_app.py
```

## Re-index after adding or changing documents

Put the `.md` files into `md_files/` and run step 4 again.
Only new or changed chunks are embedded; chunks removed from a file are deleted.

## Checks

```bash
.venv/bin/python -m pytest -q                  # free: offline unit tests, no API or database calls
.venv/bin/python -m ingest.chunker md_files    # free: chunk stats + self-check
.venv/bin/python -m app.retrieval "вопрос"     # one embedding call: top search results
```

## Evaluation

Golden questions live in `eval/golden/` (dev, val and a frozen test split). The score is citation F1 against gold.

```bash
# free: gold recall of the real search and reranking code (cached question vectors)
.venv/bin/python -m eval.tune_retrieval app eval/golden/dev.jsonl
# paid: full pipeline on golden items, prints the measured cost; LLM answers are cached
.venv/bin/python -m eval.score run OUT.jsonl eval/golden/dev.jsonl --limit 100
# paid, answer step only: reuse the пункты of an earlier run, to compare prompt changes cheaply
.venv/bin/python -m eval.score run OUT.jsonl eval/golden/dev.jsonl --fixed eval/score-dev-k12.jsonl
# free: F1, status accuracy and retrieval recall per question type
.venv/bin/python -m eval.score report OUT.jsonl
```

Models: `CHAT_MODEL` (rewrite, LLM reranker, gpt-4.1-mini) and `ANSWER_MODEL` (decide and answer, gemini-3.8-flash).
Two small measured gains are switches in `app/config.py`, off until a combined run confirms them: `GAP_SEARCH`
(a judge names what the shown пункты miss, each gap is searched) and `DECIDE_NEIGHBOURS` (neighbours of Decide's picks
also go to the answer). Settings and prompts used only by eval tools live in `eval/settings.py` and `eval/prompts.py`.
Dropped experiments were removed from the code; their results are in `docs/RAG_RESEARCH.md`, their code and data
in commit 4decbe2 (up to R64) and tag `pre-cleanup` (up to R165). Saved run results are in `eval/runs/`.

## Not done yet

- `as_of_date` in `POST /ask` is accepted but ignored; answers use the current text of each act.
- Repealed acts are left out of search (`RETRIEVE_REPEALED=0`); amended versions of an act are not tracked.
- Amended пункты are not flagged.
