# Full RAG system architecture audit

Date: 27 November 2026

Scope: read-only inspection of `app/`, `ingest/`, `sql/schema.sql`, the evaluation code needed to trace contracts, `docs/RAG_RESEARCH.md`, and `/private/tmp/customs-rag-architecture-26-nov.md`. No environment file, database, test split, network service, paid call, server, or job was accessed. Existing unrelated working-tree changes were not changed.

## Executive assessment

**Fact.** The implemented answering path is a defensible small system: deterministic structure-aware ingestion, Postgres hybrid retrieval, a selection gate that limits answer evidence, structured LLM outputs, code-controlled routing, and a citation verifier. The strongest runtime integrity property is real: an answered sentence must cite an ID drawn from the documents the answer step was allowed to see. `app/graph.py:102-139`; `tests/test_graph.py:19-24,64-69,110-125`.

**Fact.** The checked-in runtime is not the current measured target described by the research record. Code defaults to `text-embedding-3-large`, `embedding_large_v2`, an enabled `BAAI/bge-reranker-v2-m3` cross-encoder, and an OpenAI answer model. `app/config.py:8-18,52-59`. The research record says embedding-2 with no cross-encoder was the target direction and says the cross-encoder reduced top-12 recall on that embedding model. `docs/RAG_RESEARCH.md:1973-1975`; `/private/tmp/customs-rag-architecture-26-nov.md:1073-1078`. The same record reports a HyDE mix as retrieval-confirmed, but that feature has no runtime node or configuration option in `app/`. `docs/RAG_RESEARCH.md:2084-2089`; `app/graph.py:193-205`; `app/config.py:1-59`.

**Inference.** The immediate architecture risk is configuration and experiment drift, not missing infrastructure. The simplest correct system is one explicit, measured production profile, with discontinued branches removed or isolated from the runtime, after an offline replay and approved confirmation run. A graph database, a new vector store, and higher-capability LLMs are not justified by the cited evidence.

## Actual pipeline

### Ingestion and storage

1. **Fact.** Markdown acts are parsed into one citable unit per пункт where possible. The walker tracks part, section, article and point, constructs stable IDs such as `lex-…/main/st-…/p-…`, and splits only text exceeding 6,000 characters into `#1`, `#2`, etc. pieces. `ingest/chunker.py:69-91,94-199`.
2. **Fact.** Each embedded string is `path + newline + text`; the path includes available Russian title, annex name, section, article and point label. `ingest/chunker.py:188-199,218-219`. Unit tests cover a Russian title and annex name, but not the wider legal-numbering cases asserted by `_check()`. `tests/test_chunker.py:20-29`; `ingest/chunker.py:222-232`.
3. **Fact.** Loading upserts documents and chunks, deletes chunks absent from a reloaded document, clears only the configured embedding column when path or text changes, then embeds rows missing that configured column. `ingest/load.py:23-39,42-87`. The loader deliberately leaves other embedding columns stale after a chunk changes. `ingest/load.py:39`.
4. **Fact.** `documents.status`, `entry_into_force`, and related fields are stored, but runtime retrieval searches `chunks` without joining `documents` or applying legal-status/date filters. `sql/schema.sql:3-22`; `app/retrieval.py:28-52`.

### Request through response

