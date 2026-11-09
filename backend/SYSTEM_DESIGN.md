# customs-rag: System Design (draft for discussion)

Status: proposal. Decisions marked OPEN are not made yet.
Inputs: task card (prd/), `Customs Q&A API Technical Plan and Model Choices.docx`, corpus in `md_files/`.

## 1. Corpus facts (measured on md_files/, 2026-11-09)

- 301 Markdown files, 25 MB total. Median file 36 KB, smallest 1.4 KB, largest 2.1 MB (Налоговый кодекс).
- Big codes: Налоговый кодекс 2.1 MB, Кодекс об адм. ответственности 1.0 MB, Таможенный кодекс 0.9 MB.
- Source is lex.uz: Uzbek law, not EAEU customs code.
- Body text: 298 files Russian, 3 files Uzbek Cyrillic. Titles are often Uzbek.
- All 301 files have `Lex ID` and `Source`. 46 files miss `Status` / `Document form` lines.
- Status values are mixed in 3 scripts: Действующий, Амалда, Amalda (in force); Утративший силу, Ўз кучини йўқотган, O‘z kuchini yo‘qotgan (repealed). Need one normalised field.
- 178 files contain Markdown tables. 0 images. No PDF parsing or OCR needed.

Structure, two kinds:
- Codes: `## Раздел`, `### Глава`, `#### Статья N. Title`, then parts, пункты, подпункты `а)`. Таможенный кодекс has 421 статьи headings.
- Decrees (Постановление, Указ, Приказ): no статьи. Numbered пункты `1.`, `2.`, подпункты `а)`, often an attached ПРИЛОЖЕНИЕ / Положение with its own `### N-глава`.

Traps:
- Пункт numbers restart inside one document (постановление 1-2, then приложение 1-10). Citation ID needs the part.
- Some пункт numbers lost in conversion (sample doc: definitions with no "1."). Parser must infer or flag.
- Exact strings matter: "№ ПП-4230", "№ 202", "ст. 18". Needs keyword search, not only vectors.

## 2. Architecture

```
OFFLINE (plain Python, run once and on re-index)
md_files -> parse header -> split by structure -> chunk + citation ID + metadata
         -> embeddings -> PostgreSQL (pgvector + Russian full-text)

ONLINE (LangGraph, per question)
question -> rewrite (follow-up, typos, abbreviations) -> clarify?
         -> hybrid search (BM25 + vector, RRF) -> [rerank] -> enough evidence?
         -> generate answer with citation IDs -> verify citations -> response
             no evidence -> "not found in the documents"
```

Why ingestion is not in LangGraph: chunk boundaries and IDs must be exact and repeatable. Same view in the Technical Plan doc.

## 3. Decisions

| # | Decision | Options | Recommendation | Why | Status |
|---|---|---|---|---|---|
| 1 | Database | Postgres+pgvector; Qdrant; Chroma; MongoDB+Pinecone | Postgres + pgvector | One system for vectors, Russian full-text, metadata, date filter, chat memory. Pinecone has no real BM25; two DBs must stay in sync | DECIDED |
| 2 | Chunk unit | статья; пункт; подпункт; fixed size | One chunk per пункт (codes: per статья part/пункт), подпункты inside | F1 is exact match on paragraph IDs. Confirm with PM how deep gold IDs go | DECIDED (pending PM on gold depth) |
| 3 | Big chunks | keep; split | Split long статьи by пункт, keep parent ID | Codes have very long статьи | OPEN |
| 4 | Chunk header | none; structural | Doc title + part + глава + статья/пункт prepended before embedding | Short пункт keeps its context | OPEN |
| 5 | Tables | keep as Markdown; flatten | Keep Markdown table inside its пункт chunk | 178 files have tables | OPEN |
| 6 | Embeddings | BGE-M3 local; cloud API (OpenAI / Gemini) | Demo: cloud API if allowed. Final: compare BGE-M3 vs API on golden set | lex.uz is public text, low privacy risk. Confirm with PM | OPEN |
| 7 | Search | vector only; hybrid | Hybrid: Postgres full-text (russian) + pgvector, merged with RRF (k=60) | Exact numbers and terms + paraphrased questions | OPEN |
| 8 | Reranker | now; after demo | After demo, bge-reranker-v2-m3 | Precision gain, not needed to show flow | OPEN |
| 9 | LLM | API model; local | API model the team has a key for | Speed for demo; compare vendors later on golden set | OPEN |
| 10 | Flow | LangGraph | rewrite, retrieve, decide, generate, verify | Already chosen | DECIDED |
| 11 | Follow-ups | LangGraph checkpointer | conversation_id = thread_id | Built-in memory | OPEN |
| 12 | Demo UI | Streamlit template | Yes, demo only | UI is out of scope for the PR | DECIDED |
| 13 | API | FastAPI | After demo, before PR | Required deliverable (REST) | OPEN |

