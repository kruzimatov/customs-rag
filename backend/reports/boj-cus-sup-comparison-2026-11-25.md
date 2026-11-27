# boj.cus-sup vs our customs-rag: what it does, what to take

*25 Nov 2026. Read-only review of `~/Desktop/Projects/boj.cus-sup` (2 commits, both 21 Feb 2026, by one author). Nothing was run, no paid calls. Every claim below points at a file so you can check it yourself.*

## The short answer

- **Is Pinecone + MongoDB better than our Postgres + pgvector? No, not for this project.** The database is not what makes a RAG system accurate. The pipeline around it is. For our size (301 acts) one Postgres does everything in one query: vectors, full-text keywords, and metadata. Their own code shows the cost of splitting across two databases (details in section 4).
- **Is their system better than ours overall? No, and their code shows it.** Their "hybrid search" is only vector search (there is a TODO admitting it), there is no reranker in use, no "not found" step, and citations are section titles of what the prompt assumes is a single document.
- **Their evaluation can't be compared with ours.** They report "answer correctness 0.61" from RAGAS (an LLM judge that compares answers to reference answers). We measure citation F1 against gold пункты. Different questions, different metric, and their question file is not in the repo.
- **Three things are worth taking** (section 5): automatic repealed-act detection from lex.uz, paragraph-level links into lex.uz, and a free check of how we do on Uzbek-language acts. Plus a few product features if you want a demo (streaming answers, upload dashboard).

---

## 1. What boj.cus-sup is

A customer-support chatbot API for Uzbek customs law ("Bojhona Customer Support", `README.md`). Built with:

| Part | What they use | File |
|---|---|---|
| Web API | FastAPI with streaming answers (SSE: the answer appears word by word) | `app/api/chat.py` |
| Vector database | Pinecone (a hosted, paid vector search service) | `app/db/pinecone_handler.py` |
| Document store | MongoDB (a database that stores JSON-like documents) | `app/db/mongo_handler.py` |
| Embeddings | OpenAI `text-embedding-3-small` at question time; Qwen3 / Novita / DeepInfra / OpenAI options at ingest time | `app/core/config.py`, `app/ingest/embedding_manager.py` |
| Answer model | gpt-4.1, temperature 0 | `app/core/config.py`, `app/llm/gpt.py` |
| Login | Telegram login | `app/api/auth.py` |
| Admin UI | React dashboard to upload files and watch ingestion jobs | `dashboard/` |
| Evaluation | RAGAS scripts with gpt-4o / gpt-4o-mini as judge | `scripts/evaluation/` |

## 2. How a question flows through it

File: `app/services/hierarchical_chat_service.py` (`generate_answer`, around line 420).

1. **Search.** The question is embedded and Pinecone returns the 10 closest chunks (`TOP_K_CHUNKS = 10`). Only vectors. No keyword search.
2. **Pick nodes.** Each chunk belongs to a "node" (a heading section of a markdown file). They keep up to 10 nodes.
3. **Expand to the parent.** For each node they take its parent section **and all of the parent's children** from MongoDB, and glue that text together. This is the "hierarchical" idea, also called *small-to-big*: search with small pieces, answer with the bigger section around them.
4. **Answer.** Everything goes into one gpt-4.1 prompt (`app/chains/prompts.py`, `SYSTEM_PROMPT_FILENAME_CITATION`) that asks for a Russian answer, a list of cited sections, and 3–4 suggested follow-up questions.

How documents get in (`app/ingest/hierarchical_md_ingestor.py`, `app/ingest/node_tree.py`):

- Markdown is split into a tree by `#` headings.
- Each heading's own text is cut into **1000-character pieces with 100 characters of overlap** (LangChain `RecursiveCharacterTextSplitter`, i.e. it cuts by length, not by legal structure).
- Only the piece text is embedded. The heading path (act → chapter → article) is stored as metadata but **not** put into the embedded text.
- Full section text goes to MongoDB (`context_store` collection); pieces and vectors go to Pinecone.