1. **Fact.** `POST /ask` accepts a question, optional conversation ID and optional `as_of_date`, obtains a compiled graph from FastAPI lifespan state, and returns graph text, structured sentences and sources whose IDs were cited. `app/main.py:12-44`; `app/schemas.py:9-26`.
2. **Fact.** The graph retains messages per `conversation_id` in a Postgres LangGraph checkpointer. Rewrite sees the last configured three messages, emits a standalone Russian question and an optional clarification, then resets transient answer state. `app/graph.py:32-34,208-224`; `app/config.py:50-51`.
3. **Fact.** Retrieval embeds the rewritten question, runs FTS and vector search to depth 200, fuses ranks with weighted RRF (keyword 1, vector 3, k 60), keeps distinct citation IDs, then performs vector-only searches inside up to five acts represented near the top of the hybrid list. `app/retrieval.py:28-52,97-111`; `app/config.py:27-36`.
4. **Fact.** The enabled local cross-encoder ranks all candidate text windows, blends its rank with the original search rank, and returns the top 30 candidates. A chat-model reranker then selects up to 12 documents, falling back to pool order for missing IDs. `app/retrieval.py:114-144,172-174`; `app/graph.py:42-55`; `app/config.py:35-38,52-59`.
5. **Fact.** Optional gap search, off by default, asks a separate model to name missing aspects, retrieves for each gap, and adds at most four new documents. `app/config.py:40-47`; `app/graph.py:58-72`; `app/rag/gaps.py:14-30`.
6. **Fact.** The evidence gate checks whether the maximum vector similarity carried by the retrieved documents is at least 0.45. Below that it routes directly to `not_found`; otherwise Decide receives all shown documents. `app/graph.py:75-84,175-182`; `app/config.py:49`.
7. **Fact.** Decide returns structured items and IDs. Code disregards a `not_in_context` verdict if it names a shown ID, disregards a `sufficient` verdict if it names none, and trusts only exact shown IDs or a recognised suffix after one. Only an `ambiguous_query` verdict sends clarification. `app/graph.py:80-100,179-182`; `tests/test_graph.py:44-61,110-125`.
8. **Fact.** Generate sees only selected documents. It can include shown neighbours only if those neighbours were already in `state["docs"]`; it never fetches fresh neighbours. It is retried once without a refusal instruction if Decide selected evidence but the first generation refuses. `app/graph.py:102-133`; `app/config.py:41,50`; `tests/test_graph.py:99-107,128-134`.
9. **Fact.** Verification rejects any sentence with no citations or citations outside the generation evidence set. A valid answer is rendered with citations and status `answered`; empty or still-invalid output becomes `not_found`. `app/graph.py:136-190`; `tests/test_graph.py:19-32`.

## Required claim checks

### Vector model and column consistency

**Fact.** The model, dimensions and column are independent environment strings. Runtime query embedding uses `EMBED_MODEL` and `EMBED_DIMENSIONS`; SQL uses `EMBED_COLUMN`; ingestion writes the same named column. `app/config.py:8-16`; `app/retrieval.py:26,55-64`; `ingest/load.py:32-38,59-76`.

**Fact.** There is no startup inspection of PostgreSQL column dimensions, no stored model/provenance metadata, and no code assertion that the configured model created the vectors in the configured column. FastAPI startup only compiles the checkpointer graph. `app/main.py:12-16`; `app/graph.py:193-213`; `sql/schema.sql:14-34`.

**Fact.** The documented configuration-cache incident is evidence that this is a real failure mode: a run embedded 112 rewrites with the wrong model under an OpenAI cache key after import ordering selected the wrong configured column. `docs/RAG_RESEARCH.md:2031`.

**Inference.** A deployment can silently query a stale or semantically incompatible vector column when dimensions happen to agree, or fail at query time when they do not. The schema itself contains three 1,536-dimensional historical columns and one 1,024-dimensional local column, but no model identity table. `sql/schema.sql:20,28-34`.

**Proposal.** Before changing retrieval quality, add a free startup validation that reads a small vector from the configured column, checks dimensionality against configuration, and compares a persisted per-column model identity/version and embedding-input recipe against the configured profile. Ingestion should update that metadata transactionally when it fills a column. This is a guardrail, not new infrastructure.

### Status routing

**Fact.** Status assignment is centralized in `after_rewrite`, `after_retrieve`, `after_decide`, and `after_verify`; node functions do not directly set status except terminal formatting nodes. `app/graph.py:142-190`. This matches the project rule and is covered by focused unit tests. `tests/test_graph.py:27-32,58-75`.

**Fact.** Current status code contradicts Decide's declared `not_in_context` semantic by using selected IDs as the decisive signal instead. This is deliberate and tested. `app/state.py:31-42`; `app/graph.py:87-93`; `tests/test_graph.py:44-55`.

**Measured evidence.** The current research record found the 0.45 similarity gate fired for none of 217 embedding-2 dev rows, with heavy overlap among answered, not-found and clarification similarities, and recommends removal on that profile. `docs/RAG_RESEARCH.md:2140-2144`.

