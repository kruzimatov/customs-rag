# System design

Question answering over Uzbek regulations from lex.uz. Answers are in Russian, come only from the corpus,
and cite the exact provision. If the corpus has no answer, the system says so; if the question is unclear, it asks.

## Corpus

- 301 Markdown files in `md_files/`, 25 MB. Median file 36 KB, largest 2.1 MB (Налоговый кодекс).
- 298 files have Russian body text, 3 are in Uzbek. Titles are often in Uzbek.
- Every file starts with a metadata block: Lex ID, Source, and usually Status, Document form, Entry into force, Adopted by.
  46 files have no Status line. Status values appear in three scripts (Действующий / Амалда / Amalda).
- 178 files contain Markdown tables (tariff lists and similar). No images, no scans.

Two structures:

- Codes and laws: `Раздел` > `Глава` > `Статья N` > пункты `1)` > подпункты `а)`.
  Heading levels (`##` to `#####`) differ between files.
- Decrees (Постановление, Указ, Приказ): numbered пункты `1.` and one or more `ПРИЛОЖЕНИЕ` parts, each restarting at 1.

## Architecture

```
Ingestion (plain Python, run once and on re-index)
  md_files/*.md -> chunker -> chunks with citation IDs -> OpenAI embeddings -> PostgreSQL

Answering (LangGraph, per question)
  question -> rewrite -> retrieve -> evidence check -> generate -> verify -> answer
```

Ingestion is plain code because citation IDs must be exact and identical on every run.

## Chunking (`ingest/chunker.py`)

One chunk per пункт.

- The metadata block becomes a `documents` row. Status is normalised to `in_force`, `repealed` or `unknown`.
- Headings are recognised by their words, not their level: `Статья N` opens a статья, `ПРИЛОЖЕНИЕ` opens a new part.
  Other headings (глава, раздел, боб, §) only update the path.
- Пункт markers: `N.` or `N)`. The first style seen in a статья or part is used for splitting; the other style stays inside the chunk.
- Подпункты (`а)`), tables and plain lines stay inside their пункт.
- The intro text of a статья is added to each of its пункты.
- If пункт numbers restart inside a статья, they are lists inside части, so the whole статья is one chunk.
- If numbering restarts outside статьи without a ПРИЛОЖЕНИЕ heading, a new part starts.
- Text before пункт 2 with no пункт 1 becomes пункт 1 with `inferred = true`.
- Chunks over 6,000 characters are split into pieces at line boundaries. Each piece repeats the first line and,
  inside a table, the table header. Single lines over 6,000 characters are cut at sentence ends.
- Embedded text = path + chunk text.

### Citation IDs

```
lex-<LexID>/<part>[/st-<N>][/p-<N>][#<piece>]

lex-4587239/main/p-2            decree, пункт 2
lex-4587239/pril-1/p-3          приложение 1, пункт 3
lex-2876352/main/st-18/p-1      Таможенный кодекс, статья 18, пункт 1
lex-97661/main/st-175²          статья 175² (written "175 ^2" or "175 ²" in the source)
lex-3802366/pril-1#4            piece 4 of a long chunk; the citation is lex-3802366/pril-1
```

Parts are `main`, `pril-N` (after a ПРИЛОЖЕНИЕ heading) or `part-N` (numbering restart).
Result on the corpus: 17,207 chunks, no duplicate IDs, 31 inferred.

## Storage (`sql/schema.sql`)

PostgreSQL 17 with pgvector.

- `documents`: lex_id, title, form, status, entry_into_force, adopted_by, source_url, file.
- `chunks`: id (citation ID), lex_id, path, text, inferred, `embedding vector(1536)`,
  `tsv` (generated full-text column, `russian` configuration).
- Indexes: HNSW (cosine) on `embedding`, GIN on `tsv`, B-tree on `lex_id`.
- LangGraph creates its own checkpoint tables for chat memory.

One database holds vectors, keyword search, metadata and memory, so there is nothing to keep in sync.

## Loading (`ingest/load.py`)

- Upserts documents and chunks, deletes chunks that no longer exist in a file.
- An unchanged chunk keeps its embedding; a changed one is embedded again. Reruns do not pay twice.
- Shows the token count and asks before calling the API. Saves after every batch of 100.
- Embedding model: `text-embedding-3-small` (1536 dimensions). Full corpus: 8.8M tokens.

## Retrieval (`app/retrieval.py`)

One SQL query:

1. Keyword search: question words joined with OR, `to_tsquery('russian')`, ranked by `ts_rank_cd`, top 50.
2. Vector search: cosine distance on the question embedding, top 50.
3. Reciprocal Rank Fusion: `1/(60 + rank)` from each list, summed.
4. Pieces of the same пункт are merged; the top 8 distinct citations are returned.

Each result carries its cosine similarity, used for the not-found decision.
Wrapped as a LangChain `BaseRetriever`.

## Answering flow (`app/graph.py`)

```
START -> rewrite --unclear--> clarify -> END
                 --clear----> retrieve --similarity < 0.45--> not_found -> END
                                       --otherwise---------> generate -> verify
verify --ok--> respond -> END
       --bad IDs, first attempt--> generate
       --bad IDs again or no answer--> not_found -> END
```

- rewrite (LLM): standalone question in Russian, typos fixed, abbreviations expanded,
  follow-ups resolved from the last 6 messages. Returns a clarification question only for vague requests.
- retrieve: the hybrid retriever above.
- evidence check: best similarity below 0.45 means not found, without calling the LLM.
- generate (LLM): answer sentences, each with the citation IDs that support it, using only the retrieved пункты.
- verify (code): every cited ID must be among the retrieved ones.
- Memory: LangGraph `PostgresSaver`; `conversation_id` is the thread ID.
- LLM: `gpt-4.1-mini`, temperature 0, structured output.

`ask(graph, question, conversation_id)` returns status, text, answer sentences with citation IDs, and sources.
Both the REST API (`app/main.py`, `POST /ask`) and the Streamlit UI call it.

## UI (`ui/streamlit_app.py`)

Streamlit chat for trying the system: example questions, numbered citations, sources with the provision text
and a lex.uz link, a new-chat button. Not part of the deliverable.

## Known limitations

- No amendment history in the corpus: `as_of_date` can only use entry-into-force dates and status.
- Repealed documents are not filtered or flagged yet.
- Cross-references are not extracted.
- In codes, an unnumbered часть after a numbered list is attached to the last пункт.
- Keyword search with OR adds some noise; a reranker is planned.
- Verification checks that cited IDs exist, not that they support the sentence.
