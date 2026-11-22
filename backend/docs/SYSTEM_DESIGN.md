> Historical: written in early November 2026, before the reranker, golden set, Decide step and evaluation were built. Current pipeline: README.md. Results: docs/RAG_RESEARCH.md.

# System design

REST API that answers customs questions in Russian using only the supplied Uzbek regulations (lex.uz).
Every factual sentence cites the exact document and provision. If the documents do not answer the question,
the API says so; if the question is ambiguous, it asks one short question.

Components are marked **[built]** or **[planned]**. Timeline: `PLAN.md`.

## 1. Requirements and where they are handled

| Requirement | Section |
|---|---|
| Index the corpus: title, type, number, dates, status, source file, format | 3, 4 |
| Provision paths, cross-references | 3, 4 |
| Answers only from the corpus, a citation for every sentence | 6, 7 |
| Follow-ups via `conversation_id` | 7 |
| Norm in force on `as_of_date`, flag amendments and repeals | 8 |
| `clarification_needed`, "not found in the documents" | 7 |
| REST API | 9 |
| Golden dataset (300+), annotation guide | 10 |
| Scoring harness, reports, F1 0.80 / 0.90 | 11 |
| Testing and re-index instructions | 12 |

## 2. Corpus

- 301 Markdown files in `md_files/`, 25 MB. Median file 36 KB, largest 2.1 MB (Налоговый кодекс).
- 298 files have Russian body text, 3 are in Uzbek. Titles are often in Uzbek.
- Every file starts with a metadata block: Lex ID, Source, and usually Status, Document type, Document form,
  Entry into force, Adopted by (body, signer, date, number). 46 files have no Status line.
  Status values appear in three scripts (Действующий / Амалда / Amalda).
- 178 files contain Markdown tables. No images, no scans, no page numbers.
- Texts are current versions: only 8 amendment notes in 5 files, no "утратил силу" markers in the text.
  Repeal is known only from the Status field (5 documents).
- References are frequent: "статья N" 3,393 times (58 files), "пункт N" 2,060 times (172 files),
  references to other acts by number 5,039 times (298 files).

Two structures:

- Codes and laws: `Раздел` > `Глава` > `Статья N` > пункты `1)` > подпункты `а)`. Heading levels differ between files.
- Decrees (Постановление, Указ, Приказ): numbered пункты `1.` and `ПРИЛОЖЕНИЕ` parts, each restarting at 1.

## 3. Architecture

```
INGESTION (plain Python, on first load and on re-index)
  md_files/*.md
    -> chunker            one chunk per пункт, citation IDs                    [built]
    -> metadata parser    number, adoption date, type                          [planned]
    -> reference parser   cross-references -> chunk_links                      [planned]
    -> embeddings         text-embedding-3-small                               [built]
    -> PostgreSQL 17 + pgvector                                                [built]

ANSWERING (LangGraph, per request)
  POST /ask                                                                    [built]
    -> rewrite            follow-ups, typos, abbreviations, clarification      [built]
    -> retrieve           full-text + vector, RRF                              [built]
                          as_of_date / status filter                           [planned]
    -> rerank             cross-encoder, 50 -> 8                               [planned]
    -> evidence check     not found below threshold                            [built]
    -> expand references  add cited-by-text provisions                         [planned]
    -> generate           sentences + citation IDs                             [built]
    -> verify             IDs exist [built], cited text supports sentence      [planned]
    -> respond            status, answer, citations, flags                     [built, flags planned]

EVALUATION (offline)
  golden dataset -> scoring harness -> reports                                 [planned]
```

Ingestion is plain code, not LangGraph, because citation IDs must be exact and identical on every run.
One PostgreSQL database holds vectors, full-text index, metadata, links and chat memory, so nothing has to be synced.

## 4. Ingestion

### 4.1 Chunking [built] (`ingest/chunker.py`)

One chunk per пункт.

- Headings are recognised by their words, not their level: `Статья N` opens a статья, `ПРИЛОЖЕНИЕ` opens a new part.
  Other headings (глава, раздел, боб, §) only update the path.
- Пункт markers `N.` or `N)`; the first style seen in a статья or part splits, the other stays inside the chunk.
- Подпункты, tables and plain lines stay inside their пункт. A статья's intro text is added to each of its пункты.
- Numbers restarting inside a статья are lists inside части: the whole статья is one chunk.
- Numbering restarting outside статьи without a ПРИЛОЖЕНИЕ heading starts a new part.
- Text before пункт 2 with no пункт 1 becomes пункт 1 with `inferred = true`.
- Chunks over 6,000 characters are split into pieces at line boundaries, repeating the first line and table header.
- Embedded text = path + chunk text.

Citation IDs:

```
lex-<LexID>/<part>[/st-<N>][/p-<N>][#<piece>]

lex-4587239/main/p-2            decree, пункт 2
lex-4587239/pril-1/p-3          приложение 1, пункт 3
lex-2876352/main/st-18/p-1      Таможенный кодекс, статья 18, пункт 1
lex-97661/main/st-175²          статья 175²
lex-3802366/pril-1#4            piece 4 of a long chunk; the citation is lex-3802366/pril-1
```