## 3. Side by side

| | boj.cus-sup | our customs-rag |
|---|---|---|
| Chunk unit | 1000-char slices inside heading sections | Legal пункт / статья (`ingest/chunker.py`) |
| What gets embedded | slice text only | path + text (`embed_text` in `ingest/chunker.py:218`) |
| Keyword search | none (see 4.1) | yes, Postgres full text, blended with vectors |
| Reranker | none in use | bge-reranker cross-encoder on Modal + LLM reranker |
| Context given to the LLM | parent + all its children, no size cap | top 12 пункты |
| "Not in the law" handling | prompt says "say so" | separate Decide step, measured |
| Citation | section title; source label hard-coded | пункт ids, checked against gold |
| Act status (in force / repealed) | separate scraper script, not used in answers | `status` column from file headers (`sql/schema.sql:7`) |
| Evaluation | RAGAS answer scores, data not in repo | citation F1 on dev/val/test gold, confidence intervals, ledger |
| Tests | manual API call scripts | pytest suite |
| Product parts | streaming, Telegram login, admin dashboard, Docker | simple UI, Docker |

## 4. Problems found in their code (evidence)

These are the reasons I say their system is not better. Each is something you can open and see.

### 4.1 "Hybrid search" is not hybrid
`app/db/pinecone_handler.py`, `query_hybrid`:
> `# TODO: This is not a true hybrid search. It only performs a dense search with the dense_vector. The text_query is ignored.`

And `ALPHA = 0.8` in config (the weight that would mix keyword and vector scores) is never read anywhere. In customs law, exact words matter a lot (codes like "код 109", act numbers, "графа 44"). Pure vector search is weak at those. We have real keyword search.

### 4.2 No reranker
A `rerank()` method exists on the Qwen embedding class (`embedding_manager.py`), but nothing calls it (`grep ".rerank("` finds no caller). Our cross-encoder reranker was one of our biggest measured gains.

### 4.3 Question and documents may be embedded by different models
- At question time: `OpenAIEmbeddings(model=settings.OPENAI_EMBEDDING_MODEL)` → `text-embedding-3-small` (`hierarchical_chat_service.py:41`).
- At ingest time: `EmbeddingManager`, whose default is `EmbeddingModel.qwen` (`config.py`).

Vectors from two different models are not comparable. It only works if their `.env` happens to set both to the same OpenAI model. Also `.env.example` sets `EMBEDDING_MODEL=text-embedding-3-small`, which is not one of the allowed values (`qwen`, `openai`, `novita_qwen`, `deepinfra`), so a fresh setup from the example would fail at startup. This tells me the config was in flux and probably not re-tested.

### 4.4 Context can explode
For every hit they add the parent section and **all** its children (`_build_llm_context`). If a hit sits under a big chapter, the whole chapter goes into the prompt. There is no length limit. More text is not better: our own neighbour bonus test (adding nearby пункты) was dropped in our ledger for not helping.

### 4.5 Built around one document
The prompt says "The CONTEXT contains sections from a single document", the examples are from the Customs Code, and the returned source label is hard-coded: `"source": "Таможенный кодекс"` (`hierarchical_chat_service.py`, in `generate_answer`). Our corpus has 301 acts and many questions need two acts at once.