## 4. Citation ID scheme (proposal)

```
lex-<LexID>/<part>/<path>
lex-4587239/main/p-2           постановление, пункт 2
lex-4587239/pril-1/ch-2/p-3/a  приложение 1, глава 2, пункт 3, подпункт а
lex-<TK id>/st-18/p-1          Таможенный кодекс, статья 18, пункт 1
```

Must match the format used in the golden dataset. Ask PM.

## 5. Data model (minimum)

- documents: lex_id, title, form, status (normalised: in_force / repealed / unknown), entry_into_force, adopted_by, source_url, file.
- chunks: id (citation ID), lex_id, part, path, heading text, text, embedding, tsvector.
- Later: chunk_links (cross-references, amends, repeals) for `as_of_date` and expansion.

## 6. Demo scope (tomorrow)

Include:
- Ingest all 301 files with structure-aware chunker.
- Hybrid search.
- Answers in Russian with citations (document + пункт / статья).
- "Not found in the documents" on weak evidence.
- Follow-up questions in Streamlit chat.

Skip for now: golden dataset, F1 harness, as_of_date, reranker, cross-references, FastAPI.

Template warning: most templates use `RecursiveCharacterTextSplitter`. Replace it with the structure chunker.

## 7. After demo (to PR, deadline 25 Nov 2026 23:59 KST)

1. FastAPI `POST /ask` (question, conversation_id, as_of_date).
2. Golden dataset (300+), annotation guide, F1 scoring script, held-out test split.
3. Reranker, clarification_needed, as_of_date filter, citation verification.
4. Error analysis until F1 >= 0.80 (M1), then >= 0.90.
5. Test and re-index instructions.

## 8. Open questions

1. Is a cloud LLM / embedding API allowed? Which provider has a key?
2. Citation granularity in gold: статья, пункт or подпункт?
3. Exact ID format expected by graders?
4. Is amendment history available for as_of_date? (Status only in headers now.)
5. Are the 3 Uzbek-text files in scope? Uzbek questions?
6. GPU available for BGE-M3 / reranker?

## 9. Chunker rules (approved 2026-11-09)

- Header fields from metadata block; status normalised to in_force / repealed / unknown.
- New part at every ПРИЛОЖЕНИЕ / Положение (numbering restarts).
- Decrees: пункт marker `3.`. Codes: статья heading, пункт marker `1)` inside. Подпункты `а)` stay inside the пункт chunk.
- Статья intro text prepended to every пункт of that статья.
- Chunk over 6,000 chars packed into pieces at line boundaries (`p-1#1`, `p-1#2`); first line and table header repeated; citation stays `p-1`. Over-long single lines cut at sentence ends.
- Пункт numbers restarting inside a статья = lists inside части: whole статья is one chunk (`st-30`).
- Статья suffixes normalised: "125 ^2" and "125 ²" both become `st-125²`.
- Numbering restart outside статьи without a ПРИЛОЖЕНИЕ heading starts a new part (`part-N`).
- Unnumbered leading text becomes `p-1` with `inferred=true`.
- ID: `lex-<id>/<part>/st-18/p-1`; adjust if PM gives gold format.
- Embedded text = path header + chunk text.
