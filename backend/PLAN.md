# customs-rag: Project Plan

Question-answering API over 301 lex.uz regulations (Uzbekistan, Russian text).
Answers only from the corpus, cites document + статья/пункт, refuses when evidence is missing.

How it is built: `SYSTEM_DESIGN.md`. Source brief and task card: `prd/`.

## Deadline and deliverables

Deadline: 25 Nov 2026, 23:59 KST. Demo for PM: 10 Nov 2026.

PR containing:
- Ingestion, retrieval, REST API (`POST /ask`)
- Annotation guide, golden dataset (300+ questions), scoring harness, evaluation reports
- Instructions to run tests and re-index documents

## Targets

- Exact-match citation F1 >= 0.80 at Milestone 1, >= 0.90 at final delivery
- Measured on a held-out test split of the golden dataset
- Also checked: citation support, refusals ("not found in the documents"), clarification_needed, follow-ups (conversation_id), as_of_date

F1 penalises extra citations as much as missing ones.

## Stack (decided)

- PostgreSQL + pgvector (vectors, Russian full-text, metadata, chat memory)
- OpenAI API (embeddings + LLM)
- Ingestion: plain Python. Answering flow: LangGraph
- FastAPI for the API, Streamlit for the demo only

## Phases

### Phase 1. Demo (10 Nov)
- Setup: Postgres + pgvector, project skeleton, .env
- Structure-aware chunker (rules in SYSTEM_DESIGN.md section 9), check script
- Embed and load all 301 files
- Hybrid search (full-text + vector, RRF)
- LangGraph flow: rewrite, retrieve, decide, answer with citations, "not found"
- Streamlit chat with follow-ups

### Phase 2. API and evaluation
- FastAPI `POST /ask` (question, conversation_id, as_of_date)
- Annotation guide, golden dataset, train/test split
- F1 scoring script, first baseline report

### Phase 3. Milestone 1 (F1 >= 0.80)
- Reranker (bge-reranker-v2-m3 or similar)
- clarification_needed, citation verification
- Error analysis after every run

### Phase 4. Final (F1 >= 0.90)
- as_of_date filter, cross-reference expansion
- Compare embeddings / LLMs on the dev split
- Test and re-index instructions, PR

## Risks

- Golden dataset needs expert time; main schedule risk
- Gold citation format and depth unknown; IDs may need changing
- No amendment history in corpus; as_of_date relies on status and entry date only
- Over-citing lowers precision, under-citing lowers recall

## Open questions for PM

- Citation depth in gold: статья, пункт or подпункт? Exact ID format?
- Amendment history available for as_of_date?
- 3 Uzbek-text files and Uzbek questions in scope?
- Who validates the golden dataset, how many hours?

## Status

- [x] Brief and task card received
- [x] Corpus received (301 md files)
- [x] Core stack decided
- [ ] Setup
- [ ] Demo