### 4.6 Smaller issues
- **Ranking order looks reversed.** `_select_top_nodes` keeps the *minimum* score per node and sorts ascending. With cosine similarity (higher = better) that ranks worst first. It does no harm today only because both limits are 10, so all nodes are kept anyway.
- **Unstable ids.** Node ids are random (`uuid4` in `node_tree.py`), so they change on every re-ingest. You can't build a gold set on ids that change. Ours are stable (`lex-<id>/<path>`).
- **Text before the first heading is never indexed** (`walk` skips level 0).
- **Ingest deletes your source files** after success: `os.remove(path)` in `ingest_directory`.
- **Two databases drift apart.** Deleting old vectors uses a Pinecone metadata filter, and their own comment says it "fails on free plans" (`delete_by_parent_mongo_id`). Then MongoDB is cleaned but Pinecone keeps orphan vectors that still show up in search.
- **Prompt examples with specific answers.** The prompt contains full worked answers for "код 109" and "код 004". If those came from their test questions, their score is inflated (the same leak problem we banned for ourselves). I can't confirm, because their question file isn't in the repo.
- **A real-looking API key is committed** in `scripts/evaluation/evaluate_chatbot.py`. Don't reuse it, and don't copy that file into our repo as-is.
- The "semantic relations" graph (`relation_builder.py`, LLM-built links between sections) is off by default (`ENABLE_SEMANTIC_RELATIONS = False`) and its expansion function `_expand_with_relations` is never called. So the graph idea was built but not used or measured. This matches our own finding that a cross-reference graph did not help.

### 4.7 Their evaluation
- What exists: `docs/chatbot_accuracy_report.md` reports RAGAS **answer correctness 0.608**, faithfulness 0.869, answer relevancy 0.851, answer similarity 0.928, judged by gpt-4o-mini. There are also scripts for retrieval scores (RAGAS context precision/recall) and a confidence-interval script (`scripts/rnd/calculate_ci.py`).
- What is missing: the question file is read from an absolute path on the author's laptop (`/Users/bahodirnematjonov/.../questions_ground_truth.json`), so we can't see the questions, how many there are, or whether they overlap the prompt examples. The report gives no sample size and no confidence interval. There is no citation metric.
- Plainly: **0.61 answer correctness and our 0.64 citation F1 measure different things on different questions. Neither number says which system is better.** A fair head-to-head would mean running both on our gold set, which needs their Pinecone index and paid calls, so I did not propose it.

## 5. What they do better, and what to take

Ranked by value for us. Costs are for OpenAI only unless said otherwise.

### Take: automatic "repealed act" check from lex.uz (free)
`scripts/act_warnings/check_warnings.py` downloads each act's lex.uz page and looks for `<div class="act_warning">`, which lex.uz shows on acts that lost force. We currently read status from the file header, and **9 of our 301 md files have an empty status** (they become `unknown`). In R76 we relabelled two acts by hand. A small script that checks every `lex_id` and updates `status` would catch these automatically and keep the corpus current. No LLM, no paid API, just web requests to lex.uz. Effort: about an hour.