**Inference.** On the intended embedding-2 profile, `after_retrieve` is dead quality logic: it adds a status branch yet cannot distinguish the statuses it is meant to protect. On the legacy OpenAI profile, there is insufficient current measured evidence in the inspected files to endorse it as an answerability classifier.

**Proposal.** Remove the cosine status gate when adopting embedding-2, leaving `not_found` to Decide's shown-evidence selection. Keep the empty-search behavior as a simple, deterministic `not_found` case. Confirm with the existing offline saved traces and replay before a paid run.

### Citation restriction and verification

**Fact.** The restriction is enforced twice: Decide IDs are intersected with shown document IDs, then verifier IDs are intersected with the smaller generation-evidence set. `app/graph.py:84,87-100,102-106,136-139`. The response only exposes cited source records from retrieved documents. `app/main.py:31-43`.

**Fact.** The stated contract that every answered sentence carries at least one shown citation is true for graph-produced responses after verification. Tests exercise empty, invented and mixed citation IDs and 500 random Decide outputs. `tests/test_graph.py:19-24,64-69,110-125`.

**Gap.** `Sentence.text` and `Sentence.citation_ids` have no non-empty Pydantic constraints, and graph state stores `answer` as `list[dict]`, not `list[Sentence]`. `app/state.py:21-29,45-54`. Verification catches empty citations but not empty sentence text, and static shape guarantees are weaker than the stated Pydantic boundary policy.

**Proposal.** Make internal answer state typed `list[Sentence]` or a typed serialisable equivalent and require nonblank sentence text and at least one citation at schema validation. Keep the existing runtime verifier as defence in depth.

### Evidence gate

**Fact.** “Evidence gate” currently means two unrelated mechanisms: cosine threshold before Decide and citation-ID validation after Generate. `app/graph.py:75-77,136-139`.

**Inference.** This name overload obscures which gate is responsible for a `not_found`, complicating stage attribution. The pipeline trace records route and best similarity, which helps, but the response has no reason code. `eval/models.py:118-134`; `eval/score.py:101-121`.

**Proposal.** Name them distinctly in code and traces as `topic_similarity_gate` and `citation_evidence_verifier`. Add a stable terminal reason enum to internal trace data, not necessarily the public API.

## Obsolete switches, dead paths and complexity

### Highest-confidence cleanup candidates

1. **Fact.** Gap search is a live runtime branch despite being disabled by default. The current fresh-gap screen failed its prespecified rule, was not stacked, and is only retained as a future candidate. `app/config.py:42-47`; `app/graph.py:60-72`; `docs/RAG_RESEARCH.md:2091-2095`.

   **Proposal.** Delete the app branch and preserve it in `eval/` until a new measured experiment passes. This removes an extra LLM call plus up to three sequential embedding/retrieval/reranking chains from the production graph. `app/graph.py:65-72`.

2. **Fact.** `DECIDE_NEIGHBOURS` is off by default and, when enabled, only permits already shown documents. `app/config.py:41`; `app/graph.py:102-106`; `tests/test_graph.py:128-134`.

   **Inference.** It is effectively redundant for a top-12 selection unless the top-12 already contains numeric neighbours. It does not implement the old “fetch neighbours” experiment. The architecture document lists neighbours among dropped ideas. `/private/tmp/customs-rag-architecture-26-nov.md:114-123`.

   **Proposal.** Remove the switch and `neighbour_ids` from the runtime path unless a measured result specifically supports this shown-only interpretation.

3. **Fact.** The R78 alternative answer endpoint is an open app switch, but the examined R78 evidence is a val screen with default runtime unchanged, not a completed default change. `app/config.py:19-22`; `docs/RAG_RESEARCH.md:1928`.

   **Proposal.** Keep one named deployment profile outside application logic rather than a generic endpoint switch in ordinary production configuration. Do not retain an open experiment switch after its decision.

4. **Fact.** Legacy vector columns remain in schema and only one configured column is invalidated when chunks change. `sql/schema.sql:20,28-34`; `ingest/load.py:32-39`.

   **Inference.** Keeping comparison columns is reasonable for offline work, but the runtime schema has no way to identify which columns are current and query-safe. This increases accidental mismatch risk without measured answer-quality benefit.

   **Proposal.** Retain historical columns only if eval reads them; label them in metadata as historical and make the runtime profile choose one validated production column. Do not add columns until a measured experiment warrants one.