Result: 17,207 chunks, no duplicate IDs, 31 inferred. If the golden dataset uses a different format or depth,
a mapping layer converts between them; the chunk IDs stay stable.

### 4.2 Metadata [partly built]

Built: lex_id, title, form, normalised status (`in_force` / `repealed` / `unknown`), entry into force, adopted by,
source URL, file.
Planned: document number and adoption date parsed from "Adopted by" (`31.10.2019, № 6`), document type from its
field, format (`md`). Page numbers do not exist in Markdown; the provision path replaces them.

### 4.3 Cross-references [planned]

Rule-based parser over each chunk:

- Internal: "статьи 104", "пунктом 3 настоящего Положения", "подпунктами «а» и «б» настоящего пункта"
  resolved within the same document and part.
- External: "постановлением ... № ПП-4230", "Таможенным кодексом" resolved to a lex_id through document numbers
  and titles. Unresolved references are stored with their raw text.
- Stored in `chunk_links (src_id, dst_id, dst_lex_id, kind, raw_text)`; kind is `refers_to`, later also
  `amends`, `repeals`, `implements` if the data allows.

Used in retrieval (section 6) and in the golden dataset, which must include cross-referenced provisions.

### 4.4 Loading [built] (`ingest/load.py`)

- Upserts documents and chunks; deletes chunks that no longer exist in a file.
- Unchanged chunks keep their embedding; changed ones are embedded again, so re-indexing pays only for changes.
- Shows the token count and asks before paying. Saves after every batch of 100.

## 5. Storage (`sql/schema.sql`)

- `documents`: lex_id, title, form, status, entry_into_force, adopted_by, source_url, file.
  Planned: number, adopted_on, doc_type.
- `chunks`: id, lex_id, path, text, inferred, `embedding vector(1536)`, `tsv` (generated, `russian` configuration).
  Indexes: HNSW (cosine) on embedding, GIN on tsv, B-tree on lex_id.
- `chunk_links` [planned]: cross-references.
- LangGraph checkpoint tables: chat memory per conversation.

## 6. Retrieval

### 6.1 Hybrid search [built] (`app/retrieval.py`)

One SQL query: keyword search (question words joined with OR, `to_tsquery('russian')`, top 50) and vector search
(cosine, top 50), merged with Reciprocal Rank Fusion `1/(60 + rank)`. Pieces of one пункт are merged.
Each result carries its cosine similarity. Wrapped as a LangChain `BaseRetriever`.

### 6.2 Date and status filter [planned]

Added to the same query as a `WHERE` condition (section 8). Never left to the LLM.

### 6.3 Reranker [planned]

Hybrid search returns 50 candidates; a cross-encoder reads question and пункт together and keeps the best 8.
Start with `bge-reranker-v2-m3` (multilingual, open, runs locally). Alternative if local latency is too high:
a hosted rerank API. Chosen by recall@8 and latency on the dev split.

### 6.4 Reference expansion [planned]

After reranking, provisions referenced by the top пункты (one hop through `chunk_links`, at most 4) are added
to the context and marked as referenced. The LLM may cite them when they are needed for the answer.

## 7. Answering flow (`app/graph.py`)

```
START -> rewrite --unclear--> clarify -> END
                 --clear----> retrieve -> [rerank] -> evidence check --weak--> not_found -> END
                                                                   --ok----> [expand] -> generate -> verify
verify --ok--> respond -> END
       --failed, first attempt--> generate (with feedback)
       --failed again or no answer--> not_found -> END
```

- rewrite [built] (LLM): standalone Russian question from the last 6 messages; typos, abbreviations
  (ТН ВЭД, ДТ, ГТК, ТК, СЭЗ); returns a clarification question only for vague requests.
- evidence check [built]: best similarity below 0.45 means not found, without calling the LLM.
  The threshold will be tuned on the dev split (refusal accuracy vs. recall).
- generate [built] (LLM): sentences, each with the IDs that support it, only from the given пункты;
  minimal complete set of citations.
- verify, step 1 [built] (code): every cited ID must be among the given ones.
- verify, step 2 [planned] (LLM judge): for each sentence, does the cited text support it? Unsupported sentences
  trigger one retry, then are removed; if nothing remains, not found.
- Memory [built]: LangGraph `PostgresSaver`, `conversation_id` = thread ID.
- Models: `gpt-4.1-mini` for rewrite and generation, temperature 0, structured output. Larger models are compared
  on the dev split only if answers are weak.

## 8. Date handling and repeal / amendment flags [planned]

What the corpus allows:

- Each document has an entry-into-force date and a status. There is no version history and no repeal date.

Rules:

