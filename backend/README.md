# customs-rag-chatbot

Question answering over 301 Uzbek regulations from lex.uz (Russian text).
Answers only from the documents, cites the exact статья / пункт, says when the answer is not in the documents,
asks a short question when the request is unclear, and supports follow-up questions.

Demo version. Design: `SYSTEM_DESIGN.md`. Plan and remaining work: `PLAN.md`.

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
            rewrite (typos, abbreviations, follow-ups, clarification)
            -> app/retrieval.py: keyword + vector search, merged with RRF, top 8 пункты
            -> not found if evidence is weak
            -> answer in Russian, each sentence cites пункт IDs
            -> verify IDs, retry once
         -> ui/streamlit_app.py
```

## Re-index after adding or changing documents

Put the `.md` files into `md_files/` and run step 4 again.
Only new or changed chunks are embedded; chunks removed from a file are deleted.

## Checks

```bash
.venv/bin/python -m ingest.chunker md_files    # free: chunk stats + self-check
.venv/bin/python -m app.retrieval "вопрос"     # one embedding call: top search results
```

## Not done yet

Golden dataset and F1 evaluation, `as_of_date`, amendment / repeal flags, cross-references, reranker.
See `PLAN.md`.
