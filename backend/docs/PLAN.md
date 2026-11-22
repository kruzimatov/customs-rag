> Historical: written in early November 2026, before the reranker, golden set, Decide step and evaluation were built. Current pipeline: README.md. Results: docs/RAG_RESEARCH.md.

# Plan

Goal: a REST API that answers customs questions in Russian using only the supplied regulations,
with every factual sentence citing the exact document and provision. Deadline: 25 November 2026, 23:59 KST.

## Deliverables

- PR with ingestion, retrieval and the API, plus instructions for testing and re-indexing
- Annotation guide, golden dataset (300+ questions), scoring harness, evaluation reports
- Exact-match citation F1 on the held-out test split: 0.80 at Milestone 1, 0.90 at final delivery
- Also reviewed: citation support, refusals, clarification, follow-ups, date handling

## Done

- Corpus inventory and structure-aware chunking with citation IDs
- PostgreSQL + pgvector storage, embeddings for the whole corpus
- Hybrid retrieval (full-text + vector, RRF)
- LangGraph flow: rewrite, clarification, not found, cited answers, ID verification, follow-ups
- REST API: `POST /ask`, `GET /health` (FastAPI)
- Streamlit chat for trying it, Docker setup, README

## Remaining

API and metadata
- Apply `as_of_date` in `POST /ask`
- Document number, adoption date and type in `documents`
- Tests

Evaluation
- Annotation guide
- Golden dataset: realistic questions with typos, abbreviations, unanswerable and ambiguous cases;
  reference answers and all paragraph-level citation IDs; expert validation; versioned; train/test split
- Scoring script: citation precision, recall, F1; refusal and clarification accuracy
- Baseline report, then a report after each improvement

Quality
- `as_of_date` filtering, flags for repealed and amended provisions
- Cross-reference extraction and expansion
- Reranker
- Citation support check (does the cited text back the sentence)
- Error analysis until F1 >= 0.80, then >= 0.90

## Timeline

| Dates | Work | Result |
|---|---|---|
| 10-13 Nov | Metadata (number, adoption date, type), cross-reference parser, annotation guide, scoring harness, first 50 questions | Baseline F1 on a pilot set |
| 14-18 Nov | Dataset to 300+, expert validation starts, reranker, date and status filter, flags | Dataset v1, train/test split |
| 19-22 Nov | Reference expansion, citation support check, error analysis | Milestone 1 report (F1 >= 0.80) |
| 23-25 Nov | Tuning, tests, re-index and test instructions, PR | Final report (F1 >= 0.90), PR |

Expert validation time is the main dependency; the dataset work starts first for that reason.

## Open questions

- Is amendment history available, or only the current text of each document?
- Citation depth and ID format in the golden dataset: статья, пункт or подпункт?
- Who validates the golden dataset, and how much time do they have?
- Markdown has no page numbers: is the provision path enough?
- Are Uzbek questions in scope?

## Risks

- Expert time for the golden dataset
- Gold citation format may differ from ours; IDs may need mapping
- Without amendment history, date handling is limited to document-level dates
- Over-citing lowers precision, under-citing lowers recall