1. Documents with `entry_into_force > as_of_date` are excluded from retrieval. `as_of_date` defaults to today.
2. Repealed documents are excluded from answers. If one ranks high, the response flags it
   (`repealed`, lex_id) so the user knows a related act existed.
3. Documents with unknown status are used and flagged `status_unknown`.
4. Every response with `as_of_date` in the past carries the flag `current_text_only`:
   the corpus holds current wordings only.
5. The 8 amendment notes are kept in the text; the parser will flag their provisions as `amended`.

If the client provides amendment history, a `provision_versions (chunk_id, valid_from, valid_to, text)` table
replaces rule 4 and retrieval selects the version valid on `as_of_date`.

## 9. REST API (`app/main.py`) [built]

`POST /ask`

```json
request:  {"question": "...", "conversation_id": "optional", "as_of_date": "optional YYYY-MM-DD"}
response: {
  "conversation_id": "...",
  "status": "answered | not_found | clarification_needed",
  "answer": "text",
  "sentences": [{"text": "...", "citation_ids": ["lex-2876352/main/st-290"]}],
  "citations": [{"id": "...", "path": "...", "source_url": "https://lex.uz/docs/2876352"}],
  "flags": [{"type": "repealed | status_unknown | amended | current_text_only", "lex_id": "...", "note": "..."}],
  "notes": []
}
```

`flags` [planned]. `GET /health` checks the database. Input validation by Pydantic (422 on bad input).
FastAPI serves interactive docs at `/docs`. A conversation is continued by sending its `conversation_id` back.

## 10. Golden dataset [planned]

### 10.1 Format

`eval/data/golden_v<N>.jsonl`, one question per line:

```json
{"id": "q0001", "type": "answerable", "question": "...", "history": [], "as_of_date": null,
 "reference_answer": "...", "gold_citations": ["lex-2876352/main/st-18/p-1"],
 "author": "...", "validated_by": "...", "notes": ""}
```

Types: `answerable`, `unanswerable`, `ambiguous` (expects clarification), `followup` (with `history`),
`date` (with `as_of_date`).

### 10.2 Making it

1. Sample пункты across document types and topics (codes, decrees, tariff tables).
2. Draft questions from them: realistic phrasing, typos, abbreviations, colloquial wording, Latin-letter Russian.
   An LLM may draft; a person rewrites and checks every question.
3. For each question, the annotator searches the corpus and lists **all** relevant provisions, including
   cross-referenced, amending and implementing ones, not only the source пункт.
4. Add unanswerable questions (topic not in the corpus, or close but not covered) and ambiguous ones.
5. Expert validation of every question and citation set.
6. Target: at least 300 questions, roughly 65% answerable, 12% unanswerable, 10% ambiguous, 8% follow-up,
   5% date.

### 10.3 Annotation guide

`eval/ANNOTATION_GUIDE.md`: what counts as a relevant provision, citation depth (same as gold format),
when to include referenced provisions, how to write reference answers, examples of each question type,
edge cases (tables, repealed acts, provisions split into pieces).

### 10.4 Versioning and split

The dataset lives in git with a changelog. Split by question, stratified by type: 70% dev, 30% test.
The test split is used only for milestone reports, never for tuning.

## 11. Evaluation [planned]

`eval/score.py` runs every question through `ask()` (same code path as the API) and writes a report.

Metrics:

- Citation F1 (main): per question, exact match of the cited ID set against the gold set
  (`#piece` suffixes removed). Precision = correct / cited, recall = correct / gold. Macro-average over questions.
- Unanswerable: correct if status is `not_found` (refusal accuracy). Ambiguous: correct if `clarification_needed`.
- Follow-up and date accuracy: F1 on those types separately.
- Citation support rate: share of sentences the judge accepts.
- Retrieval recall@8: share of gold citations present among the retrieved пункты (separates search errors from
  generation errors).
- Latency and cost per question.

Reports: `eval/reports/<date>_<run>.md` + `.json` with the configuration (models, thresholds, commit),
metrics overall and by type, and the list of failed questions.

Improvement loop: run on dev, sort failures (gold not retrieved / retrieved but not cited / extra citation /
wrong refusal), fix the biggest group, run again. Milestone numbers come from the test split.

Every run is announced with its cost before it starts (about 1 cent per question with current models).

## 12. Quality and operations

- Tests [planned]: offline pytest for the chunker, citation verification, scoring and API schemas.
  No API calls in tests.
- Re-index [built]: add or replace files in `md_files/`, run `python -m ingest.load md_files`.
- Configuration [built]: `.env` (key, database URL, models). Secrets never in git.
- Local database [built]: `docker compose up -d` (PostgreSQL 17 + pgvector, tables created automatically).
- Demo UI [built]: Streamlit chat (`ui/streamlit_app.py`), not part of the deliverable.

## 13. Open questions

- Is amendment history available? It decides section 8.
- Citation format and depth in the gold set (статья / пункт / подпункт)?
- Who validates the dataset, how much time?
- Are Uzbek questions in scope?
- Is the provision path acceptable instead of page numbers?