### Take: links to the exact paragraph on lex.uz (free, UX)
`app/ingest/lexuz_ingestor.py` builds links like `https://lex.uz/ru/docs/<id>#<anchor>` that jump to the cited paragraph. Our UI links to the whole act (`app/main.py:34`, `https://lex.uz/docs/{lex_id}`). For a user (and your mentor's demo) a link that lands on the right пункт is much nicer. Catch: we need the anchor ids, which our md_files don't store. They come from the lex.uz HTML, so this needs a one-time scrape. Effort: half a day.

### Check, don't implement yet: Uzbek-language questions and acts (free check)
Their prompt and `translate_query` show they worried about Russian/Uzbek mixing (they planned to search with both a Russian and an Uzbek version of the question, though `translated_query` is always empty in the live code). About half our acts are Uzbek (status headers: 104 Russian "Действующий", 144 Uzbek "Амалда/Amalda"). A free offline check: split our existing gold@12 by the language of the gold act. If Uzbek-gold questions score clearly lower, a bilingual query is worth one paid test later. If not, skip it.

### Already tried by us: small-to-big parent expansion
Their main idea. We tested a close relative (the neighbour bonus) and dropped it on measured results, and we already have a DECIDE_NEIGHBOURS switch for this. I would not re-test this unless the Uzbek check above or a failure review points at "the right пункт was found but its parent was needed".

### Product features (only if you want a nicer demo)
- **Streaming answers** (SSE): the answer appears as it is written instead of after a 10+ second wait. `app/utils/streaming.py`, `app/api/chat.py`.
- **Admin upload/ingest dashboard**: `dashboard/` (React). Overkill for the practicum.
- **Suggested follow-up questions** at the end of each answer (prompt section "Следующие вопросы"). Cheap UX touch, but it lengthens answers and could hurt citation precision if the model cites more, so measure if added.
- **Per-question debug files** (`SAVE_DEBUG_FILES`: saves search hits, expanded context and final prompt per question). We already have `eval/stages.py`, so no need.

### Don't take
- Pinecone / MongoDB (section 6).
- Fixed 1000-char chunks. Our пункт chunking was confirmed twice (R46, R75) and by outside research.
- The LLM relation graph. Not used or measured by them, and our cross-ref graph test failed.
- Swapping to Qwen3 embeddings. Their config offers it, but we have a no-model-swap rule (Gemini was the one exception).

## 6. Pinecone + MongoDB vs Postgres + pgvector, plainly

**What each one is:**
- **pgvector** adds a vector column and nearest-neighbour search to Postgres. Your vectors, text, metadata and keyword index live in one table and one query.
- **Pinecone** is a hosted service that only stores vectors plus small metadata. You don't run a server, it scales to very large sizes, and you pay for it (their `.env.example` says "Paid pinecone account").
- **MongoDB** stores JSON documents. They use it for full section texts and the parent/child tree, because Pinecone can't hold that.

**Why it's not better for us:**
1. **Accuracy doesn't come from the database.** Given the same embeddings, both return essentially the same nearest neighbours. Our gains came from chunking, keyword + vector blending, reranking and the Decide step, all of which live in our code, not in Postgres.
2. **Hybrid search is easier in Postgres.** We combine full-text ranking and vector distance in SQL. In Pinecone you must build separate sparse vectors for keywords. They never got that working (section 4.1).
3. **One database means no drift.** They have to keep Pinecone and MongoDB in sync by hand, and their own comment admits deletes can fail and leave orphans (section 4.6).
4. **Size.** Pinecone pays off at millions to hundreds of millions of vectors or with many tenants. We have 301 acts. pgvector handles that easily on a laptop.
5. **Cost and lock-in.** Postgres is free and local. Pinecone is a paid external service, which goes against your low-spend rule for no gain.

**When I would switch:** if this became a public service with millions of documents and no one to run a database. That is not this project.

## 7. Suggested next steps (all free)

1. Write the lex.uz `act_warning` status checker and fill the 9 unknown statuses. Measure nothing; it is a data fix.
2. Run the offline Uzbek-vs-Russian gold@12 split. Decide on bilingual queries from that number.
3. Optional for the demo: streaming answers and paragraph links.

No paid run is proposed here.

## Glossary

- **RAG** (retrieval-augmented generation): find relevant text first, then let an LLM answer only from that text.
- **Embedding / vector**: a list of numbers that represents the meaning of a text, so similar texts have nearby numbers.
- **Vector database**: a database that finds the stored vectors nearest to a question's vector.
- **Dense search**: search by embeddings (meaning). **Sparse / keyword search** (e.g. BM25, Postgres full text): search by exact words.
- **Hybrid search**: combining dense and keyword search results.
- **Reranker / cross-encoder**: a model that reads the question and one candidate together and scores how well they match. Slower but more accurate than vector search, so it is used on a short list.
- **Small-to-big / parent expansion**: search with small pieces, then give the LLM the larger section around the hit.
- **RAGAS**: a library that scores RAG answers using an LLM as judge (answer correctness, faithfulness, relevancy).
- **Faithfulness**: share of claims in the answer that the retrieved text supports.
- **Citation F1** (ours): how well the cited пункты match the gold пункты; balances precision (cited ones are right) and recall (right ones are cited).
- **SSE** (server-sent events): a way for the server to stream the answer to the browser piece by piece.
- **Orphan vectors**: vectors left in the vector database after their source document was deleted elsewhere.