### Duplicated or misplaced logic

**Fact.** There are two ranking stages with the same generic name: local cross-encoder ranking in `app.retrieval.rank()` and LLM ID selection in `app.graph.rerank()`. `app/retrieval.py:114-125`; `app/graph.py:42-49`.

**Inference.** They are not functionally duplicate, but the names hide their separate contracts and led the architecture document to describe only one cross-encoder plus LLM rerank stage. `/private/tmp/customs-rag-architecture-26-nov.md:519-525`.

**Proposal.** Rename them conceptually to `cross_encoder_rank` and `select_context` before further changes. Keep only the measured stage for the chosen embedding profile. The research says the cross-encoder did not add gold on embedding-2, while the runtime default enables it. `docs/RAG_RESEARCH.md:1973-1975`.

**Fact.** Retrieval construction is split between SQL hybrid/inside-act search, local ranking, `documents()` conversion, and graph-level LLM selection. `app/retrieval.py:28-174`; `app/graph.py:42-62`. The core search chain exists once through `candidates()`, which is good. `app/retrieval.py:172-174`.

**Inference.** The primary duplication concern is evaluation-to-runtime drift, not copied runtime retrieval code: several eval modules reproduce fusion and fixed-context mechanics to evaluate variants. That is appropriate only while variants remain out of `app/`; it becomes dangerous when documentation calls a variant “current” before one production profile is installed.

## Runtime risks

1. **Fact.** LLM calls and OpenAI query embedding have configured timeouts. `app/graph.py:26-29`; `app/retrieval.py:55-64`; `app/config.py:23-25`.

   **Fact.** Ingestion creates `OpenAIEmbeddings` without a timeout, and database operations have no configured connect, pool-acquisition or statement timeout. `ingest/load.py:75-76`; `app/db.py:9-16`; `app/main.py:21-25`; `app/retrieval.py:104-110`.

   **Fact.** Modal embedding/reranking has no client-side timeout. Comments state a remote function has its own timeout, but the app does not enforce one. `app/rag/embed_local.py:37-42`; `app/rag/rerank.py:35-40`.

   **Proposal.** Put all timeout values in the validated production profile and enforce DB statement/pool timeouts plus ingest embedding timeout. Log and count an explicit failure response; do not silently fall back to a different model or retrieval mode.

2. **Fact.** Application modules create a global database pool and global LLM clients at import time. `app/db.py:16-17`; `app/graph.py:26-29`. Tests must monkeypatch the pool class before imports to avoid database access. `tests/conftest.py:1-25`.

   **Inference.** This conflicts with the intended dependency-injection and startup-validation architecture, makes configuration import order consequential, and contributed to the recorded model/column cache incident in eval. `docs/RAG_RESEARCH.md:2031`.

   **Proposal.** Construct clients in FastAPI lifespan/dependencies and inject them into graph/retrieval factories. This is a simplification and makes startup validation testable.

3. **Fact.** `as_of_date` is accepted but explicitly not applied, while document status is also not searched. `app/schemas.py:9-13`; `app/main.py:44`; `app/retrieval.py:28-52`.

   **Inference.** The API can imply a time-qualified legal answer without honoring its only time input. This is a contract and data-model gap, not a search-ranking problem.

   **Proposal.** Either remove `as_of_date` from the public request until support is real, or reject it explicitly. Later, implement it only with a documented legal-effective-date model and measured tests. Do not pretend `entry_into_force` alone resolves amendment/repeal history.

4. **Fact.** Ingestion preserves each document's source URL, but the API ignores it and constructs every citation URL as `https://lex.uz/docs/{lex_id}`. `ingest/chunker.py:47-55`; `ingest/load.py:23-30`; `app/main.py:32-36`.

   **Inference.** The stored field does not currently support the API contract, and URLs for sources whose canonical URL differs from that pattern can be wrong even though the correct value exists in storage.

   **Proposal.** Return the stored canonical source URL through retrieval metadata and use it in the response, with the constructed lex.uz URL only as an explicit fallback.

