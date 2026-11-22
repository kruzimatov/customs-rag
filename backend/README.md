# customs-rag-chatbot

Question answering over 301 Uzbek regulations from lex.uz (Russian text).
Answers only from the documents, cites the exact статья / пункт, says when the answer is not in the documents,
asks a short question when the request is unclear, and supports follow-up questions.

Demo version. Research log: `docs/RAG_RESEARCH.md`. Early design and plan (historical): `docs/SYSTEM_DESIGN.md`, `docs/PLAN.md`.

## Status (22 Nov 2026)

Paused. Research rounds R1 to R70 are in `docs/RAG_RESEARCH.md`; no idea since R56 beat noise on dev.

| Split | Questions | Citation F1 | Status accuracy | Notes |
|---|---|---|---|---|
| test (frozen, run once, R58) | 114 | 0.637 (95% CI 0.573 to 0.702) | 0.87 | gpt-4.1 Decide and answer, `GAP_SEARCH=1` |
| val (R55) | 69 | 0.702 | 0.94 | gpt-4.1, fixed context, no gap search |

The test split was run once and stays the reported score; new ideas are checked on dev and val only.
Largest remaining loss: companion пункты (conditions, exceptions, a second act) that are not similar to the question,
so they never reach the 12 shown пункты or Decide drops them. Review images: `reports/workflow-2026-11-22.png`,
`reports/what-we-tried-2026-11-22.png`.

## Requirements

- Python 3.13 and [uv](https://docs.astral.sh/uv/) (or pip)
- Docker (for Postgres + pgvector)
- An OpenAI API key

## Run the demo

```bash
# 1. Python environment
uv venv -p 3.13 && uv pip install -r requirements.txt

# 2. Settings: copy, then put your OpenAI key into .env
cp .env.example .env

# 3. Database (Postgres 17 + pgvector on localhost:5433; tables are created automatically)
docker compose up -d

# 4. Load the corpus: chunk 301 files and embed them (one time)
.venv/bin/python -m ingest.load md_files
#    It prints the token count (~8.8M tokens, about $1.15 with text-embedding-3-large, the model all eval numbers use) and asks before paying.

# 5. Chat
.venv/bin/streamlit run ui/streamlit_app.py
```

Open http://localhost:8501. Each question costs about 1 cent (gpt-4.1-mini).

The first question downloads the cross-encoder `BAAI/bge-reranker-v2-m3` (about 2 GB) and runs it on this machine
(`RERANK_BACKEND=local`). To run it on a GPU instead, set `RERANK_BACKEND=modal` after a one-time
`modal setup` and `modal deploy gpu/reranker.py` (uses your Modal credit, not OpenAI).

## REST API

```bash
.venv/bin/uvicorn app.main:app
```

Interactive docs: http://localhost:8000/docs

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
              -> ingest/load.py      OpenAI embeddings -> Postgres (pgvector + Russian full-text)

question -> app/graph.py (LangGraph)
            rewrite (typos, abbreviations, follow-ups; asks back on one-word messages)
            -> app/retrieval.py: keyword + vector search merged with RRF (250 пункты),
               plus a vector search inside the 5 best acts
            -> cross-encoder (app/rag/rerank.py) scores each пункт by its best 1,500-char window,
               blended with the search rank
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

Models: `CHAT_MODEL` (rewrite, LLM reranker, default gpt-4.1-mini) and `ANSWER_MODEL` (decide and answer, default gpt-4.1).
Two small measured gains are switches in `app/config.py`, off until a combined run confirms them: `GAP_SEARCH`
(a judge names what the shown пункты miss, each gap is searched) and `DECIDE_NEIGHBOURS` (neighbours of Decide's picks
also go to the answer). Settings and prompts used only by eval tools live in `eval/settings.py` and `eval/prompts.py`.
Dropped experiments were removed from the code; their results are in `docs/RAG_RESEARCH.md`, their code in commit 4decbe2.

## Not done yet

`as_of_date`, amendment / repeal flags. See `docs/PLAN.md` and the experiment ledger in `docs/RAG_RESEARCH.md`.