5. **Fact.** The top similarity is computed across all retrieved hits, including inside-act expansion candidates, and copied unchanged onto every document. `app/retrieval.py:136-144`.

   **Inference.** The topic gate does not represent the selected top-12 evidence set, so even on a profile where it fires its decision signal is broader than the evidence Decide receives.

   **Proposal.** If retaining any topic gate, compute its signal from the same final shown context or remove it as R107 recommends for embedding-2.

## Tests and evaluation gaps

**Fact.** Offline unit coverage is solid for citation restrictions, status routers, retrieval deduplication/windowing, keyword-token construction, chunk path labels and stage scoring. `tests/test_graph.py:13-148`; `tests/test_retrieval.py:14-112`; `tests/test_chunker.py:20-29`; `tests/test_stages.py:11-27`.

**Fact.** The replay tool prevents paid embedding calls with an invalid key and cached vectors, but it re-runs the graph with fixed context and therefore depends on cached LLM responses for strict identity. It reports differences in status, citations, answer, retrieved IDs, selected IDs and route. `eval/replay.py:1-50`.

**Fact.** The research measured deterministic citation-score arithmetic against Ragas with zero item mismatches, but both scores use the same model-written gold. `docs/RAG_RESEARCH.md:2131-2132`.

**Gap.** No inspected test verifies the FastAPI response end to end, startup vector-column compatibility, `as_of_date` behaviour, current/repealed-document exclusion, database timeouts, failure observability, or that production config matches the latest accepted evaluation profile. `tests/`; `app/main.py:12-44`; `app/config.py:1-59`.

**Fact.** Gold quality remains a material validity risk. The architecture report says the 400 questions were generated and checked by model agents rather than a customs expert. `/private/tmp/customs-rag-architecture-26-nov.md:27-35,78-82`. The newer record has prepared a blinded 30-case human review packet but says no label change is valid until human review. `docs/RAG_RESEARCH.md:2158-2162`.

**Proposal.** Before optimizing another retrieval branch, complete the blinded expert audit. It is the lowest-cost check on whether citation F1 is measuring legally necessary support.

## Measured evidence and the simplest path forward

**Fact.** Hybrid RRF remains warranted: with embedding-2, vector-only was worse by 0.010 at top 12, and alternate score fusion did not pass its confidence rule. `docs/RAG_RESEARCH.md:1996-1999,2097-2101`. Do not replace Postgres or remove keyword search.

**Fact.** HyDE mix improved retrieval on dev by 0.029 at top 12 (95% CI +0.003 to +0.055) and val by 0.042 (CI +0.014 to +0.071), but end-to-end dev F1 improvement was +0.015 with CI crossing zero and therefore failed the prespecified all-question keep rule. `docs/RAG_RESEARCH.md:2084-2089,2122-2129`.

**Fact.** Fresh gap search also failed its prespecified retrieval keep rule, and forward-link expansion had negligible or non-significant gains. `docs/RAG_RESEARCH.md:2079-2082,2091-2095`. The architecture document's proposed `chunk_links` target is therefore not implemented and is not currently supported as a production-quality improvement. `/private/tmp/customs-rag-architecture-26-nov.md:500-535`; `sql/schema.sql:1-34`.

**Fact.** The latest stage attribution says top-12 retrieval is the largest loss, especially multi-act: in R104 HyDE dev, 125 gold provisions were not shown, 55 were shown but not selected, and 22 were selected but not cited. `docs/RAG_RESEARCH.md:2158-2161`.

**Proposal.** The simplest correct roadmap, in order:

1. Declare one production profile from a confirmed run. Until an approved end-to-end confirmation exists, do not describe HyDE mix, embedding-2, or an alternate answer endpoint as live production behaviour.
2. Add only startup profile validation, timeout/error observability, and one API-contract test. These remove correctness risk without adding retrieval complexity.
3. Remove or move to `eval/` the disabled gap branch, shown-only neighbour switch, and unselected experiment endpoint switch. Keep hybrid RRF.
4. Remove the similarity status gate when the validated embedding-2 profile is installed, as the measured R107 result recommends.
5. Run free replay and saved-trace stage reports after each simplification. Obtain approval and a cost estimate before the one end-to-end confirmation run.
6. Complete the blinded human gold audit before pursuing structural additions such as link expansion or new models.

No recommendation here requires a higher LLM, a graph database, another vector database, or other infrastructure.
