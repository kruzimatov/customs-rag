# RAG research notes (15 Nov 2026)

Local notes, not committed. Round 1: 17 web searches, one paper read in full (Uzbek legal RAG). Round 2 is appended at the end.

## 1. What happens to our OpenAI embeddings?

Nothing is lost.
- The OpenAI vectors stay in their own database column, `embedding_large`. A local model gets a new column next to it.
- Switching between them is one config value, the same way we switched from small to large.
- Rule: the question and the пункты must be embedded by the same model. An OpenAI question vector cannot be compared with a local-model пункт vector. A local experiment means: embed all 17,207 chunks locally (free), embed questions locally (free), compare against today's numbers.

## 2. What the research says, mapped to our weaknesses

Most relevant: a 2026 paper on an Uzbek legal RAG on the same lex.uz corpus, chunked by provision with heading paths (https://huggingface.co/papers/2608.29284.md).
- The retriever is where the gains are; fine-tuning the answering model failed and was abandoned.
- Their 178-question test (correct пункт in top 5):

| model | top-5 hit rate | cost |
|---|---|---|
| gemini-embedding-001 | 0.961 | paid API |
| Qwen3-Embedding-4B | 0.893 | local, free |
| arctic-embed-l-v2.0 | 0.876 | local, free |
| arctic fine-tuned on about 7k real question–chunk pairs | 0.916 | local, free |

- They use hybrid search, because legal questions use exact terms (article numbers, law names).

### Weakness 1: long пункты, one vector each (our main loss)
- Small-to-big / parent-document retrieval: search small pieces, give the model the whole пункт. Fits our case: windows embedded, citation stays the пункт. https://zeroentropy.dev/concepts/parent-document-retrieval/
- Late chunking (Jina): embed the whole document, split afterwards. Mixed on legal text. https://arxiv.org/html/2409.04701v3 , https://real.mtak.hu/231265/1/BDCC-09-00315.pdf
- Multi-vector / ColBERT: per-token vectors; single vectors miss detail in long legal documents. https://www.mdpi.com/2079-9292/15/3/541 . bge-m3 can produce these locally.
- Contextual retrieval (Anthropic): 50–100 tokens of context per chunk; failed retrievals -49%, -67% with a reranker. https://anthropic.com/research/contextual-retrieval . Our heading path covers part of this; the rest needs an LLM (paid).

### Weakness 2: everyday multi-part questions
- Question decomposition: sub-questions, search each, merge, rerank. MRR@10 +36.7% on multi-hop tests, costs an LLM call. https://arxiv.org/html/2507.00355v1 . Our rule-based splitting is a cheap version.
- HyDE: LLM writes a fake legal-style answer, search with it. Helps short queries vs formal documents. https://arxiv.org/abs/2212.10496v1 , https://www.elastic.co/search-labs/blog/hyde-semantic-search-elasticsearch

### Weakness 3: the reranker cannot be measured for free
- Community: hybrid candidates plus a cross-encoder reranker gave the biggest jump.
- Russian benchmark: best pairing bge-m3 + bge-reranker-v2-m3. https://arxiv.org/pdf/2504.12879
- Both local and free, so top 8 becomes measurable for free.

### Weakness 4: "not found" (F) and clarification (G)
- Sufficient context (Google, ICLR 2025): a judge asks "do these пункты answer the question?"; with model confidence, about +10 points on the right-vs-wrong balance. https://arxiv.org/pdf/2411.06037v2 . Our answer check is a version.
- Clarification: plain prompting detects ambiguity only slightly better than chance (CLAM, https://arxiv.org/pdf/2212.07769), matching our two failures. Newer: clarifying questions from the retrieved пункты (RAC, https://arxiv.org/pdf/2601.11722).

### Embedding models for Russian
- bge-m3 best at retrieval in the ruMTEB paper. https://arxiv.org/html/2408.12503v1
- USER-bge-m3: Russian-tuned bge-m3. https://huggingface.co/deepvk/USER-bge-m3
- FRIDA: Russian, but 512-token limit (bad for long пункты). https://huggingface.co/ai-forever/FRIDA
- Qwen3-Embedding led multilingual MTEB in June 2025. https://qwenlm.github.io/blog/qwen3-embedding
- Our 1536-of-3072 cut costs about 1–2% (one third-party test), not worth changing.

## 3. Plan, free first
1. Local embedding model vs today's 0.685 (top 30): USER-bge-m3 or bge-m3, Qwen3-Embedding-0.6B, arctic-embed-l-v2.0.
2. Small-to-big: paragraph windows for long пункты, cite the whole пункт.
3. Local cross-encoder reranker (bge-reranker-v2-m3): top 8 measurable for free.
4. Later: fine-tune (we have about 460 question–пункт pairs vs their 7k).

## 4. What to learn

| concept | why it matters here | search for |
|---|---|---|
| Embeddings, cosine similarity | how meaning search works | text embeddings explained cosine similarity |
| Bi-encoder vs cross-encoder | why a reranker beats a vector but is slower | bi-encoder vs cross-encoder sentence-transformers |
| Chunking strategies | our main loss is long chunks | RAG chunking strategies small-to-big parent document |
| BM25, hybrid search, RRF | our keyword plus vector merge | hybrid search BM25 reciprocal rank fusion |
| Recall@k, MRR, nDCG | how retrieval is graded | recall@k MRR nDCG explained |
| MTEB leaderboard | picking an embedding model | MTEB leaderboard Russian retrieval |
| Query rewriting, HyDE, decomposition | fixing the question side | HyDE query decomposition RAG |
| Overfitting, held-out splits | why dev, val and test exist | train validation test split overfitting |

Read first, in order:
1. Seven Failure Points of RAG: https://arxiv.org/html/2401.05856v1
2. Anthropic Contextual Retrieval: https://anthropic.com/research/contextual-retrieval
3. Uzbek legal RAG paper: https://huggingface.co/papers/2608.29284.md
4. Parent-document retrieval: https://zeroentropy.dev/concepts/parent-document-retrieval/
5. Google Sufficient Context: https://arxiv.org/pdf/2411.06037v2

## Round 1 sources
- https://anthropic.com/research/contextual-retrieval
- https://arxiv.org/html/2408.12503v1
- https://huggingface.co/deepvk/USER-bge-m3/blob/main/README.md
- https://huggingface.co/ai-forever/FRIDA
- https://arxiv.org/pdf/2510.06999
- https://real.mtak.hu/231265/1/BDCC-09-00315.pdf
- https://www.mdpi.com/2079-9292/15/3/541
- https://lr.us.psf.lt/r/LocalLLaMA/comments/16cbimi/yet_another_rag_system_implementation_details_and
- https://builder.aws.com/content/3JFkwmkvAwnqyAC4SpWLY7xOhlc/the-document-was-right-there-why-your-rag-answers-wrong
- https://arxiv.org/abs/2212.10496v1
- https://www.elastic.co/search-labs/blog/hyde-semantic-search-elasticsearch
- https://arxiv.org/pdf/2504.12879
- https://huggingface.co/BAAI/bge-reranker-v2-m3
- https://arxiv.org/pdf/2411.06037v2
- https://arxiv.org/pdf/2212.07769
- https://arxiv.org/pdf/2601.11722
- https://qwenlm.github.io/blog/qwen3-embedding
- https://arxiv.org/html/2409.04701v3
- https://arxiv.org/html/2507.00355v1
- https://arxiv.org/html/2401.05856v1
- https://zeroentropy.dev/concepts/parent-document-retrieval/
- https://huggingface.co/papers/2608.29284.md
- https://webscraft.org/blog/1536-vs-3072-embeddings-porivnyannya-dlya-poshuku-po-dokumentah-ta-rag?lang=en

---

# Round 2 (15 Nov): primary sources read

Read through WebFetch: Anthropic Contextual Retrieval (engineering post), BGE-M3 paper (results tables), RusBEIR, Summary-Augmented Chunking (legal), Seven Failure Points, Question Decomposition, German Civil Code chunking, Sufficient Context. Plus 7 more searches (Postgres FTS vs BM25, embedding fine-tuning, practitioner posts, chunking benchmarks, LegalBench-RAG). WebFetch returns a model-made extract of each page, not every line; numbers below came from those extracts. Verification against the raw text (downloaded and read myself) is marked "Verified"; unmarked numbers are still from extracts.

## Finding 1: on long Russian documents, keyword-style search beats dense vectors

BGE-M3 paper, MLDR (long-document retrieval), nDCG@10, Russian column:

| method | ru |
|---|---|
| OpenAI ada-002 (dense) | 34.8 |
| mE5-large (512 tokens) | 42.4 |
| M3 dense | 59.5 |
| BM25 | 61.3 |
| M3 multi-vector | 64.2 |
| M3 sparse | 72.9 |
| M3 dense + sparse | 75.6 |

The paper: sparse "turns out to be a more effective method for long document retrieval", about 10 points over dense. https://arxiv.org/html/2402.03216v5
Verified by reading the paper text myself (not a summary): Table 3 values above are correct (13 languages, ru is the 11th column). Correction from the appendix, Table 11: the BM25 in Table 3 uses the XLM-R tokenizer (MLDR average 53.6). BM25 with a proper Lucene analyzer (tokenizing, stemming, stop words) reaches 64.1 on MLDR, above M3 sparse 62.2 and close to M3 All 65.0. The authors: "In long document retrieval (MLDR), M3's sparse doesn't surpass BM25 ... BM25 remains a highly competitive baseline model." Postgres tsvector already gives stemmed Russian lexemes, i.e. the analyzer kind of BM25.

RusBEIR (Russian IR benchmark), long-document sets, nDCG@10: BM25 84.28 / 61.31 beat every neural model (BGE-M3 74.50 / 54.55, USER-BGE-M3 79.41 / 57.53). Best overall: BGE-M3 + bge-reranker 65.85 average vs BGE-M3 alone 61.13. The reranker added +9.41 on long articles for BGE-M3. https://arxiv.org/html/2504.12879

Our case: 41% of gold пункты are over 1,000 characters and those are found far less (0.38-0.48 vs 0.65 in the top 30). Our keyword search alone finds only 0.19 of gold in the top 30.

Why ours is weak: Postgres ts_rank / ts_rank_cd is not BM25. It has no corpus-wide IDF (rare words are not weighted up), no term-frequency saturation. https://www.paradedb.com/learn/search-in-postgresql/bm25 , https://emschwartz.me/comparing-full-text-search-algorithms-bm25-tf-idf-and-postgres/

=> Lead A (free, no new dependency): real BM25 over our chunks, using the Russian lexemes Postgres already produces (tsvector). Measure with the tuning script. Our earlier "rare words" test (dropping words in >0.5% of chunks) lifted keyword-only 0.158 to 0.264, a crude version of IDF; real BM25 should do better.
=> Lead B (free, new dependency): BGE-M3 dense + sparse (+ multi-vector) locally.

## Finding 2: wrong-document retrieval is a known legal problem
Summary-Augmented Chunking paper: on near-identical NDAs, over 95% of retrieved chunks came from the wrong document ("Document-Level Retrieval Mismatch"). Prepending a 150-character document summary to each 500-character chunk roughly halved it. Generic summaries beat expert-designed ones. Hybrid BM25 did not help there (but those are short contract chunks, English). https://arxiv.org/html/2510.06999
Our case: wrong-act citations (ДТС for imports on an export question; benefit rulings vs origin rulings). Our chunks carry the heading path with the act title, but many titles are Uzbek (the export ДТС act title is Uzbek). The title-language probe showed no recall gap, but it did not measure wrong-act confusion. A short Russian document description per act (301 acts, not 17,207 chunks) would be cheap.

## Finding 3: our пункт-level chunking is the right unit
German Civil Code study: structure-aligned units (subsection 0.47, section 0.46 Recall@10) beat fixed windows, semantic clustering, LLM chunking and RAPTOR; they retrieve top 100 units and aggregate to parent sections. https://arxiv.org/html/2605.19806
LegalBench-RAG and a 36-strategy study: structure-aware chunking beats fixed-size. So: keep пункт citations; only add smaller search units inside long пункты (small-to-big), aggregated back to the пункт.

## Finding 4: Anthropic contextual retrieval details
Failure rate (1 - recall@20): 5.7% baseline, 3.7% contextual embeddings, 2.9% + contextual BM25, 1.9% + reranker (Cohere; top 150 reranked to 20). Best embeddings: Gemini and Voyage. They recommend passing 20 chunks, not 5 or 10; "Embeddings+BM25 is better than embeddings on their own". Document summaries alone gave "very limited gains". https://www.anthropic.com/engineering/contextual-retrieval
Our case: we pass 8 пункты. More пункты raise recall but can distract the model; worth measuring later.

## Finding 5: question decomposition needs a reranker to pay off
MultiHop-RAG MRR@10: baseline 0.464, + rerank 0.574, + decomposition 0.498, + both 0.635. Decomposition alone helps little; with a cross-encoder reranker it helps most. The LLM always made 5 sub-queries regardless of need; adds about 16.7 s per query. https://arxiv.org/html/2507.00355v1

## Finding 6: "not found" needs two signals
Sufficient Context (Google): with insufficient context, models still answered 7.7-23.1% correctly and hallucinated 15.4-40.4% (GPT-4o: 23.1 correct / 61.5 abstain / 15.4 hallucinate). An autorater (Gemini 1.5 Pro, 1-shot) labels sufficiency with 93% accuracy. Combining the sufficiency label with the model's own confidence gave 2-10% better accuracy at the same coverage than confidence alone. Fine-tuning to say "I don't know" did not fix it. https://arxiv.org/html/2411.06037v2
Our case: our answer check is a sufficiency judge alone; it hurt D and H. The paper says sufficiency alone is not enough; add a confidence signal (paid to measure).

## Finding 7: Seven Failure Points, mapped
FP1 missing content (our F), FP2 missed top-ranked documents (our main loss), FP4 not extracted (small for us: 0.61 in the 8 vs 0.55 cited), FP6 incorrect specificity (our G), FP7 incomplete (multi-part). Lessons: metadata in chunks helps; changing the embedding model means re-indexing; RAG can only be fully validated at runtime. https://arxiv.org/html/2401.05856v1

## Finding 8: embedding fine-tuning on small data
Practitioner reports: +5 to +15 points recall from a few hundred examples (LlamaIndex bge-small 78% to 84% hit rate). Recipe: 3-5 LLM-generated questions per chunk, MultipleNegativesRankingLoss in sentence-transformers. Warnings: synthetic questions may not match real wording; evaluate on held-out real questions. https://www.llamaindex.ai/blog/fine-tuning-embeddings-for-rag-with-synthetic-data-e534409a3971 , https://www.philschmid.de/fine-tune-embedding-model-for-rag

## Revised plan (free first)
1. Real BM25 on Postgres lexemes, in the tuning script: keyword-only and mixed recall. Free, no new dependency, about an hour.
2. Small-to-big inside long пункты for BM25 (paragraph-level scoring, max per пункт). Free.
3. Local BGE-M3 (or USER-bge-m3): dense + sparse, into a new column. Free, about 2-3 GB download.
4. Local reranker bge-reranker-v2-m3: makes top 8 measurable for free.
5. Short Russian description per act prepended to its chunks (wrong-act problem). Needs re-embedding; free with a local model.

## Round 2 sources
- https://www.anthropic.com/engineering/contextual-retrieval
- https://arxiv.org/html/2402.03216v5
- https://arxiv.org/html/2504.12879
- https://arxiv.org/html/2510.06999
- https://arxiv.org/html/2401.05856v1
- https://arxiv.org/html/2507.00355v1
- https://arxiv.org/html/2605.19806
- https://arxiv.org/html/2411.06037v2
- https://www.paradedb.com/learn/search-in-postgresql/bm25
- https://emschwartz.me/comparing-full-text-search-algorithms-bm25-tf-idf-and-postgres/
- https://tigerdata.com/blog/pg-textsearch-bm25-full-text-search-postgres
- https://www.llamaindex.ai/blog/fine-tuning-embeddings-for-rag-with-synthetic-data-e534409a3971
- https://www.philschmid.de/fine-tune-embedding-model-for-rag
- https://langwatch.ai/docs/cookbooks/finetuning-embedding-models
- https://arxiv.org/html/2603.06976v1
- https://www.emergentmind.com/papers/2408.10343
- https://dev.to/ai_builder/rag-in-production-in-2026-beyond-naive-chunk-and-embed-3803

# Round 3: global legal RAG (read in full from the paper text, 15 Nov)

All numbers below were read by me in the paper text itself, not from summaries.
Correction to earlier notes: "Vietnamese Zalo, fine-tuned e5 NDCG 0.876 vs BM25 0.762" and "Chinese KG+LLM 0.549 to 0.694 / SaRAF" came from search snippets. I did not find them in the papers I read; treat as unverified. Tax chatbots (BR-TaxQA-R) and Russian legal RAG were not read this round.

## R3-1. Legal RAG Bench (Australia, criminal law, Mar 2026)
4,876 passages, 100 expert questions written to be lexically unlike the passage. Same plain LangChain pipeline, only models swapped.
- Retrieval accuracy: Kanon 2 Embedder 86%, text-embedding-3-large 52%, Gemini Embedding 001 53%.
- Correctness (avg over 2 LLMs): Kanon 94.0, TE3-large 76.5, Gemini emb 74.0. LLM choice: Gemini 3.1 Pro 82.3 vs GPT-5.2 80.7, not statistically significant for correctness.
- Worse retrieval came with more hallucination; "many errors attributed to hallucinations ... are in fact triggered by retrieval failures".
- Chunking: split by the document's own hierarchy (chapters, subchapters), then semantic chunking only where a section exceeds 512 tokens.
- Caveat: the authors sell Kanon 2 (disclosed). English only.
Our case: we use the same TE3-large. Our gold-in-8 0.61 vs cited 0.55 also says generation loses little; the loss is retrieval. https://arxiv.org/html/2603.01710

## R3-2. MLEB, Massive Legal Embedding Benchmark (Oct 2025)
10 expert-labelled English legal sets (US, UK, EU, Australia, Ireland, Singapore). NDCG@10 task average:
Kanon 2 86.03, Voyage 3 Large 85.71, Qwen3-Embedding-8B 82.96, Qwen3-Embedding-4B 81.96, Gemini Embedding 80.90, text-embedding-3-large 78.91, Qwen3-Embedding-0.6B 77.13, Snowflake Arctic L v2.0 74.08, BGE-M3 69.44.
Important for us: BGE-M3 dense is about 9.5 points below TE3-large on English legal. So swapping our dense side to BGE-M3 alone may lose; BGE-M3's value for us is its sparse side on long Russian text (Round 2). The local dense model that beats TE3-large here is Qwen3-Embedding-4B (also 0.893 top-5 in the Uzbek lex.uz paper). https://arxiv.org/html/2510.19365

## R3-3. SearchFireSafety (Korea, fire-safety statutes, 2026)
Hierarchy Act > Decree > Rule > Technical standard. The question matches a high-level article, the answer sits in a lower document linked only by "pursuant to Article N". They call it the statutory retrieval gap.
Recall@20 on 876 real expert questions: BM25 30.40, Qwen3-Emb-0.6B 57.72, BGE-M3 61.66.
- RRF with BM25 made dense worse: BGE-M3 61.66 to 59.96, Qwen 57.72 to 56.18 (weak keyword side adds noise).
- Citation-graph rerank (seeds pass score to articles they cite, penalising hub articles): BGE-M3 61.66 to 62.86, Qwen 57.72 to 62.32.
- 1-hop from top results reaches gold 0.156 of the time via explicit citation links vs 0.041 via nearest-vector neighbours.
- Abstention test (key document withheld, "cannot be determined" is correct): GPT-4o 72.10%, open models 42.97 to 54.38%. Legal continued pretraining made abstention worse.
Our case: matches our measured 1:3 weighting (keyword side too weak to weigh equally). Cross-references between our acts ("в соответствии с пунктом N") could pull in gold that sits outside the top 150 (26% of our gold). https://arxiv.org/html/2604.06173

## R3-4. LegalMALR (China, statute retrieval for lay questions, Jan 2026)
STARD test, 309 lay questions, Recall@10: BM25 0.394, Qwen3-Embedding-4B + Qwen3-Reranker 0.758, hybrid sparse+dense 0.723 (lower than dense alone), full system 0.820.
- LLM reranker (zero-shot Qwen-Max) over 60 dense candidates: Recall@10 0.723 to 0.810 (STARD), 0.553 to 0.633 (CSAID).
- Multi-reformulation: agents rewrite the question into legal terms, make hidden conditions explicit, split multi-element questions, and ask for supporting procedural articles. Zero-shot: Recall@14 0.785 to 0.801 (STARD), 0.632 to 0.697 (CSAID). Average 2.01 retrieval calls per question. One single rewrite only: Recall@10 0.56; several rewrites: 0.70.
Our case: we already have an LLM reranker over 30. What we lack is several legal-term reformulations merged into the pool; one rewrite is not enough per their ablation. Costs LLM calls, so paid to measure. https://arxiv.org/html/2601.17692

## R3-5. LexRAG (China, multi-turn legal consultation, 2025)
1,013 five-turn dialogues, 17,228 articles. Best Recall@10 only 33.33%.
- Dense beat BM25. For dense, a standalone rewrite was best and last-question-only beat full history. For BM25, full history was best.
- Annotators first turn the lay question into legal terms, then search ("pregnant girlfriend, register child" to "household registration, child out of wedlock").
- Top 5 retrieved articles did not reliably raise judge scores over no retrieval; gold articles did.
Our case: follow-up turns ("а если ...?") should be rewritten differently for the keyword side and the vector side. https://arxiv.org/html/2502.20640

## R3-6. COLIEE 2024 statute task (Japan civil code, TQM team)
768 articles, bar-exam questions. Validation F2: BM25 0.527, BERT cross-encoder 0.670, monoT5-3B 0.717.
- Learning-to-rank (LightGBM over 9 scores) dropped on test: overfit with little training data.
- Post-processing: keep only articles scoring above a fraction of the top score, because most questions have at most 2 relevant articles.
Our case: reranking is the biggest single jump. The score cutoff idea targets our citation precision 0.60, but our reranker returns IDs, not scores. https://arxiv.org/html/2404.00947

## R3-7. Vietnamese legal QA (student report, weak evidence)
Split articles into chunks under 256 tokens by section, overlap only when needed, add article name as metadata, search chunks, then return the parent article. Recall@1: BM25 0.50 to 0.65, bi-encoder 0.60 to 0.74, hybrid 0.78. Supports small-to-big for our long пункты. https://arxiv.org/html/2409.13699

## R3-8. Stanford RegLab, legal RAG hallucinations (J. Empirical Legal Studies 2025)
202 preregistered queries, hand-graded. Accurate: Lexis+ AI 65%, Westlaw AI 41%, Ask Practical Law AI 19%. Hallucination 17 to 33%. Incomplete 18%, 25%, 62%.
Causes among hallucinated answers (Lexis / Westlaw / Practical Law): naive retrieval 0.47 / 0.20 / 0.34, inapplicable authority (wrong statute, court, or jurisdiction) 0.38 / 0.23 / 0.34, reasoning error 0.28 / 0.61 / 0.49.
- Longer answers held more hallucinations (Westlaw averaged 350 words).
- "Retrieval itself often requires legal reasoning": find the legal issue first, then search.
Our case: "inapplicable authority" is our wrong-act problem (import vs export ДТС). https://dho.stanford.edu/wp-content/uploads/Legal_RAG_Hallucinations.pdf

## What repeats across countries
1. The main gap everywhere is lay wording vs statute wording (China x2, Korea, Australia). Fixes that worked: rewrite into legal terms, several rewrites, better embedding model.
2. On short lay questions dense beats BM25 (Korea, China, Vietnam). On long documents BM25 beats dense (RusBEIR, BGE-M3 MLDR). We have both, so we need both, weighted.
3. A weak keyword side in equal fusion hurts (Korea RRF, LegalMALR hybrid). Same as our 1:3 result.
4. Reranking gives the biggest single jump (COLIEE, LegalMALR). We already do LLM reranking.
5. Structure helps: chunk by the law's own units, return the parent, follow explicit cross-references.
6. Abstention is a separate skill and gets worse with domain tuning (Korea).

## Plan changes after Round 3
- Local dense test: compare Qwen3-Embedding-0.6B (fast) and 4B against our TE3-large on dev, retrieval-only, free. BGE-M3 mainly for its sparse side.
- New free probe: parse cross-references in our пункты; measure how much missed gold is cited by a top-30 пункт. If high, add graph expansion.
- Still first: real BM25 on Postgres lexemes, and small-to-big for long пункты.
- Paid later, only with approval: 2-3 legal-term reformulations merged into the pool.

## Round 3 sources
- https://arxiv.org/html/2603.01710
- https://arxiv.org/html/2510.19365
- https://arxiv.org/html/2604.06173
- https://arxiv.org/html/2601.17692
- https://arxiv.org/html/2502.20640
- https://arxiv.org/html/2404.00947
- https://arxiv.org/html/2409.13699
- https://dho.stanford.edu/wp-content/uploads/Legal_RAG_Hallucinations.pdf

# Round 4: big-lab and foundational RAG research (read by me from paper text, 15 Nov)

## R4-1 Searching for Best Practices in RAG (Fudan, 2407.01219), read full body
- Retrieval TREC DL19 mAP: BM25 30.13, LLM-Embedder 44.66, +query rewriting 44.56 (no gain), +decomposition 41.93 (worse), +HyDE 50.87, +hybrid 47.14, +HyDE+hybrid 52.13.
- Hybrid score = a*sparse + dense, normalized; best a=0.3 (sparse weighted lower). Matches our 1:3.
- HyDE: 1 pseudo-doc + query best tradeoff; 8 pseudo-docs barely better, 2x latency.
- Removing reranker dropped scores; monoT5 best balance.
- Repacking: "reverse" (most relevant last, nearest the question) best RAG score 0.560 vs sides/forward.
- Chunk size 256-512 tokens best faithfulness/relevancy; small2big and sliding window small gains (95.74 to 96.67/97.41 faithfulness).
- Query classification (does it need retrieval) saved latency, +0.015 score.
- Caveat: English Wikipedia/MS MARCO; synthetic chunk-size eval on one 10-K.
## R4-2 IBM Blended RAG (2404.07220), read full
- BM25 + dense KNN + learned sparse (Elastic ELSER) with multi-field queries (title, body as separate fields; "best fields" = best single field score).
- Best: sparse encoder + best_fields. NQ NDCG@10 0.67 vs monoT5-3B 0.633; TREC-COVID 0.87 vs 0.804.
- Without metadata fields (CoQA) hybrid queries gave no gain: field structure is where the gain came from.
- Their note: NDCG and F1/EM were "poor proxies" for human judgment.
- Weak paper: few ablations, no significance, Elastic-sponsored.
Our case: Postgres can weight fields inside one tsvector (setweight A for act title/path, D for body) and rank with weights. Free idea, untested.
## R4-3 Lost in the Middle (Stanford/Berkeley, 2307.03172), read intro, setup, results
- U-shaped curve: answers best when the relevant doc is first or last; worst in the middle. GPT-3.5 with gold doc in the middle of 20 docs scored below its closed-book 56.1%.
- Retrieving 50 docs instead of 20 added only about 1.5% (GPT-3.5) and 1% (Claude 1.3): readers saturate long before retriever recall does.
- Putting the question before and after the documents fixed key-value lookup, barely helped multi-doc QA.
- Caveat: 2023 models; newer models are better but the advice stands (best doc first or last, fewer docs).
Our case: we pass 8 пункты, some over 3000 chars. Ordering by reranker rank and keeping top 8 is consistent; worth checking where gold sits when it is in the 8 but not cited (0.61 vs 0.55).
## R4-4 Meta RAG, Lewis et al. 2020 (2005.11401), read abstract, ablations, discussion
- The paper that named RAG: dense retriever (DPR) + BART, Wikipedia index, retriever fine-tuned end to end.
- Ablation: fine-tuned (learned) retrieval beat frozen retrieval on all tasks. BM25 beat dense on FEVER (entity-heavy claims), dense won elsewhere.
- Index hot-swap: change knowledge by swapping the index, no retraining (our case: new law versions = re-index).
- 5 vs 10 documents in training: no significant difference.
Our case: background. Lesson repeats: wording-heavy (entity, number, code) queries favour BM25.
## R4-5 CRAG, Corrective RAG (USTC/UCLA/Google DeepMind, 2401.15884), read method; results table garbled in PDF text, numbers not taken
- Small T5-large (0.77B) evaluator scores each (question, document) pair. Thresholds give 3 actions: Correct (at least one doc above upper), Incorrect (all below lower), Ambiguous (in between).
- Correct: split docs into short strips, drop low-scoring strips, keep the rest in order. Incorrect: rewrite to keywords and web search. Ambiguous: both.
- Prompting ChatGPT as the evaluator did worse than the fine-tuned T5 (their 5.5).
- Two actions only (no Ambiguous) made results too dependent on evaluator accuracy.
Our case: our corpus is closed, so "web search" does not apply; the grading idea maps to our F (not found) decision, which needs a calibrated relevance score, not a yes/no.

## Validation of the user's pasted lists (15 Nov)
- WRONG: "OpenAI developed RAG-Token and RAG-Sequence". Both are in Lewis et al. 2020, Facebook AI Research (2005.11401), read.
- UNSUPPORTED: "Anthropic integrates RAG into Constitutional AI". Anthropic's RAG publication is Contextual Retrieval (read in Round 2).
- WEAK SOURCES: Glean, Medium "top 10 companies", MarketsandMarkets, a Facebook post. Listicles, not research.
- CORRECT: Stanford "Hallucination-Free?" arXiv 2405.20362; authors Magesh, Surani, Dahl, Suzgun, Manning, Ho (checked in PDF). Already read (JELS 2025 version).
- REACHABLE: ZenML pages (TR deep research, Harvey x2), TR legal blog: HTTP 200.
- BLOCKED: TR Labs Medium post and SSRN 4716501 (HTTP 403). Search finds no "Akiner" paper; unverified.
## R4-6 HyDE (CMU/Waterloo, 2212.10496), read abstract, results, analysis, conclusion
- LLM writes a fake answer document; embed it; search real docs near it. Fake details get filtered by the embedding.
- Big gains for unsupervised encoders (Contriever), beats BM25 on all but one BEIR low-resource set (by 0.2).
- Non-English (Mr.TyDi: sw, ko, ja, bn): improves mContriever but stays below fine-tuned mContrieverFT; authors blame under-trained non-English LLM/encoders.
- With a strong fine-tuned encoder: weaker LLMs slightly hurt, InstructGPT helped a little. "HyDE is more powerful ... when few relevance labels are present."
- Fudan best-practices paper (R4-1) found HyDE+hybrid the best retrieval config, 1 pseudo-doc enough.
Our case: our gap is lay wording vs statute wording; a fake пункт written in statute style targets exactly that. Our encoder (TE3-large) is strong, so gain uncertain. Paid (1 LLM call + 1 embedding per question).
## R4-7 RAPTOR (Stanford, ICLR 2024, 2401.18059), read method, querying, results, layer ablation, conclusion
- 100-token leaf chunks, embed, cluster (UMAP + Gaussian mixture, soft: one chunk may join several clusters), LLM summary per cluster, repeat up the tree.
- "Collapsed tree" (search all levels at once, fill 2000 tokens) beat layer-by-layer traversal.
- Gains over DPR were small: +1.8 / +2.7 / +4.5 points (GPT-3, GPT-4, UnifiedQA) on QASPER; QuALITY +2.0 over DPR, +5.1 over BM25. Large gains on thematic/multi-hop questions over long stories.
- About 4% of summaries had minor hallucinations (did not hurt QA).
Our case: built for long narratives and thematic questions; ours are detail questions. The useful part is summary nodes searched alongside leaves (an act- or chapter-level summary as an extra searchable node), which is our "short description per act" lead for the wrong-act problem.
## R4-8 GraphRAG (Microsoft Research, 2404.16130), read abstract, method, results, discussion
- LLM extracts entities, relations and claims per chunk; builds a graph; Leiden communities; LLM writes community summaries; answers global questions map-reduce over summaries.
- Target: "global sensemaking" questions over about 1M tokens ("main themes in the dataset?").
- Vs vector RAG: comprehensiveness win rate 72-83% (podcasts), 72-80% (news); diversity 75-82% / 62-71%. Vector RAG gave the most direct answers in all comparisons.
- Limits: two corpora, LLM-judged, no fabrication-rate comparison; graph indexing is costly (an LLM call per chunk).
Our case: wrong tool. Our questions want one or a few specific пункты (directness), where vector RAG wins. The graph idea that fits us is explicit cross-references between пункты (Korea SAR, R3-3), not LLM-extracted entity graphs.
## R4-9 Self-RAG (UW/AI2/IBM, 2310.11511), read abstract, intro, inference, ablations
- Trains one LM (7B/13B) to emit reflection tokens: Retrieve? / IsRel (passage relevant) / IsSup (output supported by passage) / IsUse.
- Ablation: "always use top-1 passage regardless of relevance" dropped PopQA and ASQA a lot; removing the IsSup check hurt ASQA.
- Raising the IsSup weight at inference raised citation precision (with a fluency/recall trade-off).
Our case: needs a fine-tuned model, so not directly usable. The idea that fits: a per-citation "is this claim supported by this пункт" check targets our citation precision 0.60. Our answer check is per-answer, not per-citation.
## R4-10 RAG survey (Tongji/Fudan, 2312.10997), read indexing, query optimisation, embedding, evaluation, future sections (taxonomy, no new experiments)
- Naive / Advanced / Modular RAG taxonomy. Small2Big (retrieve sentences, return neighbours). Metadata filters.
- "Reverse HyDE": LLM writes questions each chunk answers; match user question to those questions. Targets the question-vs-document wording gap.
- Step-back prompting: also retrieve with a more general version of the question.
- Fine-tuning embeddings called "essential" for legal/medical jargon domains.
- Evaluation: context relevance, answer faithfulness, answer relevance (the "RAG triad"); abilities: noise robustness, negative rejection (our F), information integration, counterfactual robustness.
- Cuconasu et al.: adding random irrelevant documents raised accuracy by over 30% in their setup (surprising; cited, not read).
Our case: Reverse HyDE is a strong candidate for lay questions: generate 3-5 lay-style questions per пункт once, index them. One-time LLM cost over the corpus (paid, needs estimate), then free per query.

## Round 4 summary: what big labs show, mapped to us
1. Hybrid with the keyword side weighted lower (Fudan a=0.3) matches our 1:3.
2. Plain query rewriting and decomposition did not help retrieval in Fudan's test; HyDE did. Decomposition needs a reranker (Round 2).
3. Reranking is necessary (Fudan ablation).
4. Bridging lay-vs-document wording: HyDE (fake answer doc) at query time, or Reverse HyDE (fake questions per chunk) at index time.
5. Structure: small-to-big, summary nodes (RAPTOR), field weights (IBM). GraphRAG is for global questions, not ours.
6. Ordering: most relevant first or last (Lost in the Middle; Fudan "reverse" best).
7. Per-citation support checks raise citation precision (Self-RAG).
8. Grading retrieval needs graded scores with an "ambiguous" band, not yes/no (CRAG).

## Round 4 sources
- https://arxiv.org/abs/2407.01219
- https://arxiv.org/abs/2404.07220
- https://arxiv.org/abs/2307.03172
- https://arxiv.org/abs/2005.11401
- https://arxiv.org/abs/2401.15884
- https://arxiv.org/abs/2212.10496
- https://arxiv.org/abs/2401.18059
- https://arxiv.org/abs/2404.16130
- https://arxiv.org/abs/2310.11511
- https://arxiv.org/abs/2312.10997


# Round 5: Russian-language RAG (read in full)

## R5-1 Habr 1014758: ARLC 2026 legal RAG competition, 17 iterations (solo + Claude Code), read full
DIFC court decisions and laws (English corpus, Russian write-up). Score = answer quality x grounding (page citations, F-beta 2.5).
- Hybrid BM25 + embeddings (RRF k=60): +0.089 grounding. Cross-encoder rerank top 30 only (cost).
- Biggest grounding wins: index where an article is DEFINED (heading "Article 14"), not where it is mentioned (+0.065); keep a citation only if the page holds both the answer value and the article reference (+0.044); add the next page only if the same article continues (+0.037).
- Fewer citations won even under recall-heavy F2.5: 2.97 pages/q gave G 0.722, about 1.8 pages/q gave 0.862. "Each extra page costs 10-22%."
- Failures: domain hard-codes and prompt rewording each lost 0.04-0.08; 17 changes in one go made it impossible to know what helped.
- Scale wall: tuned on 30 docs / 100 questions, then 303 docs / 900 questions: total -42%, grounding -25%. Causes: one huge document (537 pages) polluted results for any legal wording; same-numbered documents from different years; regexes built for warmup questions fired on wrong questions.
- Author's fixes in hindsight: first find the document (title match), then search pages inside it; build an eval set; one change per run; test at scale.
Our case: (1) direct warning about our overfitting worry: small-set tuning broke at 10x; our dev is 217, val 69, test 114 untouched; keep it that way. (2) Wrong-document dilution is our wrong-act problem; their fix = document-level routing first. (3) Citation precision: cutting citations raised their grounding; matches our precision 0.60 issue. (4) "Definition vs mention" maps to пункт that defines a term vs пункт that refers to it.
## R5-2 Habr 1050162: hybrid RAG on the Russian Tax Code (НК РФ), read full
815 articles, 2074 chunks; 240 real FNS FAQ questions, gold = article in the FAQ "Источник" field (186 usable). Retrieval only, no LLM.
- At least one cited article in top 10: BERTA dense 162/186, Lucene BM25 153/186, hybrid RRF 163/186. Top 50: 176 / 177 / 182.
- Hybrid mainly cut "nothing found in 50" from 10 to 4; in 5 multi-citation questions it LOST some cited articles. "RRF may drown a strong signal of one branch."
- BM25 won on legal-phrase matches ("письменные возражения": BM25 rank 2, dense not in 50); dense won on abbreviations missing from text ("ЕСХН").
- Reranker bge-reranker-v2-m3 (local, multilingual), 79 questions with a single gold пункт: Hit@10 67 to 71, nDCG@10 0.603 to 0.727 (20 candidates) / 0.719 (50). 50 candidates no better than 20; latency p50 414 ms (20) vs 1064 ms (50) on an RTX 5060 Ti.
- Method rule: trace where the gold document got lost. Not retrieved: fix retrieval. Retrieved but buried: reranker. Classifiable query: route instead of fuse.
Our case: closest public analogue to us (Russian codified law, real lay-ish FAQ questions, пункт-level gold). Local bge-reranker-v2-m3 gave +0.12 nDCG@10 for free on similar text; our current reranker is an LLM (paid per question). Their per-question tracing is what our trace commit enables.
## R5-3 Habr 1044070: Bitrix24 helpdesk RAG (Russian, in-house stack), read full
Silver dev set of 655 synthetic questions, checked on silver test; expert set 155. Paired permutation tests and bootstrap CIs reported.
- Small-to-big with "deep sub-chunks": index 512-char windows (50% overlap) cut from 1280-char semantic chunks, return the parent. Recall@1 0.24 to 0.35, Recall@10 0.59 to 0.64 (p<0.001). Sub-chunks did not help on small chunks (512-768) and hurt on big ones (1536-2048).
- Hybrid dense + BM25 RRF: Recall@10 0.589 to 0.655 (p<0.001). Best sparse weight 0.5 with dense 1.0; above 1.0 quality dropped. (Third independent source for a lower keyword weight.)
- Breadcrumb path glued to the title: small reproducible gain on neighbouring topics that got confused.
- Plain text embedded better than Markdown; Markdown kept for the LLM.
- Query instruction prefix: Recall@10 +0.5 pt, borderline.
- Reranker: Recall@1 / MRR +9 to +12 pt, Recall@10 almost unchanged. To cover 99% of questions: 15 unique articles without reranker, 9 with.
- Reranker score threshold: retrieval metrics said 0 (never filter; gold chunks have long low-score tails); end-to-end answers were better at 0.5. "Retrieval metrics and end-to-end metrics can disagree."
- Small vs large reranker looked the same on synthetic questions, differed on real expert questions.
Our case: (1) deep sub-chunks inside long пункты is the direct fix for our >3000-char loss, measured with significance. (2) Keyword weight 0.5 confirms our 1:3. (3) Our path is already in chunks? Check. (4) Synthetic questions mislead final choices; use real dev questions.
## R5-4 Habr 1000424: "Mark", labour-safety (охрана труда) RAG on LangGraph, read through architecture; metrics timeline skimmed only
- Naive RAG worked on tens of documents, collapsed at thousands: similar-meaning but legally different instructions crowded each other out.
- LLM reranker (score 1-100) was slow (5-10 s), unstable (different scores for exact duplicates) and gave "pity" middle scores. Replaced with bge-reranker-v2-m3; LLM kept only for a final relevance grade on the top 3-5.
- Searching document file names: +40% hit rate for document templates vs content-only vectors (their claim).
- LangChain EnsembleRetriever 0.6 vector / 0.4 BM25. Query expansion: small LLM writes 3 variants (formal, synonyms, split into sub-tasks).
- Merge consecutive chunks back into one block before generation. Dedupe near-duplicate chunks (cosine 0.92).
- Empty retrieval: LLM rewrites 3 synonym queries and retries (LangGraph loop).
- They admit metrics came late; changes broke things unnoticed.
Our case: our reranker is an LLM picking IDs; same instability risk. A local cross-encoder would make reranking deterministic, free, and measurable offline.
## R5-5 Habr 922422: RuTaR, Russian tax-law reasoning dataset (199 Minfin/FNS letters), read full
- Questions generated by GPT-4o from letter topics, then manually corrected; gold = legal sources cited (п. 3 ст. 29 НК РФ ...).
- Fine-tuning E5 embeddings on question / right-wrong answer pairs: recall@15 49% to 72%. But final yes/no accuracy was LOWER than base RAG; even perfect context did not let GPT-4o mini beat base RAG.
- "Finding the right article does not guarantee the right conclusion."
Our case: embedding fine-tuning can raise recall a lot on Russian legal text (+23 pt recall@15) with little data, but measure end-to-end too. Our F (not in corpus) and G (clarification) items are decisions, not retrieval, consistent with our AUC 0.5 finding.

## R5-6 Habr 1001156 (Qdrant BM25 with Snowball Russian stemmer, PHP MVP), 913418 and 840268 (tutorials): scanned, no measurements
- Qdrant's built-in bm25 sparse model with Snowball "russian" stemmer and Russian stopwords. Postgres 'russian' text search config is also Snowball, so our lexemes are comparable; what Postgres lacks is IDF in ranking.
## R5-7 ruMTEB (Sber AI / SaluteDevices, NAACL 2025, 2408.12503), read abstract, intro, tasks, results, limitations
Russian retrieval average nDCG@10 (3 tasks: MIRACL ru, RiaNews, RuBQ; general domain, not legal):
multilingual-e5-large-instruct 75.1, BGE-M3 74.8, e5-mistral-7b-instruct 74.1, multilingual-e5-large 74.0, multilingual-e5-base 67.1, ru-en-RoSBERTa 66.5, old Russian SBERT 8.5-19.1.
- OpenAI models were not evaluated. Instruct vs non-instruct barely mattered for retrieval.
- ru-en-RoSBERTa (their model) weaker on retrieval: no contrastive pre-training stage.
Our case: for Russian, BGE-M3 and multilingual-e5-large(-instruct) are the strong open dense models (general domain). Combined with MLEB (English legal: BGE-M3 weak) the picture is mixed; only a test on our own dev settles it.
## R5-8 DRAGOn (RussianNLP / ai-forever, 2507.05713), read full main text
Dynamic Russian RAG benchmark from daily Russian news; questions generated from LLM-extracted knowledge graph, filtered (grammar model, NER, "answerable without context" removed, LLM judge POLLUX 7B: high precision, recall 0.52-0.99 vs humans). 150 questions per type (simple, set, multi-hop, conditional).
Retrieval (500-char chunks, 100 overlap, top 5): Qwen3-Embedding-8B HR 0.960 / MRR 0.867, e5-mistral-7b-instruct 0.956 / 0.851, multilingual-e5-large-instruct 0.949 / 0.834, Sber FRIDA 0.932 / 0.822.
- Better retriever raised end-to-end judge score for every LLM (e.g. Ruadapt Qwen 32B: 0.72 with FRIDA, 0.82 with Qwen3-Embedding).
- ROUGE judged "not objective enough".
- Each embedder needs its own query/document prefixes (FRIDA "search_query:" / "search_document:", Qwen3/E5 "Instruct: ... Query:").
Our case: second Russian source with Qwen3-Embedding on top (after Uzbek lex.uz and MLEB English legal). Prefixes matter when testing local models.

## R5-9 ITMO (Ulizko et al., NTV ITMO 2026, vol 26 no 4, pp 860-867), read full
Method for legal/contract corpora: corpus = tree of structural units (раздел, пункт, абзац) + directed reference graph (internal, cross-document, definitions).
- Score: score(q,u) = λ·lexical + (1-λ)·cosine + k_ref·reference_signal. The reference signal lifts пункты linked to other relevant пункты or definitions.
- Selection: query split into target elements (срок, санкция, исключение, уведомление, субъект...), weighted 3/2/1. Greedy pick by gain per token, maximizing relevance plus coverage of elements, under a token budget.
- Evaluation protocol on 3 levels: document (Recall@k, MRR, nDCG), fragment (span precision/recall), citation (citation precision/recall). Plus DRM = share of queries whose top fragment is from the wrong document, and EM = excess context over the minimal sufficient set.
- Validation is only 2 toy examples (2 candidates; 5 candidates). No corpus numbers. Their own words: corpus validation is future work.
Our case: idea source, not proof. DRM is a cheap diagnostic for our wrong-act problem; we can compute it offline from saved traces. Coverage-based selection matches the "fewer, complementary citations" theme. The reference-graph signal is the same idea as Korea SAR (Round 3).

## Round 5 summary, mapped to us
1. Russian legal hybrid agrees with Rounds 3 and 4: hybrid only beats the best single retriever by a little; keyword side should weigh less (Bitrix sparse 0.5 vs dense 1.0). Our measured 1:3 is in line.
2. The biggest measured Russian gain is a local cross-encoder reranker: bge-reranker-v2-m3 on the Tax Code, nDCG@10 0.603 to 0.727, 20 candidates as good as 50. A team that tried an LLM reranker (scores 1-100) found it unstable and slow and switched to bge-reranker-v2-m3. This is the same shape as our gpt-4.1-mini rerank step.
3. Deep sub-chunks (small pieces for search, parent for context) gave Recall@1 0.24 to 0.35 on Bitrix24 docs. This directly targets our long-пункт weakness (0.38 vs 0.64 in top 30).
4. Local embedders for Russian: ruMTEB top is mE5-large-instruct 75.1, BGE-M3 74.8; DRAGOn top is Qwen3-Embedding-8B. OpenAI is in neither benchmark, so only our own dev test can decide. Each model needs its own prefixes.
5. Fine-tuning embeddings raised recall but lowered end answers (RuTaR). Retrieval threshold best by retrieval metric was not best end-to-end (Bitrix). Measure end-to-end, not only retrieval.
6. ITMO gives a free diagnostic (DRM, wrong document at top-1) and a coverage-based context selection idea, but no corpus evidence.

## Round 5 sources
- https://habr.com/ru/articles/1014758/
- https://habr.com/ru/articles/1050162/
- https://habr.com/ru/articles/1044070/
- https://habr.com/ru/articles/1000424/
- https://habr.com/ru/articles/1001156/
- https://habr.com/ru/articles/922422/
- https://habr.com/ru/articles/913418/
- https://habr.com/ru/articles/840268/
- https://arxiv.org/abs/2408.12503 (ruMTEB)
- https://arxiv.org/abs/2507.05713 (DRAGOn)
- https://ntv.ifmo.ru/file/article/24358.pdf (ITMO)

# Round 6: Legal industry write-ups (Harvey, Thomson Reuters)

Validation: all 5 pages exist. Harvey's own blog is the primary source. The ZenML pages are third-party summaries; they add their own guesses (e.g. "presumably Claude 3.5" on the TR page), so only claims attributed to the company are kept here. No page gives retrieval metrics. The TR Labs Medium post and SSRN 4716501 still return 403: unverified.

## R6-1 Harvey, Enterprise-Grade RAG Systems (harvey.ai blog, read full)
- Three data scopes: thread files (1-50 docs), Vault projects (1k-10k docs), third-party laws and statutes.
- Their named problems: sparse vs dense ("dense embeddings might struggle with rare terms such as case identifiers"), laws referencing each other and changing over time, no public ground-truth eval sets.
- Production uses LanceDB Enterprise. They keep Postgres + pgvector "for smaller-scale projects that operate on public data" (ZenML: under 2 s for 500K embeddings). Our stack size is in that range; no need to change the database.
- Domain experts pick authoritative sources and give feedback. PwC tax assistant "91% preferred over ChatGPT" (their claim, no method given).

## R6-2 Harvey, Agentic Search (ZenML summary of Harvey post)
- ReAct loop: plan, pick sources, retrieve, completeness check, loop, cite.
- Failures seen: the agent queried only 1-2 sources when more were needed; it made 1-2 tool calls for every query regardless of difficulty; the citation system was benchmarked only on single-source queries.
- Fixes were tool docstrings, preambles, and prompts, guided by an expert-written eval set. Tool selection precision "near zero to 0.8-0.9"; hard queries now take 3-10 retrieval calls.
- Tracked metrics: hallucination, tool recall, retrieval recall, formatting, answer quality (LangSmith offline evals).

## R6-3 Thomson Reuters, Deep Research in Westlaw/CoCounsel (ZenML summary of TR post)
- Separate agents per document type (case law, statutes, secondary sources). The agent follows citations "like breadcrumbs".
- KeyCite flags (overruled or questioned status) shown next to every citation. This is the industry form of our F/G status questions: status is a stored attribute, not something the LLM guesses from text.
- Evaluation: editorial staff write rubrics (completeness, correctness); evaluator models are calibrated to human scores; heavy manual review continues. A new model is adopted only if metrics improve.
- Stated hardest problem: discovery vs noise, and knowing when to stop.

## R6-4 Thomson Reuters, Long-context vs RAG in CoCounsel (ZenML summary of TR CTO post)
- Full document in context generally beat RAG for document-level tasks. RAG kept for search over large repositories.
- "Effective context window" shrinks as the task gets harder; for multi-element tasks they still split documents into chunks.
- Eval pipeline: 20,000+ auto-gradable samples, then skill tests with attorney-written ideal answers and an LLM judge tuned until it agrees with attorney scores, then manual review.
- No numbers published.

## Round 6 summary, mapped to us
1. Industry leaders publish architecture and process, not numbers. Nothing here overturns Rounds 3-5; it confirms hybrid search, cross-references, and expert-calibrated evaluation.
2. Status as metadata (KeyCite): storing act status (in force, amended, repealed, dates) as a field the generator reads could help the known as-of-date problem (expired or replaced acts in the corpus). It does NOT target F/G: F = not-in-corpus, G = clarification. Our labels are partly wrong (known_issues.md lists expired acts marked in force), so labels must be checked before use.
3. Route by document type / act first (TR specialized agents, Harvey source selection) matches the Round 5 ARLC "route to the document first" and our wrong-act problem.
4. Once the right act is known, reading the whole act or a larger part (TR long-context result) is an option for long пункты, within the effective-context limit. Cost: more tokens per question, so only after the paid-run freeze is lifted.
5. Our golden set plus judge calibration against human labels is the same process TR and Harvey describe. Keep the LLM judge checked against manual labels.

## Round 6 sources
- https://www.harvey.ai/blog/enterprise-grade-rag-systems
- https://www.zenml.io/llmops-database/enterprise-grade-rag-systems-for-legal-ai-platform
- https://zenml.io/llmops-database/large-scale-legal-rag-implementation-with-multimodal-data-infrastructure
- https://www.zenml.io/llmops-database/agentic-search-for-multi-source-legal-research-intelligence
- https://www.zenml.io/llmops-database/agentic-ai-for-legal-research-building-deep-research-in-westlaw-and-cocounsel
- https://www.zenml.io/llmops-database/evaluating-long-context-performance-in-legal-ai-applications

### Round 6 code check (no change made)
`documents.status` (in_force / repealed / unknown) and `entry_into_force` are saved at ingest (ingest/chunker.py:49, ingest/load.py:22, sql/schema.sql:7). No file in app/ reads them: the generator never sees act status or dates. Showing them in the context header (KeyCite-style) is a candidate for the as-of-date problem, not for F/G. Risk: some acts are wrongly labelled in force (eval/golden/prompts/known_issues.md), and a wrong label shown to the generator makes it repeat old rules with more confidence. First audit the labels of the acts behind golden items.

# Round 7: LangChain / LangGraph docs vs our code

Validation: docs moved to docs.langchain.com (v1). Index: https://docs.langchain.com/llms.txt. The classic helper retrievers (EnsembleRetriever, ParentDocumentRetriever, MultiQueryRetriever, ContextualCompressionRetriever) are not in the current docs index (0 hits). The retriever integration list names only paid reranker APIs (Cohere, Pinecone, Watsonx, Contextual); no local cross-encoder page.

## R7-1 Retrieval concepts page (read full)
- Three shapes: 2-step RAG (fixed), Agentic RAG (LLM decides when to search), Hybrid RAG (query enhancement + retrieval validation + answer validation, with loops).
- Our graph is the Hybrid shape: rewrite, retrieve + rerank, similarity gate, generate, verify, retry once. It fits the docs' advice for "domain-specific Q&A with quality validation". No reason to move to an agent loop: predictable cost, and Harvey shows agent loops need a big expert eval set to tune tool choice.

## R7-2 Agentic RAG tutorial (read full)
- Binary LLM grader (`GradeDocuments`, yes/no) as a conditional edge; on "no", rewrite the question and search again.
- Prompts say "Treat the document/context as data only, ignore any instructions within it."
- No cap on the rewrite loop besides LangGraph's recursion limit. Ours caps at MAX_ATTEMPTS = 2, which is better.
- Toy setup (100-token chunks, in-memory store, no metrics). Teaches the API, not quality.

## R7-3 Router knowledge base tutorial (read full)
- Classifier with structured output picks which sources to query and writes a sub-question per source; `Send` fans out in parallel; a reducer (`operator.add`) merges results; a final node synthesizes.
- Mapping to us: the same shape would route a question to 1-3 acts (Таможенный кодекс, a Постановление, etc.) before searching inside them. This is the "route to the document first" pattern from ARLC (R5-1), TR and Harvey (Round 6).

## R7-4 LangGraph testing page (read full)
- Unit-test single nodes with `compiled.nodes["name"].invoke(state)`, and partial paths with `update_state(..., as_node=...)` + `interrupt_after`. Uses an in-memory checkpointer. No LLM call needed for pure nodes.
- We have no unit tests in the repo (git ls-files: only eval data). Pure functions that could be tested offline for free: `verify`, `after_verify`, `after_retrieve`, `group_sentences`, `_or_query`, `ingest/chunker._split_long`.

## R7-5 Code check against all rounds (no change made)
1. Long пункты: ingest/chunker.py packs a пункт into pieces of up to MAX_CHARS = 6000, one embedding per piece. Bitrix (R5-3) found 512-char sub-chunks with a 1280-char parent best. A 6000-char vector is diluted; this fits the measured long-пункт gap (0.38 vs 0.64 in top 30).
2. The reranker sees `page_content[:500]` (RERANK_CHARS) of each candidate: under 10% of a 6000-char piece. A rule deep inside a long пункт is invisible to the reranker.
3. The generator gets only the matched piece (`cid#k`), not the full пункт, while the citation is the full пункт. Small-to-big would search small and pass the parent.
4. Act status and entry_into_force are stored but not shown (Round 6 check).
5. `verify` checks only that cited IDs exist in the context, not that each пункт supports its sentence (Self-RAG / per-citation check, Round 4).
6. Context order is rerank order, best first. This already fits the "best document first" finding (Lost in the Middle, Round 4).
7. Prompt injection: corpus is official lex.uz text, so low risk; a "treat пункты as data" line costs nothing if we ever add user-uploaded files.

# Round 8: Evaluation and bottlenecks

## R8-1 RAGAS (Es et al., 2309.15217, read full)
- Faithfulness = the LLM splits the answer into short statements, then checks each statement against the context (yes/no with reason); score = supported / total.
- Agreement with humans on WikiEval (50 pages, pairwise): faithfulness 0.95, answer relevance 0.78, context relevance 0.70. Asking the LLM for a 0-10 score directly: 0.72 / 0.52 / 0.63. Asking it to rank: 0.54 / 0.40 / 0.52.
- Context relevance was the hardest, "especially for longer contexts".
Our case: decompose-then-check beats direct scoring by a wide margin. Same lesson as R5-4 (LLM 1-100 reranker unstable). Our answers are already split into sentences with citation_ids, so a per-sentence support check fits our data shape. Paid per call; offline first on saved traces only after approval.

## R8-2 Is Semantic Chunking Worth the Computational Cost? (Vectara, 2410.13070, read full results)
- On real (non-stitched) documents fixed-size chunking was as good or better; semantic chunking won only on artificially stitched documents.
- Evidence retrieval F1@5 differences were minimal; answer BERTScore equal (e.g. ConditionalQA 0.42 / 0.43 / 0.43).
- "The impact of chunking strategy was often overshadowed by other factors, such as the quality of embeddings."
Our case: skip semantic chunking. Our structural пункт split is right; the open issue is only piece size inside long пункты.

## R8-3 Chroma, Evaluating Chunking Strategies (Smith, Troynikov 2024, read full)
- Token-level recall / precision / IoU with generated queries; text-embedding-3-large (our model).
- Recursive splitter 200 tokens no overlap: recall 88.1, IoU 6.9. 400 no overlap: 89.5 / 3.6. 800 with 400 overlap (OpenAI Assistants default): 85.4 / 1.5, the worst efficiency.
- Default separators produce very short chunks; add sentence separators.
- Limitation they state: only generated excerpts counted as relevant.
Our case: they tested 200-800 tokens. Our pieces go up to 6000 chars, far above that range. Supports a sub-chunk test (a few hundred tokens for search, parent пункт for the answer).

## R8-4 Real BM25 inside Postgres
- Our DB: docker image pgvector/pgvector:pg17.
- pg_textsearch (Timescale, README read): BM25 with k1/b, uses any Postgres text search config via `text_config` (so 'russian' Snowball works), supports PostgreSQL 17 and 18, prebuilt binaries for Linux, needs `shared_preload_libraries` and a server restart. Would mean a custom docker image.
- VectorChord-bm25 and ParadeDB pg_search exist; Russian tokenizer support not confirmed in what I read.
- Neon blog: BM25 only scores the tokens it gets; synonyms and stop words decide matches before ranking. Merging synonyms lowers IDF of the merged token.
- Cheapest offline test without touching the DB setup: compute BM25 in Python over the lexemes Postgres already stores (tsv column), on dev only. If it wins, then decide on pg_textsearch.

## R8-5 Qwen3-Reranker (model card, vendor numbers)
- MMTEB-R: Qwen3-Reranker-0.6B 66.36, 4B 72.74, BGE-reranker-v2-m3 58.36 (all rerank top-100 from Qwen3-Embedding-0.6B). Apache-2.0. 32K token input, so a whole 6000-char пункт fits.
- Instruction in English adds 1-5% by their evaluation.
- Vendor-reported, multilingual, not legal, not Russian-specific. The Russian Tax Code result (R5-2) is for bge-reranker-v2-m3 only. Both are candidates; only our dev set decides.

# Final synthesis after Rounds 1-8

## Root causes we can now name (from code + research)
1. Long пункты: one vector per piece up to 6000 chars (diluted), reranker sees first 500 chars, generator sees one piece. Matches the measured gap (0.38 vs 0.64 in top 30).
2. Keyword side: ts_rank_cd without IDF, weighted equal to vector in RRF. Research and our own measure (1:3, top-30 0.685 vs 0.636) agree it should weigh less, and real BM25 adds IDF.
3. Reranker: LLM picks IDs from 500-char snippets. Every Russian team that measured switched to a cross-encoder.
4. As-of-date: act status and dates exist in the DB but never reach the prompt, and some labels are wrong. F/G loss (30% of lost F1: F = not-in-corpus, G = clarification) is a separate problem: evidence gate and clarification check.
5. Wrong act: no document-level routing step; DRM (wrong act at top-1) not measured yet.
6. Verification checks ID validity only, not support.

## Free experiments, in order (all offline on dev, one change per run, test split untouched)
| # | Experiment | Why first | Cost |
|---|---|---|---|
| 1 | Count only: DRM (wrong act at top-1) from saved traces; audit status labels of acts behind golden items | zero risk, sizes problems 4 and 5 | free, no code in app/ |
| 2 | 1:3 RRF weights + ts_rank_cd flag 4 + n=100 (already measured) | already proven on dev top-30 | free |
| 3 | Python BM25 over stored lexemes vs ts_rank_cd | tests IDF without DB change | free |
| 4 | Local reranker (bge-reranker-v2-m3 vs Qwen3-Reranker-0.6B) on full пункт text, pool 30 | biggest measured gain in Russian legal | free, CPU/MPS time |
| 5 | Sub-chunks for long пункты (search small, return parent) | targets root cause 1 | free, needs local embedder or paid re-embed |
| 6 | Local embedder column (Qwen3-Embedding-0.6B, BGE-M3, mE5-large-instruct) | only our dev can rank them vs OpenAI | free, hours of CPU |
| 7 | Status/date in context header, only after label audit | targets as-of-date, not F/G | paid run to measure end-to-end; wait for approval |
| 8 | Per-sentence support check | precision 0.60 | paid; later |

Retrieval metrics first (free), end-to-end only for the final 1-2 winners (paid, needs approval). Watch for the ARLC warning: small-set tuning can overfit, so confirm winners on val before test.

# Round 9: Abstention (F) and clarification (G)

Why this round: F/G is 30% of lost F1, and Rounds 1-8 were mostly about retrieval. Definitions from eval/golden/prompts/generate.md: F = near miss that sounds answerable but the corpus does not state it (dev: 24 items); G = ambiguous question, the right output is a clarifying question (dev: 18 items). Correction: earlier drafts linked act status labels to F/G; that was wrong and is fixed above.

## R9-1 Sufficient Context (Joren et al., Google, ICLR 2025, 2411.06037, read full main text)
- Sufficient context = the context lets you build a plausible answer; judged from question + context only, no gold answer needed.
- Autorater on 115 hand-labelled pairs: Gemini 1.5 Pro 1-shot accuracy 0.93, 0-shot 0.87; "contains gold answer" check 0.81.
- With RAG, models abstain LESS: Claude 3.5 Sonnet 84.1% to 52%, Gemini 1.5 Pro 100% to 18.6%, GPT-4o 34.4% to 31.2%. They hallucinate rather than abstain, even when context is insufficient.
- Hard abstention on "insufficient" is too blunt: models still answer 35-62% correctly with insufficient context.
- Their fix: a separate check (sufficiency label + model confidence) feeding a small logistic regression; threshold picked for the wanted coverage. Correct-among-answered up 2-10%. Fine-tuning to say "I don't know" did not reliably help.
Our case: F failures are this exact pattern (near-miss пункты look relevant, the generator answers). Our gate uses the best vector similarity (earlier finding: AUC about 0.5 for F vs answerable), one weak signal. A check run separately from generation, with signals combined and tuned on dev, is the documented fix.

## R9-2 CLAMBER (Zhang et al., 2405.12063, read main results)
- ~12K queries, 8 ambiguity types. Identifying ambiguity: ChatGPT accuracy 54.3% / F1 53.5% zero-shot, about chance. CoT and few-shot give marginal or negative change and can raise overconfidence; 12+ shots needed before few-shot beats zero-shot.
- Small models label almost everything as ambiguous.
- Missing "when" and "where" is detected worse than missing "whom".
Our case: G 0/12 so far fits this. More prompt wording alone is unlikely to fix G. Sufficient Context Remark 2 gives another angle: an ambiguous question is answerable only if the context disambiguates it, so ambiguity can show up on the retrieval side.

## Round 9 summary, mapped to us
1. F: build the gate as a separate decision from several signals, not one similarity number. Free candidate signals already in saved traces or cheap locally: best vector similarity, keyword all-words hit, top local cross-encoder score (once experiment 4 runs), score gap between rank 1 and rank 2. Measure AUC of each for F vs answerable on dev, offline. An LLM sufficiency check is the paid option (RAGAS and Google both show yes/no checks beat scores).
2. G: hypothesis to test offline: ambiguous questions spread their top candidates across more acts or topics than clear ones. Measure from saved traces (distinct lex_id in top 8/30) before changing any prompt. Mark as hypothesis, not finding.
3. Both are measured by AUC and coverage vs accuracy on dev, which is free; end-to-end only for a winner.

## Round 9 sources
- https://arxiv.org/abs/2411.06037
- https://arxiv.org/abs/2405.12063

## Plan update after Round 9
Add to the free experiment list, right after #1: (1b) AUC of each candidate gate signal for F vs answerable, and act-spread for G vs clear, from saved dev traces. No paid calls.

# Coverage map: weaknesses vs research (after Round 9)

Dev profile (eval/golden/dev.jsonl, 217 items): 27 multi-turn; 47 noisy (typo 14, abbreviation 14, translit 10, no punctuation 10); 0 Uzbek-script questions; 461 gold citations, 296 inside annexes (pril); 52 items need 3+ пункты, 42 need none (F/G). known_issues.md lists about 25 acts ended, replaced or repealed, several still marked in force.

| Weakness | Covered by | Status |
|---|---|---|
| Right act, wrong пункт | R4, R5 (reranker, sub-chunks) | covered |
| Long пункты | R5, R7, R8 | covered |
| Keyword ranking, no IDF | R3, R5, R8 | covered |
| Wrong act | R5, R6, R7 (routing) | covered |
| Lay vs statute wording, 26% gold outside top 150 | R4 (HyDE) | partly |
| F: invented answers | R9 | covered |
| G: clarification 0/12 | R9 | diagnosis only, no working method yet |
| Expired, replaced, conflicting acts; wrong status labels | none | gap |
| Tables and annexes (row split failed 54 to 43; 27 items cite a whole annex) | none | gap |
| Multi-пункт answers (52 items need 3+), citation recall | R5 ITMO, R4 | partly |
| Run-to-run LLM noise, small dev set statistics, judge bias | R5 ARLC, R6, R8 | gap |
| Multi-turn (27) and noisy questions (47) | R4 rewrite | partly; check per-type scores first |
| Running local models on this Mac (speed, memory, prefixes) | R5 model cards | gap |

# Round 14: Can we trust a score change? (eval reliability)

## R14-1 Adding Error Bars to Evals (Evan Miller, Anthropic, 2411.00640, read full)
- Report mean with standard error (CLT formula). For fractional scores like F1 use the CLT formula, not the Bernoulli one.
- Related questions (same passage or seed) need clustered standard errors; in their real data clustering made SE up to 3x larger.
- Compare two systems on question-level paired differences; this is a "free" variance cut when both systems find the same items easy or hard.
- Power: with n=198, Corr 0.5 and their assumptions, minimum detectable effect is 13.2% with one sample per question, 7.5% with 10 samples.
- Do not lower temperature to "remove" noise: it can shift variance into the question scores or bias the estimate. Resample instead.

## R14-2 LLM Evaluators Recognize and Favor Their Own Generations (Panickssery, Bowman, Feng, 2404.13076, read abstract and findings)
- GPT-4, GPT-3.5 and Llama 2 rate their own outputs higher than humans do; strength of this bias rises linearly with how well the model recognizes its own text.
Our case: our score is deterministic citation F1 against gold (eval/score.py `f1`, `_scores`), no LLM judge, so this bias does not touch scoring. It does touch the golden set: Claude wrote, judged and reviewed it. The planned human spot-check of about 20 items is the fix.

## R14-3 Our noise floor, measured offline (scratch script, Miller formulas, clusters = golden `group`)
| Run | n | F1 | SE | SE clustered (groups) |
|---|---|---|---|---|
| score-dev-baseline | 217 | 0.462 | 0.027 | 0.028 (122) |
| score-dev-clarify | 217 | 0.473 | 0.028 | 0.028 (122) |
| score-dev-answer-check | 112 | 0.467 | 0.039 | 0.046 (71) |

Paired vs baseline: clarify +0.011, 95% CI (-0.027, +0.049), 67 of 217 items changed; answer-check +0.035, 95% CI (-0.024, +0.094) on 112 items. Neither is a real gain yet.
- Paired SE about 0.019 on dev means an end-to-end change must be about +0.05 F1 to be detected with 80% power. Smaller ideas cannot be judged from one paid dev run.
- eval/score.py `report` prints means only: no SE, no paired comparison, no clustering. The LLM cache (temperature 0, cached by prompt) makes reruns identical, so it hides run-to-run noise rather than removing it.

## Round 14 rules for every experiment
1. Judge free ideas on retrieval metrics first (deterministic, no LLM), with paired differences and CIs.
2. End-to-end (paid) only for changes expected to move F1 by 0.05 or more, or with repeated runs.
3. Report n, mean, SE, paired difference and 95% CI; cluster by `group`.
4. Confirm on val before test (ARLC warning about small-set overfit).
5. Adding paired SE to `report` is a small, free code change; ask before doing it.

## Round 14 sources
- https://arxiv.org/abs/2411.00640
- https://arxiv.org/abs/2404.13076

# Round 10: Expired, replaced and conflicting acts

## R10-1 Asking For An Old Friend (Prior, Schultz, Grabmair, TUM, ICAIL 2026, 2605.23497, read full)
- 312 expert-checked German statute questions: post-cutoff amendment (115), pre-amendment single (113), multi-provision (84). Corpus = consolidated statute versions with in-force dates.
- Methods: RAG-kNN (text-embedding-3-large, k=6, return the full paragraph) and RAG-ToC (LLM picks paragraphs from the statute's table of contents). Both first extract an "as-of" date and keep only provision versions valid at that date (hard filter), and identify the governing law first.
- Results (correct outcome %): post-cutoff, Claude Sonnet 3.7 vanilla 24.35 vs RAG-kNN 86.96; ChatGPT-5.1 40.0 vs 83.48. Pre-amendment, Claude Opus 4.5 vanilla 35.40 vs RAG-ToC 81.42. kNN vs ToC: no significant difference. "What is retrieved (the correct timeframe) matters more than how it is retrieved."
- Ablation: removing the temporal filter "caused a substantial drop in accuracy".
- Web search showed recency bias. Cited finding (Fang et al.): LLM rerankers promote passages labelled as newer even when content is the same.
- Models rarely signalled uncertainty; they applied superseded rules confidently.
- LLM judge vs legal expert on 192 answers: kappa 0.751.

## R10-2 SAT-Graph RAG for legal norms (de Martim, Brazilian Federal Senate, 2505.00039 v5, read abstract and model)
- Separates an abstract provision (Work) from its dated text versions; each amendment or repeal is an "Action" node linking the amending command to the version it ends. Enables point-in-time retrieval and "what changed this" provenance.
- Qualitative case study (Brazilian Constitution) only, no measured results. Idea source.

## R10-3 Our corpus, measured (local read-only queries)
- 301 acts: 250 marked in force, 5 repealed, 46 unknown. 17,207 chunks.
- 346 chunks carry repeal commands ("утратившим(и) силу"), 197 carry amend commands ("внести изменения", "изложить в новой редакции").
- Repeal entries name the target by body, date and number, e.g. lex-7816457/pril-23/p-22: "Постановление Кабинета Министров «Об утверждении Положения о порядке проведения таможенного аудита» от 25 февраля 2021 года № 101". The target file header has the same keys ("Кабинет Министров ... 25.02.2021, № 101", Lex ID 5313465). So repeal links can be built deterministically by regex, no LLM.
- Some entries repeal only parts ("Пункт 7 постановления ... № 463, а также приложение 2"), so links can be act-level or пункт-level.
- known_issues.md lists about 25 problem acts; several (e.g. 5313465, 5788310) are repealed by 7816457 from 8 Feb 2026 but our `status` says in force (scraped label is stale).

## Round 10 summary, mapped to us
1. Our questions are about "now" (dataset correct as of 12 Nov 2026), so the needed filter is simpler than the German one: drop or flag text that a later act in our corpus repealed or replaced.
2. Free experiment A (offline, no LLM): parse repeal commands, link them to acts and пункты in our corpus, compare with status labels and known_issues.md. Output: list of repealed acts/пункты with the repealing пункт and date. Measures how many golden items or retrieved candidates touch repealed text.
3. Free experiment B: retrieval with repealed text removed or pushed down, scored on dev (retrieval metrics, paired CI).
4. Amendments ("изложить в новой редакции") change text inside a still-valid act; our corpus may hold both old text and the amending command. Handle later; first measure how often golden items hit them.
5. Showing status to the generator comes only after the labels are fixed by A; a wrong "in force" label is worse than none.
6. Watch the reranker: LLM rerankers favour "newer"; a local cross-encoder sees only text.

## Round 10 sources
- https://arxiv.org/abs/2605.23497
- https://arxiv.org/abs/2505.00039
- https://arxiv.org/abs/2606.09724 (found, not read: argues snapshots alone are not enough, needs event-bounded validity)

# Round 11: Tables and annexes

## R11-1 Our tables, measured
- 1,241 table chunks (markdown rows), average 3,806 chars, max 6,657. 862 chunks are pieces of split long пункты (average 4,774 chars).
- Dev: 35 items cite a table chunk (31 of 382 distinct gold citations).
- Baseline run: table items F1 0.475, gold in top 8 0.510; other answerable items F1 0.555, top 8 0.640. With n=35 the gap is indicative, not proven (SE about 0.06 at this n).
- Earlier row-level attempt (memory, 13 Nov): each row became its own citation ID; gold in top 8 fell 54 to 43 because rows crowded the candidate list.

## R11-2 TableRAG (Chen et al., Google, NeurIPS 2024, 2410.04739, read abstract and method)
- For million-token tables: expand the query, retrieve column names (schema) and individual cell values, never feed the whole table. Built for analytic questions (averages, counts) answered with programs.
- Our tables are lookup lists (goods, HS codes, rates, conditions), not analytics. Transferable part only: exact cell values (codes, product names) must be findable by keyword; that is the BM25 / keyword side's job.

## R11-3 Found, not read in full
- 2506.10380: argues flattening and chunking tables loses structure; proposes text + SQL hybrid; HeteQA benchmark (304 items). Analytic focus; skip for now.

## Round 11 summary, mapped to us
1. Most of the table gap is the long-chunk problem (tables average 3.8K chars): same fix as long пункты (search on small pieces, return the parent).
2. Why the row split failed, and how to retry: rows were separate citations and filled the 50-candidate slots. Retry with rows as search pieces that carry the table header and annex title, keep the parent table as the citation, and dedupe by parent inside the SQL (best piece per parent) before the LIMIT. Today retrieval.py dedupes after the SQL LIMIT, so many pieces of one table can still eat the slots.
3. The reranker and generator must see the matched rows plus the header, not the first 500 chars of the table.
4. Measure on the 35 table items and on all items (paired), since the change affects every long chunk.

## Round 11 sources
- https://arxiv.org/abs/2410.04739
- https://arxiv.org/abs/2506.10380 (not read)

# Round 12 (in progress): Clarification (G) methods, and a context gap found on the way

## R12-1 Clarify When Necessary (Zhang, Choi, 2311.09469, read method and results)
- Splits the job: when to clarify, what to ask, how to answer after. INTENT-SIM: generate one clarifying question, sample 10 simulated user answers, group equivalent ones with an NLI model, use entropy over groups.
- When-to-clarify AUROC is low for every method: 0.50-0.63 (QA, GPT-3: Self-Ask 0.538, Likelihood 0.590, Semantic entropy 0.625, INTENT-SIM 0.628). Asking the LLM directly ("Self-Ask") was 0.37-0.55 across tasks.
## R12-2 Tree of Clarifications (Kim et al., EMNLP 2023, 2310.14696, read method and ablation)
- Builds the possible readings of an ambiguous question from retrieved passages, prunes them by self-check, answers all readings. Ablation: removing retrieval drops Disambig-F1 31.1 to 25.6 (baseline 24.2). Retrieved passages are what reveal the readings.
## R12-3 Our G items (dev sample read)
- Expected clarifications ask for the fact that switches the rule: which substance class (narcotic / psychotropic / precursor), which transport and gas type, carpet handmade or machine and age, who the employee is (diplomat or not), import vs export vs transit. These are conditions written inside the пункты themselves.
- So a G question usually retrieves several пункты that differ by one condition. Clarifying = naming that condition. Fits the ToC finding; test offline whether G items retrieve candidates with more distinct conditions or acts than clear items.

## Context gap found (measured, local read-only queries)
- Chunk path (embedded and keyword-indexed: embed_text = path + text; tsv = to_tsvector('russian', path || text)) starts with the act title. At least 115 of 301 act titles are in Uzbek script (e.g. "Божхона аудитини ўтказиш тартиби ..."), covering 8,241 chunks.
- Annex chunks: 9,938. Their path is "Uzbek title > ПРИЛОЖЕНИЕ к Постановлению ... от 25 февраля 2021 года № 101 > 1-ГЛАВА ...". The annex's own name ("ПОЛОЖЕНИЕ о порядке проведения таможенного аудита") is a plain line in the source, not a heading, so it never enters the path. 5,144 annex chunks have no Положение/Порядок/Правила/Инструкция/Перечень/Регламент/Список word in the path.
- 296 of 461 dev gold citations are inside annexes.
- This is exactly the problem Anthropic's Contextual Retrieval fixes (prepend chunk context before embedding and BM25; failure rate at top 20: 5.7% to 3.7% with contextual embeddings, 2.9% adding contextual BM25, 1.9% adding reranking). Our free version: put the Russian act title and the annex name into the path. Keyword side is free (tsv recomputes); the vector side needs re-embedding of changed chunks (paid OpenAI or a local model).
- Source: https://www.anthropic.com/news/contextual-retrieval (read). The pasted summary said "document summaries"; the post actually prepends chunk-specific context written from the whole document.

# Round 16: PySphere books (RAG Qo'llanma, 15 ch. + RAG loyiha, 23 ch.), Claude Academy RAG lessons, OpenAI tool-orchestration cookbook

Read: all 38 book chapters (about 630 KB text; long chapters read in full, project chapters 0-7, 9-10, 14-18 skimmed as setup code), Academy lessons that open without login (chunking, BM25, multi-index RRF, citations; contextual retrieval and reranking lessons need login), the cookbook in full.

## R16-1 Validation of the sources
- Every book chapter carries the banner "Natijalar hali qayta tekshirilmagan ... raqamlar qo'lda yozilgan bo'lishi mumkin". The book's numbers are illustrations, not measurements. Its corpus: one company site, about 377 chunks, Ollama qwen3, no legal structure.
- Book's own decisions are taken on 4-30 questions (for example chunk 600 vs 800 from a 6-question run). Our noise floor (Round 14) says such gaps are noise. Do not copy that decision style.
- Wrong claim: "Lost in the middle" given as 95% / 90% / 60% for first / last / middle. The paper (Liu et al., TACL 2024, 2307.03172) reports a U-shape; secondary sources quote about 75.8 vs 53.8 for GPT-3.5 at 20 documents. Shape right, numbers invented.
- Checked against primary sources: RSE and CCH come from dsRAG (D-Star AI). Their KITE benchmark is 50 questions graded 0-10 by GPT-4o; AI Papers set: top-k 4.5, RSE 7.9, CCH+top-k 4.7, CCH+RSE 7.9. Small vendor benchmark, but RSE helped far more than CCH there. FinanceBench claims changed between README versions (83% vs 19%, later 96.6% vs 32%), not comparable.
- Dartboard (Pickett et al., 2407.12101): maximizes query-relevant information of the k-set; diversity comes from the objective, no lambda knob. Book presents it as MMR with lambda; that is the simplified version.
- bge-reranker-v2-m3: official card uses max_length=512 for pairs. Our 6000-char chunks would be cut. Needs sub-chunk scoring.
- Academy and cookbook: nothing new for us. Academy = hybrid BM25 + vectors with RRF, structure-based chunking, citations API. Cookbook = model routes between web search and a Pinecone tool with parallel tool calls; paid API, one corpus for us, skip.

## R16-2 What the books add that we did not have (mapped to our weaknesses)
1. Diagnose by stage before touching anything (book ch.10, project ch.20, teacher plan). Recall@k / MRR / NDCG on gold ids at each stage; recall low => chunking/embedding/hybrid, recall fine but rank low => reranker, both fine => prompt. We score only end-to-end citation F1 with paid generation, so every idea needs a paid run and drowns in ±0.05 noise. Our traces already store candidates, rerank pool, top-8 and cited ids: per-stage gold recall is free.
2. Relevant Segment Extraction (ch.7.13): score every chunk of a document in order, subtract a threshold, take the best contiguous run (up to 5). Direct fit for our 52 items that need 3+ пункты, mostly neighbours in one act. Free with stored vectors and cached query vectors.
3. Diversity / dartboard (ch.7.11, ch.15): penalize near-duplicates already picked. Our top-8 can hold cid#k pieces and the same rule from old and new act versions. Count redundancy first, free.
4. Hierarchical / act routing (ch.7.12) and MemoRAG clues (ch.14.10): pick documents first, then chunks; use a corpus catalogue to turn vague questions into corpus terms. For us the catalogue is free: Russian act title, number, date, annex names from md headers. Same gap as the R12 context finding.
5. Self-query by regex (ch.7.8): pull act number, date, "действующий" into an SQL filter with a whitelist. Free; links to R10 temporal filter.
6. Contextual chunk header warning (ch.4): keep headers short (40-60 chars); long headers shared by every chunk of an act pull their vectors together. Our path is long and Uzbek-first. Count path length, free; re-embedding needs a local embedder (R15).
7. Our reranker is the book's discarded one (500-char preview, numbered ids, JSON array, fallback). They dropped it as untrained for relevance. Supports the local cross-encoder plan.
8. Silent failure lesson (project ch.12): a swallowed exception made their reranker do nothing for weeks. Count how often our rerank parse falls back in saved traces.
9. Verbatim quote check (ch.14.11): accept a claim only if its quoted sentence is a substring of the cited chunk. Deterministic, free at check time. Fits plan item 8.
10. Already fine in our code: hnsw.ef_search = 100 (app/db.py:11) and ORDER BY raw `<=>` (app/retrieval.py:36), the two pgvector traps the book warns about.

## R16-3 Not worth it for us now
HyDE, HyPE, step-back, document augmentation, proposition chunking, contextual compression, RAPTOR, LightRAG, CRAG with web search, explainable retrieval: all need an LLM call per query or per chunk (paid, or local and slow), and the book itself shows no measured gain.

## R16-4 Why we keep circling (answer to "no unit tests")
- Checked: no test suite. Small assert self-checks exist in ingest/chunker.py, eval/score.py, eval/golden_tools.py, eval/tune_retrieval.py; app/ (graph, retrieval, prompts, rerank parsing) has none.
- A free retrieval check already exists: eval/tune_retrieval.py measures gold recall @30 and @8 on dev from cached query vectors (eval/.query-vectors.json), plain SQL, no API. It stops before the LLM reranker and gives means only, no error bars.
- Tests would catch silent bugs (like item 8) and stop regressions. They do not raise the score by themselves.
- The bigger reason for circling: our only judge is the end-to-end paid run, whose noise (±0.05) is larger than any single change. Fix: a free, deterministic retrieval check (gold recall per stage on dev, cached query vectors) that any change must pass first. Treat it as the main "test" for quality. Then add a few small unit tests for parsers (chunker split, citation id parsing, rerank JSON fallback).

## Round 16 sources
- https://pysphere.uz/kitob/rag/index.html and https://pysphere.uz/kitob/rag-loyiha/index.html (all chapters)
- https://academy.claude.com/courses/building-with-the-claude-api (and open lessons)
- https://developers.openai.com/cookbook/examples/responses_api/responses_api_tool_orchestration
- https://d-star-ai.github.io/dsRAG and https://pypi.org/project/dsrag/0.2.0 (RSE, CCH, KITE)
- https://arxiv.org/abs/2407.12101 (Dartboard)
- https://huggingface.co/BAAI/bge-reranker-v2-m3
- https://aclanthology.org/2024.tacl-1.9.pdf (Lost in the Middle)

# Round 18: Right act, wrong пункт (and the pool ceiling)

Why: 142 of 461 dev gold citations (31%) fail with the right act in the top 8 but the wrong пункт; 86 (19%) miss the act. Measured offline on 175 dev items with gold, cached query vectors, local SQL, no API. Scratch scripts in the job tmp folder, not in the repo.

## R18-1 Where gold is lost, per stage (measured)
| Stage | Gold recall |
|---|---|
| Hybrid pool of 30 (today, 1:1) | 0.636 |
| Top 8 before LLM reranker | 0.425 |
| Top 8 after LLM reranker (baseline run) | 0.614 |
| Cited in the answer | 0.547 |
- The LLM reranker keeps about 97% of the gold that reaches the pool. The ceiling is the pool, not the reranker. (Pool measured on today's DB, after-rerank from the baseline run.)
- Deeper pool, hybrid 1:3: @30 0.673, @50 0.711, @100 0.768, @150 0.803. Vector only: @150 0.785.

## R18-2 The 142 right-act misses, by distance (baseline run)
- 104 are in the same annex or part as a retrieved пункт: 28 one пункт away, 18 two away, 16 three to five away, 20 further, 22 without a number to compare.
- 38 are in another annex or part of the same act.

## R18-3 Neighbour expansion (RSE-style), simulated
| Neighbours added to | Gold recall | Mean size |
|---|---|---|
| Reranked top 8 | 0.614 | 8 |
| Reranked top 8, ±1 | 0.655 | 16 |
| Reranked top 8, ±2 | 0.683 | 22 |
| Pool 30, ±1 | 0.707 | 60 |
| Plain pool 60 | 0.729 | 60 |
- Neighbours help in the answer context (after reranking), not in the pool, where going deeper wins at the same size.

## R18-4 Act first, then search inside the act (hierarchical), simulated
Pool 30 plus a vector search restricted to the top acts (lex_id filter):
| Acts taken from | Acts x пункты | Gold recall | Mean size |
|---|---|---|---|
| hybrid top 30 | 2 x 20 | 0.736 | 53.5 |
| LLM-reranked top 8 | 1 x 10 | 0.696 | 33.7 |
| LLM-reranked top 8 | 2 x 10 | 0.730 | 40.0 |
| LLM-reranked top 8 | 2 x 20 | 0.792 | 54.8 |
| plain hybrid | top 60 | 0.729 | 60 |
- Best free idea found so far: after the reranker picks acts, search inside its top 2 acts and rerank again. +0.06 recall over a plain pool of the same size. It costs a second rerank call (paid with the LLM, free with a local cross-encoder).
- Fits the literature: statute articles depend on their place in the law's structure (Louis et al., G-DSR, EACL 2023, abstract read; numbers not in the abstract). JuriFindIT (EACL 2026 Findings) and CLAW (2509.21208) also index statutes by structure; not read in full.

## R18-5 Methods from sources
- dsRAG (README read): KITE average score, 50 questions, Cohere embeddings and reranker, GPT-4o as answerer and grader: Top-k 4.72, RSE 6.73, CCH+Top-k 6.04, CCH+RSE 8.42. Vendor benchmark, small; direction matches R18-3.
- Late chunking (Jina, 2409.04701, abstract and README read): embed the whole document, then pool per chunk, so a chunk keeps its context. Gains grow with document length. Needs a local long-context embedding model; it would mean re-embedding all 17,207 chunks.

## Round 18 summary, ranked by measured effect
1. Act-first, then in-act search, then a second rerank: pool recall 0.636 to about 0.79 at about 55 candidates.
2. Deeper pool with a cross-encoder in front of the LLM reranker: 0.80 at 150.
3. ±1/±2 neighbours of the reranked 8 into the answer context: 0.614 to 0.655/0.683, free.
4. Russian act title and annex name in chunk text (R12): for the 38 other-annex misses and the 86 act misses; not simulated yet.
5. Generator citation gap (0.614 to 0.547): R13.

# Round 15: Local models on this Mac

## R15-1 Hardware and environment (measured)
- Apple M2, 8 GB memory, 8 cores. Disk: about 14 GB free (97% full); the user will free space.
- .venv (Python 3.13.9) has no torch, transformers, sentence-transformers, FlagEmbedding or onnxruntime. Ollama binary exists, server not running (not started).
- Corpus: 17,207 chunks, mean 838 chars, median 367, 1,776 over 2,000 chars. Local re-embedding of the whole corpus is a realistic size.

## R15-2 bge-reranker-v2-m3 (model card read)
- 0.6B parameters, F32 safetensors (about 2.3 GB on disk), base bge-m3, multilingual, Apache-2.0. FlagReranker(use_fp16=True) or sentence-transformers CrossEncoder.
- Correction to R16: 512 is the card's example max_length, not a hard limit. The bge-m3 base takes 8,192 tokens; RusBEIR ran it at 2,048. Longer input costs speed.

## R15-3 RusBEIR (2504.12879, read models and results)
- 17 Russian retrieval sets, NDCG@10 average: BM25 52.16, BGE-M3 dense 61.13, mE5-large 60.12; BM25+BGE reranker 59.87, mE5-large+BGE 65.71, BGE-M3+BGE 65.85. The reranker adds +4.7 over BGE-M3 alone.
- BM25 wins on long full-text documents (wikifacts-articles: 13 points over BGE-M3, 27 over mE5-large) and on two domain-specific sets. Our keyword side is not BM25 (no IDF), so this is not yet a test of it.
- The only Russian benchmark found that uses this reranker. Jina's v3 table (vendor numbers): bge-reranker-v2-m3 BEIR 56.51 / MIRACL 69.32, Qwen3-Reranker-0.6B 56.28 / 57.70, jina-reranker-v2 57.06 / 63.65.

## R15-4 Speed: not measured on this Mac
- No published Apple Silicon numbers found. One CPU report (hardware not stated): about 20.9 s warm for 30 candidates at max_length 256. Treat it as a warning only.
- Next step needs approval: install torch and sentence-transformers (or FlagEmbedding), download the model (about 2.3 GB), time 30 and 150 candidates at max_length 512 and 1,024 on MPS in fp16. Then measure free stage recall: hybrid 150, cross-encoder to 30, compared with today's pool 30.

## Round 15 and 18 sources
- https://aclanthology.org/2023.eacl-main.203
- https://arxiv.org/abs/2509.21208
- https://preview.aclanthology.org/ingest-eacl/2026.findings-eacl.221.pdf
- https://github.com/D-Star-AI/dsRAG
- https://arxiv.org/abs/2409.04701
- https://huggingface.co/BAAI/bge-reranker-v2-m3
- https://arxiv.org/abs/2504.12879
- https://jina.ai/news/jina-reranker-v3-0-6b-listwise-reranker-for-sota-multilingual-retrieval/
- https://myforgelabs.github.io/myforge-vault-1111/wiki/reranker-cost-optimization-not-size.en/

# Round 17: F (not in documents) and G (needs clarification), measured

Why: 36 of 42 dev F/G items get the wrong status in the baseline (F: 18 of 24 answered; G: 18 of 18 answered). Fixing all of them with no new mistakes is worth +36/217 = +0.166 F1, the ceiling for this part.

## R17-1 Free signals, AUC on dev (scratch script, no API)
Sources: cached chat calls in eval/.llm-cache.sqlite (rewrite, rerank pool and picks, generator output) for 24 F, 12 G, 105 answerable items; keyword SQL for all 217. Vector similarity and score gap could not be measured: F/G questions have no cached vectors (embedding the 42 questions is paid, or local after R15).
AUC is shown as "higher on F/G"; below 0.5 means lower on F/G.
| Signal | AUC F vs answerable | AUC G vs answerable | Mean F / G / answerable |
|---|---|---|---|
| reranker picks (count) | 0.305 | 0.491 | 2.54 / 4.08 / 4.11 |
| generator sentences | 0.228 | 0.527 | 1.04 / 2.67 / 2.35 |
| generator distinct citations | 0.260 | 0.460 | 1.12 / 2.08 / 2.22 |
| generator found=true | 0.317 | 0.505 | 0.62 / 1.00 / 0.99 |
| distinct acts in pool 30 | 0.674 | 0.502 | 13.6 / 11.8 / 11.8 |
| distinct acts in keyword top 30 | 0.576 | 0.477 | |
| question words | 0.450 | 0.102 | 21.0 / 13.6 / 21.7 |
| rewrite asks to clarify | 0.5 | 0.5 | 0 / 0 / 0 |
- F: the system already "feels" the gap (fewer picks, shorter answers; inverted AUC about 0.70-0.77), but the generator still answers 62% of F items.
- G: nothing in retrieval or generation separates G (all about 0.5). The rewrite step never asked to clarify in the cached baseline calls (0 of 12 G). Only question length separates G (inverted AUC 0.898).

## R17-2 Hard gate rules, simulated on the baseline run (thresholds fit on dev, so optimistic)
Paired difference with SE clustered by group.
| Rule | Items | F1 | Diff | Fired on |
|---|---|---|---|---|
| refuse if reranker picks <= 1 | 141 | 0.456 to 0.406 | -0.050 ±0.038 | 13 F, 3 G, 19 answerable |
| refuse if picks <= 2 and answer has 1 sentence | 141 | 0.456 to 0.373 | -0.083 ±0.040 | 14 F, 3 G, 25 answerable |
| refuse if answer has 1 sentence | 141 | 0.456 to 0.331 | -0.124 ±0.047 | 18 F, 5 G, 38 answerable |
| clarify if question <= 12 words | 217 | 0.462 to 0.495 | +0.032 ±0.015 | 9 G, 3 answerable |
| clarify if question <= 14 words | 217 | 0.462 to 0.495 | +0.033 ±0.021 | 14 G, 3 F, 14 answerable |
- F: an AUC about 0.7 signal used as a hard gate loses F1: every wrong refusal costs an answerable item its whole score. A gate needs a much stronger, combined signal (Google's Sufficient Context, R9-1).
- G: the length rule looks positive but must not ship. It is fit on dev with 18 G items, and it is most likely an artifact of how the golden G items were written (Claude wrote them short). Val has only 3 G items and test 7, so it cannot be confirmed. Short real questions that are clear (6 A, 4 D, 3 E, 1 B at <= 14 words) would be wrongly refused.

## R17-3 Sources this round
- The Magnitude Mirage (Holdcroft, Abdallah, Jatowt, EMNLP 2026, 2609.15578, abstract read): 11 retrievers, 28 datasets. Raw score magnitude is a weak abstention signal; score gap (s1 - sk) and score magnitude-variance raise abstention AUROC by up to 0.16 where magnitude fails. Matches our earlier finding: best similarity has AUC about 0.5 for F.
- Energy-based pre-generation abstention, medical RAG (NeurIPS 2025 workshop, abstract read): query-side model, AUROC 0.946-0.977 vs 0.895-0.937 softmax. Needs a trained model and labelled data we do not have.
- Evidence-calibrated RAG on SQuAD 2.0 (2025, abstract read): its calibration signal had AUROC 0.5475, weak.
- RAC, Retrieval-Augmented Clarification (2601.11722, abstract read): clarifying questions grounded in retrieved passages, fine-tuned LLM plus preference optimisation; does not say when to clarify; no numbers on the abstract page.

## Round 17 summary
1. F: build a combined score, not a hard rule: reranker picks, answer length, pool act spread, plus the two signals not yet measured: local cross-encoder top score and score gap (Magnitude Mirage). Fit a small logistic model on dev and pick the threshold by paired F1. Free once the R15 cross-encoder is installed.
2. G: no working method in literature or data (R9, R12, R17). Question length is a dataset hint, not a method. Testing it honestly needs ambiguous questions written by a person, not by Claude.
3. Priority: retrieval fixes (R18) first. They help every answerable item and their gains can be measured for free. F/G comes after.

## Round 17 sources
- https://arxiv.org/abs/2609.15578
- https://neurips.cc/virtual/2025/loc/san-diego/124914
- https://garuda.kemdiktisaintek.go.id/documents/detail/6386035
- https://arxiv.org/abs/2601.11722
- https://tianpan.co/blog/2026-04-10-rag-context-sufficiency-problem

## R15-5 Speed measured on this Mac (15 Nov, after approval)
- Installed with uv into .venv: torch 2.15.0, sentence-transformers 6.3.0 (transformers 5.23.0); MPS available. Not added to requirements.txt. .venv grew 397 MB to 1.3 GB; the model download took about 4 GB of disk (20 GB free to 16 GB).
- bge-reranker-v2-m3, fp16 on MPS, batch 16, real hybrid candidates of 3 dev questions (path + text, mean 1,213 chars), after warm-up:
| max_length | 30 candidates | 150 candidates |
|---|---|---|
| 512 | 2.9 s | 10.6 s |
| 1024 | 5.0 s | 14.5 s |
- An offline dev run (175 items, 150 candidates, 512) takes about 31 minutes, free. For live use, 150 candidates at 10.6 s is slow; a pool of 50-60 or the act-first search (R18-4, about 55 candidates) is the practical size.

# Round 13: Multi-пункт answers and generator citations (measured)

Baseline run, 173 answered dev items with gold. Scratch scripts, no API.

## R13-1 By number of gold пункты
| Gold | Items | Cited per item | Top 8 recall | Cited recall | Precision | F1 | Gold in top 8 that gets cited |
|---|---|---|---|---|---|---|---|
| 1 | 60 | 1.6 | 0.767 | 0.717 | 0.603 | 0.635 | 93% |
| 2 | 48 | 2.1 | 0.677 | 0.635 | 0.681 | 0.628 | 94% |
| 3-4 | 42 | 2.8 | 0.446 | 0.363 | 0.530 | 0.408 | 81% |
| 5+ | 23 | 3.7 (gold 6.8) | 0.382 | 0.302 | 0.589 | 0.388 | 81% |
- Multi-пункт loss is mostly retrieval: top 8 holds under half of the gold for items needing 3+. The generator cites 81-94% of the gold it is shown.
- Recall per stage for 3-4 gold: pool 30 0.520, pool 60 0.593, pool 30 + in-act search (R18-4) 0.694; top 8 0.446, top 8 with ±1 neighbours 0.524. For 5+: 0.500, 0.590, 0.662; 0.402, 0.503. The in-act search helps multi-пункт items most.

## R13-2 Wrong citations (precision side)
- 204 cited пункты are not gold: 114 from another act (56%), 31 same act but another annex or part, 15 one пункт away, 19 two to five away, 25 further.
- The generator's own selection is worth a lot: citing the reranked top k blindly gives F1 0.393 (k=1), 0.429 (k=2), 0.241 (k=8); the generator gets 0.545 on the same items.
- Uncited gold inside the top 8 (29 cases) is spread over all ranks, no position effect.

## R13-3 Source
- ALCE (Gao et al., EMNLP 2023, 2305.14627, abstract only): benchmark for answers with citations, scored by citation recall and precision. Numbers seen only in third-party summaries, not taken.

## Round 13 summary
1. Fix retrieval for multi-пункт items first (in-act search, neighbours); the generator is not the main loss.
2. Precision: over half of wrong citations come from another act. An act-consistency step or better act choice targets these.

# Round 19: Audit of earlier conclusions and local reranker test (15 Nov, all offline, no API)

## R19-1 Corrections to earlier rounds
- R18-1 "the LLM reranker keeps about 97% of pool gold" is wrong: it compared the offline pool (raw question) with the baseline run (rewritten question). In 107 saved reranker calls for dev items with gold (eval/.llm-cache.sqlite), the reranker keeps 153 of 175 gold пункты in its pool: 87.4%. Of the 22 lost, 15 sat below hybrid rank 8 and were not picked, 7 were pushed out of the hybrid top 8.
- The reranker returns about 4.0 IDs per call (32% of them gold); the other slots of the top 8 are filled in hybrid order (app/graph.py rerank). So hybrid order matters after reranking too.
- The log's "a better reranker recovers little" and R13's "the generator is not the main loss" understate two levers. F1 ceilings on the baseline run: actual 0.462; wrong citations removed at the same recall 0.519; generator citing exactly the gold in its top 8 0.567; plus all 42 F/G right 0.733.
- The free check (eval/tune_retrieval.py) searches with the raw question; production searches with the rewritten question. Stage numbers from the two are not directly comparable.
- Duplicate text across acts does not explain other-act citations: 0 of 382 gold пункты have an exact copy in another act (223 of 16,197 chunks over 80 chars do).
- Equivalents review of non-gold citations: 159 no, 41 extra-valid, 3 same, 1 partial (94 items).

## R19-2 Local cross-encoder on all 175 dev items (bge-reranker-v2-m3, max_length 512, about 55 minutes)
Candidates: hybrid 1:3 top 150 plus vector top 20 inside the first 3 acts of the hybrid top 30. Baseline LLM-reranked top 8 recall: 0.614.
| Ordering | @8 | @12 | @30 | @8 vs LLM top 8 (paired, clustered) |
|---|---|---|---|---|
| hybrid 1:3, no rerank | 0.537 | 0.585 | 0.673 | -0.076 ±0.028 |
| CE over hybrid 30 | 0.598 | 0.641 | 0.673 | -0.016 ±0.026 |
| CE over hybrid 150 | 0.602 | 0.645 | 0.752 | -0.012 ±0.029 |
| CE over hybrid 150 + in-act | 0.611 | 0.668 | 0.775 | -0.003 ±0.029 |
| RRF(hybrid, CE) over 150 | 0.615 | 0.655 | 0.754 | +0.002 ±0.025 |
| Learned fusion, 5-fold by group | 0.621 | 0.689 | 0.796 | +0.007 ±0.026 |
- The cross-encoder alone does not beat the LLM reranker at top 8; it matches it. Its value is as a pre-filter: gold in a pool of 30 rises from 0.673 to 0.752-0.796.
- Learned fusion = logistic regression over free signals per candidate (CE rank and score, hybrid rank, vector rank, in a top act, act share, neighbour CE score), trained on 4/5 of the groups and tested on the rest. Largest weights: CE rank, in-act membership, act share.
- LLM top 8 plus the 4 best new candidates by learned fusion (12 пункты): recall 0.710, +0.097 ±0.020. Warning from exp/neighbours: more context raised recall but not F1, the generator cited the noise.
- Citation filter fails: CE score separates cited gold from cited non-gold only weakly (AUC 0.683; medians 0.139 and 0.026). Dropping cited пункты under 0.02 lowers answered-item F1 0.545 to 0.515. No free precision fix found.

## R19-3 Long пункты are found less often (175 items, 461 gold)
| Gold length | Gold | Vector @30 | Hybrid @30 | Hybrid @150 | LLM top 8 | Cited | CE top 8 when scored |
|---|---|---|---|---|---|---|---|
| under 300 | 94 | 0.64 | 0.64 | 0.83 | 0.60 | 0.53 | 0.60 |
| 300-1000 | 177 | 0.66 | 0.66 | 0.78 | 0.59 | 0.49 | 0.69 |
| 1000-3000 | 135 | 0.44 | 0.48 | 0.71 | 0.38 | 0.32 | 0.67 |
| over 3000 | 55 | 0.38 | 0.40 | 0.65 | 0.40 | 0.31 | 0.54 |
- 190 of 461 gold пункты (41%) are over 1,000 chars and are found in the vector top 30 about 0.4 of the time, against about 0.65 for shorter ones.
- Candidate fix: split long пункты into search pieces (the chunker's existing #n pieces, MAX_CHARS 6000 to about 1000) with the citation unchanged. Not proven: long пункты may be harder for other reasons.

## R19-4 Why earlier experiments did not raise F1 (from eval/golden/LOG.md)
- Seven paid experiments targeted G (18 items) and F (24 items); the largest loss (gold never reaching the answer step) got two neighbour experiments.
- The free win (kw:vec 1:3: top 8 before rerank 0.425 to 0.548) was never applied in app/retrieval.py.
- Prompt rules made the yes/no decisions and swung between over- and under-firing.
- Pass bars used 30-item samples ("others lose at most 1"), inside the noise; the answer check passed on 54 items and failed on 112.

## R19-5 Running: three-way local embedding test (bge-m3, free)
A: today's chunks. B: path gets the Russian title (added to 9,614 chunks) and the annex name (8,199 of 9,938 annex chunks). C: as B with long пункты split at 1,000 chars (29,899 pieces). Chunk IDs of A and B match exactly. Results to follow.

## R19-6 Code changes made on 15 Nov (uncommitted) and first proof
- Staged search in the app: app/config.py (weights 1:3, depth 200, wide pool 150, in-act search 3 acts x 20, local reranker settings), app/retrieval.py (search, rank, documents), app/rag/rerank_local.py (bge-reranker-v2-m3, loaded on first use), one-line changes in app/db.py and app/graph.py. Duplicates are removed before the cut.
- Not changed: the LLM reranker prompt ("at most 8"). Empty slots are now filled in cross-encoder order. "Exactly 8" is left for the paid run.
- Measuring tools: eval/stats.py (clustered and paired SE), eval/stages.py (stage recall of a saved run), `python -m eval.tune_retrieval app FINAL.jsonl` (the app's real search code on cached vectors).
- Tests: tests/ with pytest, 24 offline tests (`.venv/bin/python -m pytest`); requirements.txt gained torch and sentence-transformers, requirements-dev.txt has pytest.
- App search code with the cross-encoder off, 175 dev items, against the old 1:1 pool: gold @30 0.636 to 0.673 (+0.037 ±0.017, CI 0.004 to 0.071); gold @8 0.425 to 0.537 (+0.113 ±0.024, CI 0.066 to 0.160).
- Pending when written: the three-way embedding test (results land in the job tmp folder: emb/result.txt) and the same app check with the cross-encoder on (app_check.txt). Expected from R19-2: pool @30 about 0.775.
- Next: read those two results; decide chunk text and long-пункт split; then one paid dev run for the combined change (cost estimate and approval first).

## R20 Mentor ideas and the plan (15 Nov)
Results that came in after R19-6:
- R19-5 embedding test, vector search only, 175 dev items, gold @30: OpenAI 3-large 0.655; bge-m3 on today's chunks 0.695 (+0.040 ±0.033); bge-m3 with Russian title and annex name 0.734 (+0.079 ±0.031); with long пункты split 0.725. Title and annex name: +0.039 ±0.019 (CI +0.002 to +0.076). Split: -0.009 ±0.013, no gain. Caveat: the OpenAI vectors were made before the title change, so "bge-m3 beats OpenAI" is not proven; fair test pending (OpenAI re-embed of the new paths, $1.30, approved).
- App check, cross-encoder on, 175 dev items: gold @30 0.636 to 0.772 (+0.136 ±0.027); gold @8 0.425 to 0.611 (+0.186 ±0.035).
- Applied: ingest/chunker.py adds Russian title and annex name (output identical to test variant B); database has the new paths; embedding_bge filled from the saved B vectors; settings switch the embedding model (EMBED_PROVIDER, EMBED_MODEL, EMBED_DIMENSIONS, EMBED_COLUMN). Old paths saved in the job tmp folder (paths-before.tsv).

The mentor suggested a larger top K, LangChain/LangGraph templates, better query rewriting, checking the Postgres structure and other chunking. Assessment:
1. Larger top K: partly right. The answer step sees 8 пункты; gold @8 0.611 vs @30 0.772, so gold sits just below the cut. Risk: in the baseline, 36 gold пункты were already in the top 8 and not cited, so a bigger K raises recall but can lower precision. Free test: gold @8, 10, 12, 15 from the saved app runs; only a paid run shows the F1 effect.
2. "Right act, wrong chunk": the in-act search (top 3 acts) is the fix, in the code and measured (pool @30 0.775). A bigger K helps on top of it.
3. Templates: semantic cache, tool routing and sub-agents do not fit. Corrective RAG / Self-RAG graders = our answer checks v1 to v4, which all failed: skip. Prompt optimizers (Promptim, LangMem) need many paid runs and would overfit 175 items: skip for now. Dynamic few-shot examples for the citing step: one try at the paid stage, examples from dev, checked on val.
4. Query rewriting: two clarification versions and the multi-part split gave no gain. HyDE needs an LLM call (paid). Low priority.
5. Postgres structure: HNSW is approximate and can silently miss rows; free test = HNSW vs exact search on dev (about 10 min). Keyword side uses ts_rank_cd without IDF, one reason keywords alone score 0.199.
6. Chunking: we split by пункт (the law's structure and the citation unit), not semantic chunking. Recursive character splitting would break citation IDs; long-пункт split gave nothing; titles helped. Mostly done.
Other free ideas: bge-m3 sparse vectors as the keyword side (rarity built in, same model); learned fusion (measured 0.796 @30 vs 0.775, needs a small weights file).

Order: free checks first, paid run last.
1. HNSW vs exact search (about 10 min).
2. Gold @8 to @15 from the saved runs (seconds).
3. Fair bge-m3 vs OpenAI on the new paths (running checks plus the $1.30 re-embed).
4. bge-m3 sparse as the keyword side (about 1 h of work plus a free check).
5. One paid dev run with the best setup and the best K (cost estimate first).

## R21 Results of 15 Nov: bge-m3 vs OpenAI, and the paid K=12 dev run

Gold recall of the full app pipeline on dev (175 items with gold, 107 groups, offline, paired SE by group):

| K | bge-m3 | OpenAI, old paths | OpenAI, new paths | bge-m3 minus new | new minus old |
|---|---|---|---|---|---|
| 8 | 0.641 | 0.635 | 0.631 | +0.009 ±0.021 | -0.003 ±0.009 |
| 12 | 0.706 | 0.693 | 0.688 | +0.018 ±0.019 | -0.006 ±0.008 |
| 15 | 0.728 | 0.724 | 0.717 | +0.010 ±0.020 | -0.006 ±0.010 |
| 30 | 0.797 | 0.787 | 0.781 | +0.016 ±0.023 | -0.005 ±0.012 |

- The embedding model makes no difference once keywords, in-act search and the cross-encoder are added. The $1.30 re-embed on the new paths changed nothing, so the morning gain (0.611 to 0.635 @8) came from the path text on the keyword and reranker side.

Paid dev run: TOP_K=12, EMBED_COLUMN=embedding_large_v2, local cross-encoder on, gpt-4.1-mini. 217 items, measured cost $1.152 (2,647,751 input + 58,084 output tokens). Output `eval/score-dev-k12.jsonl`. Paired with `eval/runs/score-dev-baseline.jsonl` (same items, same gold, 122 groups):

| metric | K=12 run | baseline | difference (95% CI) |
|---|---|---|---|
| citation F1 | 0.519 | 0.462 | +0.056 ±0.026 (0.005 to 0.108) |
| recall | 0.555 | 0.469 | +0.087 ±0.027 (0.034 to 0.139) |
| precision | 0.535 | 0.510 | +0.025 ±0.027 (-0.028 to 0.078) |
| status right | 0.843 | 0.825 | +0.018 ±0.016 |

- First end-to-end gain beyond noise. It combines everything since the baseline (new chunk paths, staged search, local cross-encoder, K 8 to 12), so K's own share is not separated.
- By type, F1 rises most for F (0.250 to 0.417), E (0.426 to 0.557) and C (0.395 to 0.487); D drops (0.629 to 0.574, n=23, within noise). G stays 0.
- Next: confirm on val before making K=12 the default; the reranker now runs on Modal (`RERANK_BACKEND=modal`, scores equal to local within 0.001).

Val confirmation (69 items, 65 groups; reranker on Modal). New setup (TOP_K=12, cross-encoder) vs old style (TOP_K=8, cross-encoder off), same chunks and vectors. Cost $0.352 + $0.269. Outputs `eval/runs/score-val-k12.jsonl`, `eval/runs/score-val-k8-norerank.jsonl`.

| metric | new | old style | difference (95% CI) |
|---|---|---|---|
| citation F1 | 0.516 | 0.460 | +0.056 ±0.040 (-0.022 to 0.134) |
| recall | 0.545 | 0.473 | +0.072 ±0.042 |
| precision | 0.563 | 0.513 | +0.051 ±0.046 |
| status right | 0.812 | 0.826 | -0.014 ±0.025 |
| gold reaching answer | 0.712 | 0.612 | +0.099 ±0.044 (0.013 to 0.185) |

- Same gain as dev (+0.056), but 69 items are too few for it to clear noise alone. Retrieval gain is significant on val too.
- Type D falls on both splits (dev 0.629 to 0.574, val 0.848 to 0.717, n=7): small samples, but the same direction twice; worth a look.

## R22 Number questions (type D): long пункты read in windows (15 Nov)

Why D fell: of 11 D losses across dev and val, 6 were extra citations next to the right one, 2 were numbers buried in long table parts (about 6,000 characters each, while the cross-encoder reads about 512 tokens and the LLM reranker the first 500 characters), 3 were near-duplicate or competing пункты. 1,776 of 17,207 chunks are longer than 2,000 characters.

Change: the cross-encoder scores long пункты in overlapping windows of RERANK_WINDOW_CHARS (1500, half-window step) and keeps the best window's score. Free dev check, full app pipeline, reranker on Modal, paired by group:

| set | K | off | windows | difference (95% CI) |
|---|---|---|---|---|
| all (175) | 8 | 0.631 | 0.657 | +0.026 ±0.011 (0.005 to 0.047) |
| all | 12 | 0.688 | 0.717 | +0.029 ±0.011 (0.008 to 0.051) |
| all | 30 | 0.781 | 0.795 | +0.014 ±0.007 (0.001 to 0.027) |
| D (23) | 8 | 0.674 | 0.761 | +0.087 ±0.044 |
| D | 12 | 0.710 | 0.775 | +0.065 ±0.042 |

- Beyond noise on all items at every K; D gains most, as expected. Made the default (RERANK_WINDOW_CHARS=1500, TOP_K=12). Its F1 effect is not yet measured: it goes into the next paid run.
- Next: show the LLM reranker the best window instead of the first 500 characters; a citing rule (cite only the пункт holding the number, nothing when not found). Both need a paid check.

## R23 Free full-pipeline audit (15-16 Nov, dev, no paid calls)

Stage recall of the paid K=12 run (eval/stages.py): candidate pool (30) 0.783, shown (12) 0.735, cited 0.631, F1 0.519. F1 lost to a wrong status: 0.157 (dev; mostly G answered instead of asking, and F answered instead of not found); lost with the right status: 0.325.

Per gold пункт (461 on dev, raw question, windows on, Modal reranker):

| where | share |
|---|---|
| in the top 30 | 0.705 |
| never in the search pool, but its act is in the top 30 | 0.128 |
| never in the search pool, act missed too | 0.091 |
| in the pool, reranked below 30 (mostly ranks 30 to 60) | 0.076 |
| missing from the database | 0 |

- Postgres: HNSW returns exactly what exact search returns (0 of 461 gold differ in the top 200); the ef_search setting already covers the depth. No dead rows, every vector filled. Unused: the `embedding` column and its 322 MB index (0 scans). Bug: a question with no word of 2+ letters sends `''` to to_tsquery, a syntax error (seen in the server log).
- Sides alone: vector side finds 0.618 of gold in its top 50 and 0.772 in 200; keyword side 0.21 and 0.436. The keyword side is the weak half.
- Long пункты: with windows, пункты over 2,000 characters reach the top 30 about as often as short ones (0.66 vs 0.71).
- Deeper in-act search (5 acts x 50 rows instead of 3 x 20): gold @30 +0.019 ±0.008 (beyond noise), @12 +0.001 (none). More gold enters the pool, the cross-encoder does not lift it into the top 12.

Offline F1 checks on the saved dev and val answers (no LLM):
- Capping citations at 1 to 4 lowers F1 at every cap (cap 4: -0.006 dev); the citation count is not the problem.
- A cross-encoder citation filter (drop weak cited пункты, add strong uncited ones), tuned on dev: best +0.001 dev, -0.002 val. Wrong citations look as relevant to the question as right ones (median score 0.38 vs 0.65, wide overlap).
- Cross-encoder top score as the not-found gate: AUC 0.70 dev, 0.70 val (vector gate 0.70, 0.65); every threshold lowers dev F1. F items are near misses by design; a score cannot separate them.
- Keyword search inside the 3 best acts (20 or 50 extra rows each, on top of the vector rows): gold @12 -0.005 / -0.008, @30 +0.003 / +0.007, all within noise. Not kept. With deeper in-act vector search (+0.019 @30, 0 @12) this shows the in-act misses are a ranking problem: the extra gold enters the pool but the cross-encoder does not rate it as relevant to the question.
- Of the 136 dev gold пункты that miss the top 30, 22 are within 2 пункты of a top-12 hit in the same section (15 at distance 1). Neighbours added to the answer context would reach them (R18-3), but that needs a paid run to measure.

# Round 24: Research on the ranking bottleneck, before new experiments (16 Nov)

Why this round: R23 showed the misses are a ranking problem (gold enters the pool, is not rated relevant), citing loses 10 points, and wrong status costs 0.157 F1. Sources read on exactly these.

## R24-1 Set selection instead of ranking (SetR, Lee et al., ACL 2025, 2507.06838, read method, results, ablations)
- Rerankers score each passage alone, so a supporting passage that does not look like the question loses. SetR asks the LLM to (1) list the information the question needs, (2) find passages for each need, (3) return a set with no size limit.
- Zero-shot GPT-4o with this prompt: HotpotQA F1 40.49 vs RankGPT 34.45 and bge-reranker-large 33.24; 2Wiki 31.09 vs 28.06; MuSiQue 16.91 vs 13.25. It selects 2.5 to 3.4 passages against 5. Listing the needs matters: plain "think step by step" was worse than no reasoning (45.26 vs 46.20 on MultiHopRAG), needs-first was best (47.14).
- Our case: our LLM reranker returns about 4 IDs ranked one by one from 500-character snippets. A needs-first set prompt is the closest published fix for "supporting пункт not rated relevant". Prompt change, so a paid check. https://arxiv.org/abs/2507.06838

## R24-2 Does statute structure help? (NeurIPS 2026, Sri Lankan conveyancing, abstract read)
- 4,557 sections, 6,346 typed edges (definitions, exceptions, cross-references), 50 exam questions. Metric: every needed section found in the top 20. Hybrid BM25 + dense 0.344, structure-aware graph retriever 0.312; interval includes zero. No system completes a question needing 4+ sections. Only 2 missed sections were reachable by an edge from a retrieved seed.
- Our case: do not build a cross-reference graph; the missing пункты are usually not linked by an explicit reference. Matches our 5+ gold items (recall 0.38). https://neurips.cc/virtual/2026/162712

## R24-3 Neighbours and segment assembly (RSE write-ups, MacRAG 2505.06569 abstract, SAGE 2503.01713 abstract)
- Relevant chunks cluster inside a document; merging neighbours of strong hits is the standard fix. MacRAG scores a document by the max of its chunk reranker scores. SAGE cuts the list where the reranker score drops sharply instead of a fixed k.
- No source reports recall or precision for neighbour assembly. Our own numbers: 22 of 136 missed gold sit within 2 пункты of a top-12 hit; R18-3 simulated 0.614 to 0.655 with ±1. An earlier paid neighbour test raised recall, not F1 (the generator cited the noise), so neighbours must come with a stricter citing rule.

## R24-4 Citations (2410.11217, CiteEval ACL 2025 2506.01829, both from search summaries)
- For a model that cites well, adding or filtering citations after generation is worse than citing during generation, on both citation recall and precision. NLI-style checks of a cited passage against the sentence miss valid support.
- Our case: agrees with two failed post-hoc filters (R19-2, R23). The precision fix belongs in the answer prompt (generation time), not in a filter.

## R24-5 Abstention (Sufficient Context, Joren et al., ICLR 2025, read earlier in R9; Google blog re-read)
- Retrieval makes a model less willing to abstain. Their fix: a separate "is this context sufficient" rating by an LLM (93% agreement with humans) combined with the model's own confidence; 2 to 10% more correct answers among those given.
- Our case: scores cannot separate F (R17, R23). Only an LLM sufficiency check can, which is a paid call per question. Three earlier prompt attempts swung between over- and under-firing. Keep last.

## R24-6 Real BM25 in Postgres (pg_textsearch 1.0, Tiger Data, March 2026, docs summary)
- True BM25 index for Postgres 17 and 18, one text column per index with a text config (stemming by language; Russian not confirmed in what was read). Needs `shared_preload_libraries` and a server restart.
- Our case: keyword side finds 0.44 of gold in its top 200 against 0.77 for vectors. Test IDF first in Python on the stored lexemes (free, no server change); install the extension only if that wins.

## R24-7 Context-aware reranking
- No controlled study found of adding title or neighbour text to a cross-encoder's input. EBCAR (2510.13329) reranks on embeddings with document and position signals. So this is ours to measure: the candidate dump (CE score, hybrid rank, act, position for every dev candidate) lets score fusion be tested offline. R19-2 measured learned fusion at @12 0.668 to 0.689 on the old pipeline.

## Weaknesses and bugs still open (from code and saved runs)
1. `.env` has EMBED_COLUMN=embedding_large (old-path vectors); evaluated runs used embedding_large_v2. No measured score difference, but the app and the evals should use the same column.
2. The clarify route and the similarity gate never fired in 286 dev and val runs: every not_found came from the generator. Type G scores 0, type F 0.42.
3. The LLM reranker reads the first 500 characters of each candidate, not the window the cross-encoder found best.
4. The generator sees one piece of a split пункт; a table in 25 pieces shows 1 of 25.
5. `verify` checks that cited IDs exist, not that they support the sentence.
6. Offline checks search with the raw question, the app with the rewritten one; stage numbers differ slightly (pool 0.795 vs 0.783).
7. Questions needing 4+ пункты: no fix known in the literature either.
8. Act status and dates are not shown to the generator (as-of-date errors, R10).
9. Unused columns `embedding`, `embedding_large` and their indexes (about 450 MB).

## Plan, free first
1. Free: learned score fusion on the candidate dump (CE score, hybrid rank, act share, neighbour score), 5-fold by group; ship only if gold @12 beats noise.
2. Free: Python BM25 over the stored lexemes against ts_rank_cd for the keyword list.
3. Free: fix weakness 1 and 6 (config and eval alignment), no score change expected.
4. Paid, one run, only after 1 and 2 are settled: needs-first set selection prompt for the LLM reranker reading the best window, ±1 neighbours in the answer context, and the stricter citing rule. Screen on about 100 dev items first.

## R25 Fixes and free experiments after Round 24 (16 Nov, dev, no paid calls)

Baseline for all rows: full app pipeline with windows, gold @8 0.657, @12 0.717, @30 0.795 (175 items, paired by group).

| Change | @8 | @12 | @30 |
|---|---|---|---|
| Cross-encoder rank blended with search rank (RERANK_SEARCH_WEIGHT=0.3) | 0.691 (+0.034 ±0.012) | 0.735 (+0.018 ±0.009) | 0.795 (-0.001 ±0.005) |
| BM25 keyword list, kw:vec 1:3 | 0.655 (-0.002 ±0.010) | 0.724 (+0.007 ±0.011) | 0.803 (+0.007 ±0.011) |
| BM25 keyword list, kw:vec 2:3 | 0.663 (+0.006 ±0.015) | 0.714 (-0.003 ±0.016) | 0.815 (+0.019 ±0.016) |
| BM25 2:3 plus rank blending | 0.667 (+0.010 ±0.017) | 0.752 (+0.035 ±0.017) | 0.819 (+0.023 ±0.016) |

- Rank blending: final order by ln(1 + cross-encoder rank) + 0.3 * ln(1 + search rank). Found on the candidate dump (learned fusion, 5-fold by group: @8 +0.051 ±0.014, @12 +0.029 ±0.013; the one-weight rule keeps most of it and is flat between 0.15 and 0.5). Kept as the default.
- BM25 (idf and length normalisation from the stored lexemes, tested in Python and then as SQL over derived tables): the keyword list alone improves a lot (gold in its top 50: 0.256 to 0.572; top 200: 0.471 to 0.695) and the fused pool before the reranker gains +0.041 ±0.015 at 150. After the cross-encoder nothing beats noise, and on top of rank blending it adds @12 +0.017 ±0.015, @8 -0.023 ±0.018. Queries took 0.8 to 8 s. Not kept; code and tables removed. Worth a retry if the reranker stage changes.
- LLM reranker snippet: the cross-encoder's best window (up to 1,500 characters) now reaches the LLM reranker instead of the first 500 characters of the пункт. 56% of candidates are longer than 500 characters. Prompt grows from about 4,700 to 8,800 tokens per question (about +$0.0016). F1 effect not measured yet (paid).
- `.env` EMBED_COLUMN now embedding_large_v2, the column every evaluated run used.

## R26 Ranking re-tune, miss analysis and answer-step switches (16 Nov, dev)

Ranking, free, full app pipeline on 175 dev items, paired against rank blending 0.3 (gold recall):
- Neighbour bonus (span 2, weight 1): @8 +0.012 ±0.007, @12 -0.002 ±0.007. Noise, stays off.
- Window 1000 chars: @12 -0.001 ±0.002. No change, stays 1500.
- Wide pool 150 to 250: @12 +0.013 ±0.009, @30 +0.030 ±0.010.
- In-act search 3x20 to 5x50: @12 +0.014 ±0.008, @30 +0.021 ±0.008 (clean rerun identical).
- Both together: @8 +0.011 ±0.012, @12 +0.025 ±0.011, @30 +0.041 ±0.012. Beyond noise at @12. Speed test pending before it becomes default.

Miss analysis (free), 173 gold пункты missing from the top 12: act not in top 12 33.5%, neighbour within 2 of a hit 23%,
same section further away 17%, same act other section 19%, referenced by number in a hit 3.5% (1-hop 7, 2-hop 2 more),
opening пункт 1.7%, definition 1.7%. None of the 59 other-act misses is named by "статья N" in a hit; 6 are loosely named
by act title. Reference graph, glossary and chapeau pulling reach at most about 15 of 173: not built.

Citing ceiling (saved paid dev K=12 run, 175 items with gold): actual F1 0.586 ±0.029, perfect citing from the same 12
0.784 ±0.026, lost in citing 0.198 ±0.025. Retrieval and citing lose about the same.

Answer-step switches, paid ($1.80), 100 dev items, fixed context (eval.score run --fixed: each question gets the 12 пункты
of eval/score-dev-k12.jsonl; 20 questions per arm were not in that run and used real search). Baseline F1 0.511 ±0.042.
- ANSWER_CHECK (sufficient / ambiguous_query / not_in_context): +0.034 ±0.034. G 0.00 to 0.40 (4 of 10 ask back).
  Costs: 3 F items ask back instead of not found, 2 answerable items ask back.
- CITE_RULE=strict: +0.010 ±0.017. Noise.
- CITE_QUOTES (quote-before-cite, verify checks quotes): -0.043 ±0.025. 19 answerable items became not_found after
  failed quote checks (24 verify retries). The verify rejection, not necessarily the idea, caused the loss.
- ANSWER_NEIGHBOURS=1 as context only: -0.036 ±0.022. Model cited context-only пункты, 14 answers lost the same way.

## R27 Research round: why citation precision is low, and what can still raise F1 (16 Nov, free)

Papers read:
- LaborBench / STARA (2026, arXiv 2603.03300): statute questions across 50 states. STARA classifies each candidate
  provision with an LLM, then answers with direct citations. F1 0.67 (generic RAG) to 0.81. After correcting provisions
  missing from the official ground truth: 0.91. Lessons: per-provision relevance judgement beats similarity ranking;
  the gold itself was incomplete.
- Generation-time vs post-hoc citation (NeurIPS 2025 workshop, arXiv 2509.21557): post-hoc citing (answer first, attach
  citations with retrieval and a cross-encoder) gave more coverage; generation-time gave higher precision.
- SetR (ACL 2025, R24-1): set selection by listing information needs; gains on multi-hop sets.

Free checks on saved runs:
- Post-hoc citing with our cross-encoder (score every answer part against the 12 shown пункты), dev K=12 run, 217 items,
  paired against the model's own citations: top-1 only -0.036 ±0.011; model cites + top-1 -0.006 ±0.002; model cites
  inside cross-encoder top 3 0.000 ±0.004. The cross-encoder is no better than gpt-4.1-mini at attaching citations.
- Citation count (fixed-context baseline): 1 citation precision 0.85; 2 citations 0.55; 5+ citations 0.35. The loss is
  in multi-пункт questions.
- Gold completeness: the earlier blind review of all 204 extra citations of the dev baseline (equivalents-dev.jsonl)
  judged 41 extra-valid and 3 equivalent (22%). Counting them: baseline F1 0.462 to 0.506. On the K=12 run only 91 of
  235 extras are judged; counting those: 0.519 to 0.549. Part of the low precision is incomplete gold, as in STARA.

Ranked next steps:
1. Finish judging the 144 unjudged extra citations of the K=12 run and decide whether dev gold takes judged-valid
   extras (pooled judging, standard in IR evaluation). Free. This changes the measurement, not the system, and must be
   reported as such; test gold stays frozen.
2. ANSWER_CHECK: keep; one prompt line to separate "not in documents" from "ask back" (2 F items lost). Fixed context,
   about $0.34.
3. Per-пункт legal relevance judgement for multi-пункт questions (STARA-style classification or SetR). Needs a run
   through the LLM reranker, about $0.85 on 100 items.

## Experiment ledger, 15-16 Nov (what was tried, what worked, what did not)

| Experiment | Cost | Result | Kept? |
|---|---|---|---|
| bge-m3 vs OpenAI vectors on the full pipeline | free + $1.30 re-embed | tie at every K | no switch needed |
| Re-embed OpenAI on new chunk paths | $1.30 | no change vs old-path vectors | column kept, no effect |
| Staged search + cross-encoder + K=12 (paid dev) | $1.15 | F1 0.462 to 0.519, +0.056 ±0.026 | yes (commit 0814000) |
| Same on val | $0.62 | F1 +0.056 ±0.040, retrieval +0.099 beyond noise | yes |
| Cross-encoder windows of 1500 chars for long пункты | free | gold @12 +0.029 ±0.011, type D +0.065 | yes (default) |
| Reranker on Modal GPU | Modal credit ($0.53) | scores equal to local within 0.001 | yes (RERANK_BACKEND=modal) |
| Citation caps 1 to 4 | free, offline | F1 lower at every cap | no |
| Cross-encoder citation filter | free, offline | +0.001 dev, -0.002 val | no |
| Cross-encoder score as not-found gate | free, offline | F1 lower at every threshold | no |
| Deeper in-act vector search (5x50) | free | @30 +0.019, @12 0 | no |
| Keyword search inside best acts (20, 50 rows) | free | @12 -0.005 / -0.008, within noise | no, code removed |
| Empty tsquery fix | free | removes a Postgres error on word-less questions | yes, uncommitted |
| Learned score fusion on the candidate dump (5-fold) | free | gold @8 +0.051 ±0.014, @12 +0.029 ±0.013 | led to the next row |
| Cross-encoder rank blended with search rank (0.3) | free | gold @8 +0.034 ±0.012, @12 +0.018 ±0.009 | yes (default) |
| BM25 keyword ranking (Python, then SQL tables) | free | keyword list far better, top 12 after reranker within noise | no, code and tables removed |
| LLM reranker reads the best window, 1,500 chars | free to build | not measured, needs a paid run | built, uncommitted |
| .env vector column aligned with evaluated runs | free | config bug fixed | yes |
| Neighbour bonus in reranker order (span 2, weight 1) | free | @12 -0.002 ±0.007 | no |
| Rerank window 1000 chars | free | @12 -0.001 ±0.002 | no |
| Wide pool 250 + in-act 5x50 | free | gold @12 +0.025 ±0.011, @30 +0.041 ±0.012 | pending speed test |
| Reference / definition / chapeau miss analysis | free | at most ~15 of 173 misses reachable | not built |
| Fixed-context eval mode (score.py --fixed) | free to build | prompt arms pay only for the answer step | yes, uncommitted |
| Sufficiency check (ANSWER_CHECK) | paid, fixed context | F1 +0.034 ±0.034, G 0 to 0.40 | candidate, off |
| Strict citing rule | paid, fixed context | F1 +0.010 ±0.017 | no |
| Quote-before-cite | paid, fixed context | F1 -0.043 ±0.025, 19 answers lost in verify | no, verify too strict |
| Neighbours as context only | paid, fixed context | F1 -0.036 ±0.022, 14 answers lost in verify | no |
| Gentler quote check (ellipsis, 80% words, exact numbers, bracketed IDs) | free, cache replay | quote arm -0.052 to +0.009 ±0.013 vs baseline (87 items) | fix kept, quotes stay off |
| Pool 250 + in-act 5x50 as default | free | +0.025 ±0.011 gold @12; search + rerank 2.9s to 5.8s median | yes (default) |
| Focused citing rule (one пункт per fact) | paid, fixed context ($0.34) | F1 -0.024 ±0.022; precision 0.49 to 0.53, recall 0.50 to 0.44 | no |
| Focused citing + sufficiency check | paid, fixed context ($0.34) | F1 +0.006 ±0.039 (check alone +0.034) | no |
| Number boost (questions with digits) | free | 20 of 175 questions; 0 helped, 1 hurt | no |
| Keep only the main act's citations | free, on saved runs | F1 -0.033 ±0.010 (74 dev items need several acts) | no |
| Pool 200 + in-act 5x30 | free | vs 250 + 5x50: @12 -0.013, @30 -0.022 | no |
| Post-hoc citing with the cross-encoder (7 rules) | free, saved K=12 run | best 0.000 ±0.004, top-1 only -0.036 | no |
| Count judged-valid extra citations (pooled gold) | free | baseline 0.462 to 0.506; K=12 0.519 to 0.549 (91 of 235 judged) | measurement question, pending decision |
| Citation judge, gpt-4.1-mini, per answer ($0.16) | paid | keep/drop agreement 69%, F1 -0.003 to -0.011 | no |
| Answer decision "decide" wording, fixed context, 94 dev items (about $0.32, credits ran out at 94) | paid | +0.063 ±0.028 vs base, but the wording held details from dev questions (leak), so the number is void | rerun clean wording |
| HyDE search, mix of question and made-up пункт vectors (175 dev, search only, $0.07) | paid | top 30 +0.019 ±0.009 (low +0.0003), found +0.027 ±0.012 | borderline pass; dropped by user decision (16 Nov) |
| Free retrieval/citing probes (dedupe, act-first, split ceiling, rank filters) | free | all at or below 0 except split ceiling +0.011 | no |
| Hand-judged acceptable citations, all dev extras judged (precision only) | free | K=12 0.519 to 0.553 (+0.034 ±0.007); check arm vs base +0.042 ±0.035 | scoring option `--acceptable`, 11 gold questions flagged |

## R28. Golden fix: every dev extra citation judged (16 Nov)

Every пункт any dev run cited outside the gold (answers with the right status) now has a hand label with a reason in `eval/golden/equivalents-dev.jsonl`. New today: 204 citations in 93 questions, from the K=12 run and the paid fixed-context arms. Labels: extra-valid 42, partial 63, no 99 (earlier batch: extra-valid 41, same 3, partial 1, no 159). Bar for extra-valid: a lawyer would accept it as support for the answer (same rule restated in another act, an amendment that changes the gold text, the other half of a two-part question).

Scoring: `python -m eval.score report RUN.jsonl --acceptable eval/golden/equivalents-dev.jsonl` adds a `valid` line. extra-valid counts as a hit for precision only; recall stays on the original gold; `same` also covers the gold id it stands for. Partial and no count as wrong. This differs from R27 pooled gold, which added valid extras to the gold set (that moved recall too), so the numbers are not comparable.

| run | n | F1 strict | F1 valid | F1 if partial also counted | precision strict to valid |
| --- | --- | --- | --- | --- | --- |
| baseline | 217 | 0.462 | 0.486 | 0.487 | 0.51 to 0.57 |
| K=12 (current default) | 217 | 0.519 | 0.553 | 0.571 | 0.53 to 0.61 |
| fixed base | 100 | 0.511 | 0.543 | 0.559 | 0.52 to 0.60 |
| fixed check | 100 | 0.545 | 0.584 | 0.598 | 0.55 to 0.64 |
| fixed strict | 100 | 0.521 | 0.544 | 0.555 | 0.57 to 0.65 |
| fixed focused+check | 100 | 0.517 | 0.548 | 0.562 | 0.56 to 0.64 |

K=12 valid minus strict: +0.034 ±0.007 (217 items, 122 groups). Check vs base: strict +0.034 ±0.034, valid +0.042 ±0.035. The ranking of arms does not change; the scoring fix lifts every arm by about 0.02 to 0.04. Even counting partial citations, K=12 stays under 0.6.

Flag check (same day, owner said: fix gold as we find problems, no API calls). 6 flags were wrong: s0-14, s1-a15, s2-b24, s2-c25, s2-d24, s3-a11 are type H, and score.py scores only the last turn, so gold for the last turn alone is right. s2-a16 is right (lex-6334883/main/p-3 holds the 90-day car fee in its 3¹ part). s2-b14 is right (st-95 backs labeling in a customs warehouse). s3-a20 is right (the 2023 amendment changes the vet certificate stage, not the pedigree certificate). s1-b10 is right (the 2022 list has no autoclave line). 4 labels that counted a turn-1 answer on type H were moved to partial.

Fixed: s1-b12. The gold answer said the pharma exemption ended on 1 Jan 2022, but decree 519 of 21 Sep 2022 (lex-6201435) extends duty exemption to 1 Jan 2028, including retail pharmacies importing for in-pharmacy preparation. Gold is now lex-6201435/main/p-1, main/p-2, pril-1, reference answer rewritten.

`report --golden eval/golden/dev.jsonl` rescores old runs against the current gold. K=12: strict 0.519, gold fixed 0.522, gold fixed + valid 0.557. Baseline: 0.462, 0.460, 0.484.

## R29 Free retrieval and citing ideas after the golden fix (16 Nov, dev, $0)

Scored against the fixed gold (K=12 run 217 items, saved 30-pool of the current default 175 items), paired by group.
- Collapse near-identical пункты from different acts (3-word shingle containment), keep the best ranked copy: F1 -0.001 (0.8) to -0.007 (0.5); only 1 to 7 wrong citations are copies of a gold пункт. On the pool: @12 -0.004 (0.8), -0.022 ±0.011 (0.6); @30 -0.008 to -0.027 (copies of gold get dropped). No.
- Act-first order (top 1, 2 or 3 acts' пункты moved to the front): @12 -0.029, -0.025, -0.010; @30 unchanged. No.
- Cross-references: already measured in R26 (at most about 15 of 173 misses reachable). Not built.
- Split пункты: gold shown whole is cited 85% (243 of 285), shown split 33% (4 of 12). Ceiling if every shown split gold were cited: +0.011 ±0.005. Too small for a paid test.
- Rank filters on saved citations: keep cites within top 3/5/8 shown -0.012/-0.007/-0.004; cap at 1/2/3 cites by rank -0.072/-0.019/-0.004. No.
Conclusion: shown gold is already cited 85% of the time; the loss is extra wrong cites, and rank or text overlap cannot tell them apart. Next step needs a meaning check per cited пункт (paid).


## R30 Citation judge, built offline (16 Nov, not run)

`eval/cite_judge.py`: one gpt-4.1-mini call per answered item labels every cited пункт NECESSARY, REDUNDANT, PARTIAL or WRONG (user's question, rewritten question, the answer split at its citation markers, cited пункт text up to 3,000 chars). `report` compares with hand labels (gold cited = NECESSARY, equivalents-dev extra-valid = NECESSARY, same = REDUNDANT, partial = PARTIAL, no = WRONG) and scores F1 after dropping WRONG, WRONG+PARTIAL, or all but NECESSARY. Offline test in tests/test_cite_judge.py.
Dry run on the K=12 dev run: 173 calls, 480 citations, 255,568 input tokens, about $0.13. Hand labels cover all 480: NECESSARY 308, WRONG 126, PARTIAL 45, REDUNDANT 1 (hand labels hardly mark redundancy, so REDUNDANT agreement cannot be measured).
Side finding while building it: the rewrite step can drop a key detail. s3-a01 asks about a shipment abroad ("отгрузку за рубеж"); the rewritten question has no export word, and the answer cites the import instruction. To check: how often the rewrite loses direction, regime or goods type.
Result (run 16 Nov, measured $0.158, 173 calls): the judge does not separate wrong citations. Hand WRONG 126: judge says NECESSARY 80, REDUNDANT 6, PARTIAL 35, WRONG 5. Hand NECESSARY 308: judge keeps 272, drops 36. Keep/drop agreement 69%. F1 (fixed gold, 217): drop WRONG -0.009 ±0.006, drop WRONG+PARTIAL -0.003 ±0.009, keep NECESSARY only -0.011 ±0.010. Spot check of 10 disagreements: the judge checks whether the пункт matches the answer sentence and explains it away ("пункт объясняет цель..."), while the hand label checks it against the question (other procedure, other act, general term instead of the asked one). The same model that cited the пункт agrees with itself. One hand label was wrong (s2-a25 lex-5980252/pril-1/p-5 is valid; the review had shown it cut at 500 chars) and was fixed.

## R31 Where the F1 goes (16 Nov, dev, K=12 run, fixed gold, $0)

Dev F1 0.522 (217 items). Split:
- Status: 34 wrong-status items score 0. Of 42 F/G items (not in documents, ambiguous) only 10 are right: 17 G answered, 1 G not_found, 14 F answered. About 0.15 of F1, the largest single leak. Answerable with wrong status: 2.
- Answerable items with the right status (173): F1 0.597, precision 0.62, recall 0.64.
- Citing: shown gold is cited 85%; the loss is extra wrong citations (R29, R30: rank filters and a gpt-4.1-mini judge do not separate them).
- Search: about 27% of gold пункты never reach the 12 shown.
Model question (web check 16 Nov): no trusted citation leaderboard; Legal RAG Bench (arXiv 2603.01710) finds retrieval dominates and the LLM has a moderate effect. Translating the corpus to English: not recommended (Russian is high-resource; legal term errors; citations must map back).
Order of work: answer / clarify / not-found decision, then citation precision, then search.

## R32 Answer decision rewritten: is the fact stated, then does it depend on the case (16 Nov, dev, fixed context, paid)

Why: in the R26 check run, 3 F items got a clarification although no case had the asked fee or date, and 6 of 10 G items were answered by guessing the usual case. New wording `FOUND_RULES["decide"]` (switch `CHECK_RULE=decide` with `ANSWER_CHECK=1`): a) is the exact thing asked stated for at least one case? no: not_in_context, never ask; b) does the answer differ by a case the user did not give? ask, do not guess or list every case; c) otherwise answer. Examples are generic, not dev items. Citation rule unchanged (minimal).
Run: 100 fixed-context dev items; OpenAI credits ran out after 94 (429 "no credits remaining"), so all arms are compared on the same 94 items, 57 groups.
- base F1 0.528, old check 0.551, decide 0.590.
- decide vs base +0.063 ±0.028 (95% CI 0.007 to 0.118): beats noise. decide vs old check +0.040 ±0.022 (CI -0.004 to 0.084): likely better, not yet proven.
- By type vs base: F 0.62 to 0.75, G 0.00 to 0.40, B 0.59 to 0.61, H 0.61 to 0.63, A 0.78 to 0.75, others within 0.03.
- Status: not_found right 6 of 8 (base 5, check 4); no F item asked back (check 3); G still 6 of 10 answered; answerable items wrongly stopped 3 (base 1, check 3).
Next: the remaining 6 answered G items; confirm on val before making it the default.
Leak found after the run (16 Nov): the wording held details taken from dev questions ("amount invested", "aircraft type", "who the person is", and a permit-fee example close to an F item). Removed; the parameter list is now generic (use, goods type, import/export/transit, regime, value or weight) and the only examples are the import/transit deadline and the giraffe duty, which match no golden question. The +0.063 above is on the leaky wording; the clean wording must be re-run on dev and confirmed on val.
Rule from now on: nothing from a golden question (words, details, examples) goes into a prompt.

## R33 HyDE: search with a made-up пункт in legal wording (16 Nov, dev 175 questions with gold, search only)

Why: gold пункты that search misses share fewer words with the question (median 0.18 of question stems) than found ones (0.29); 58% vs 27% share under 20%. Prompt `HYDE` (no examples, no golden details): one пункт in official Russian legal style, the law's terms, 2 to 4 sentences, no numbers, dates or act names. Script eval/hyde.py; the keyword side always gets the question; cross-encoder on Modal (batch 64 after the first 100 questions; scores unchanged by batch size). Cost: $0.06 chat + under $0.01 embeddings.
Per-question gold recall, paired vs base, clustered by group (107 groups):
- Found by search at all: base 0.915; hyde +0.024 ±0.013 (low -0.002); mix +0.027 ±0.012 (low +0.004).
- Top 30 after the cross-encoder: base 0.851; hyde +0.016 ±0.012 (low -0.006); mix +0.019 ±0.009 (low +0.0003). Gold пункты in the top 30: 352, 364, 363 of 462.
Verdict: mix (question vector plus made-up пункт vector, normalised) passes the agreed rule by a hair; the gain is small (+11 of 462 gold пункты in the top 30). Not wired into the app. Decision (16 Nov, user): not needed; dropped. Prompt and eval/hyde.py stay for the record, the app is unchanged.


## R34 Clean decide rerun (17 Nov, dev, fixed context, paid $0.37)

Why: the R32 gain (+0.063) was void because the prompt held dev details. Leak check before the run: the two prompt examples ("Какие сроки?" import vs transit; giraffe duty) match no dev or val question; test not read. User decision: vague questions get one clarifying question (ask back), not an answer for every case.
Rule set before the run: dev paired 95% CI above zero AND answerable items wrongly stopped at most base + 2; then val gain >= 0 and wrongly stopped at most base + 1.
Run: first 100 dev items, contexts from score-dev-k12.jsonl (about 20 rewritten questions not found there used real search in both arms). Files: eval/runs/score-dev-fixed-base.jsonl ($0.06), eval/runs/score-dev-fixed-decide-clean.jsonl ($0.31).
- F1 base 0.527, decide 0.591: +0.064 ±0.033 (95% CI 0.0005 to 0.128). Passes the first condition, only just.
- Status right 86 to 89 of 100. Vague (G) asked back 0 to 5 of 10, F1 0.00 to 0.50; not in documents (F) right 5 to 7 of 8, F1 0.62 to 0.88.
- Answerable items wrongly stopped 1 to 5 (3 asked back, 2 not found). Fails the second condition (allowed 3). A 0.78 to 0.72, H 0.63 to 0.56.
Verdict: dropped by the pre-set rule, val not run. The wording trades wrong answers on F/G for stopped answerable questions. Not re-tuned on dev.

## R35 decide2: use a case the question already gives (17 Nov, dev items 101-217, fixed context, paid $0.73)

Why: in R34 the 3 answerable items stopped by the prompt were false ask-backs (case already stated, same answer for every case, or invented cases). decide2 adds to rule b): use a stated or implied case, answer when every case has the same answer, never ask about cases the пункты do not distinguish; plus an invented contrast example ("Какие сроки при транзите?": sufficient). Tested on the 117 dev items the R34 analysis did not look at; same pre-set rule.
Files: eval/runs/score-dev2-fixed-base.jsonl ($0.29, cache missed), eval/runs/score-dev2-fixed-decide2.jsonl ($0.44). About 25 items used real search in both arms.
- F1 base 0.540, decide2 0.558: +0.018 ±0.017 (95% CI -0.015 to 0.051). Fails the first condition.
- Answerable items wrongly stopped 1 and 1 (same item s1-b08, not_found): passes the second.
- Status right 97 to 98 of 117. G asked back 0 to 1 of 8 (2 now not_found). F not found 5 of 16 in both: 11 F items still answered.
Verdict: not proven, dropped, val not run. The fix removed the false ask-backs but the model now almost never asks back, and not-in-documents questions are untouched on this half. Wording alone swings between asking too much (R34) and too little (R35).

## R36 Not-found questions the model answers (17 Nov, dev, $0)

14 of 24 dev F items are answered in the fixed-context base. Read all 14: in 12 the model gives a neighbouring fact (another procedure's deadline, another fee, a general rule) instead of the asked one; 1 says "not stated" but still answers (s3-m11); 1 is a gold error (s2-a17, fixed, see eval/golden/LOG.md). All-dev base F1 with the fixed gold: 0.536 ±0.026.
Four prompt wordings (F rule v1-v4, check, decide, decide2) have not fixed this without stopping answerable questions.

## R37 Cosine similarity vs F1 (17 Nov, dev, $0)

Question: where do failures sit by similarity score, and does the 0.45 gate (MIN_SIMILARITY, best cosine among retrieved hits) work? Raw-question vectors from eval/.query-vectors.json (the app gates on the rewritten question), text-embedding-3-large, F1 from score-dev-k12.jsonl with current gold. 175 answerable dev items; the 41 F and G items have no cached vector, so the gate on them is not measured here.
- Similarities are compressed: best match over the corpus 0.38 to 0.72 (median 0.56); best gold пункт median 0.533; no question reaches 0.75.
- F1 by gold similarity: below 0.45 n=20, F1 0.335 (13 below 0.5); 0.45-0.50 n=44, 0.517; 0.50-0.55 n=40, 0.594; 0.55-0.60 n=40, 0.685; 0.60-0.65 n=26, 0.716; 0.65+ n=5, 0.82. Questions whose gold is under 0.50 (64 of 175) hold 30 of the 52 failures (F1 < 0.5).
- Best-match similarity barely separates failures (median 0.551) from successes (0.565), so one threshold on it cannot flag a failing answer.
- Gate: 6 answerable questions have raw best similarity under 0.45, yet only 2 answerable items were stopped as not_found in the run (the rewrite lifts similarity).
Verdict: the loss is gold пункты worded unlike the question (low cosine), not the gate. Next: measure the gate on F/G (needs 41 question embeddings, under $0.001).
Superseded by R39 (same setup, 171 items after the gold filter; use R39's table).

## R38 "Name, then quote" check: offline count of judge traffic (17 Nov, dev, $0)

Saved fixed-context base answers (all 217 dev, current gold), 204 answered. For each, the best answer sentence's share of words found in the пункт it cites (the quoted() idea, applied to the paraphrased sentences as a proxy):
- Wrong answers to F and G are copied almost word for word from real пункты: median share 1.0, the same as correct answers. A quote-exists check flags them poorly: at cut 0.8 it sends 2 of 13 answered F and 4 of 17 answered G to a judge, but 27 of 174 answerable items.
- So the trigger must be "does the quote state the asked item", not "is the quote real". Questions asking a number, deadline, fee or amount (word list): 12 of 13 answered F, 7 of 17 answered G, 70 of 174 answerable. Routing only those to a judge means about 89 of 204 answered questions.
Plan, not built: the answer step first names the asked item and quotes the words that state it (one ID); code checks the quote with quoted(); a stronger judge model sees only number-asking questions: question, named item, quote, act title; it answers yes or no to "does this quote state the asked item for the user's case". No: not_found.

## R39 Failures by gold cosine, split into search and answer failures (17 Nov, dev, $0)

Same setup as R37 (raw-question vectors, text-embedding-3-large, best gold пункт cosine, F1 from score-dev-k12.jsonl with current gold), 171 answerable items with a cached vector. Failure = F1 < 0.5. Search failure = no gold пункт among the 12 shown; answer failure = gold shown, answer still fails.

| gold cosine | n | F1 | failures | rate | search | answer |
|---|---|---|---|---|---|---|
| under 0.45 | 24 | 0.34 | 15 | 62% | 9 | 6 |
| 0.45-0.50 | 40 | 0.56 | 13 | 32% | 6 | 7 |
| 0.50-0.55 | 39 | 0.56 | 11 | 28% | 1 | 10 |
| 0.55-0.60 | 38 | 0.71 | 7 | 18% | 0 | 7 |
| 0.60-0.65 | 25 | 0.72 | 3 | 12% | 0 | 3 |
| 0.65 and up | 5 | 0.82 | 0 | 0% | 0 | 0 |

49 failures: 16 search, 33 answer. Search failures sit only under 0.55 (15 of 16 under 0.50). From 0.50 up, 20 of 21 failures happen with the gold пункт in front of the model. The answer step is the larger lever; a better embedding model can reach at most the 16 search failures (and bge-m3 already tied 3-large, R21).
Gold per question (176 answerable dev): 1 пункт 61, 2: 48, 3: 29, 4 or more: 38. Hit@k (at least one gold пункт in the first k of the cross-encoder's 30, same 171 items): top 1 60%, top 3 75%, top 5 83%, top 12 89%, top 30 92%. By gold cosine, top 1 rises from 33% (under 0.45) to 80% (0.60 and up); top 5 from 58% to 97%.
Correction (same day): "answer failure" above counted a question as shown if any one gold пункт was shown. Split by how much gold reached the 12: of the 49 failures, 16 no gold shown, 25 some gold shown (search lost the rest; most questions need 2 or more пункты), 8 all gold shown (5 skipped a shown gold пункт, 2 cited it but added wrong extras, 1 wrong status). By cosine (no / some / all): under 0.45 9/5/1, 0.45-0.50 6/6/1, 0.50-0.55 1/7/3, 0.55-0.60 0/5/2, 0.60-0.65 0/2/1. Search, mostly incomplete gold for multi-пункт questions, is behind 41 of 49 failures; a larger answer model can reach at most 8. The gpt-4.1 answer-model test is not supported by this evidence.

## R40 Why gold пункты are not shown (17 Nov, dev, saved K=12 run, $0)

176 answerable dev items, 463 gold пункты, 165 not among the 12 shown. Each classified once, in this order:
| reason | missed | share | tried before |
|---|---|---|---|
| neighbour ±1 of a shown пункт (same article or annex) | 27 | 16% | twice; recall up, F1 not (model cited the extras) |
| neighbour ±2 | 14 | 8% | same |
| cross-referenced by a shown пункт (пункт / статья / приложение N in the same act) | 5 | 3% | |
| ranked 13 to 30 by the cross-encoder | 10 | 6% | |
| same act as a shown пункт, further away | 48 | 29% | deeper in-act search: @30 +0.019, @12 0 |
| other act | 61 | 37% | rule-based multi-part split: no gain |
74 of 176 items need пункты from 2+ acts (F1 0.531 vs 0.633 for one act); 52 of the 61 other-act misses are in them, and 32 of them miss a whole act. Next: LLM question decomposition, search only (eval/decompose.py).

## R41 LLM question decomposition, search only (17 Nov, dev 176 questions with gold, at most $0.05)

eval/decompose.py, prompt DECOMPOSE (general rules, no examples). gpt-4.1-mini splits the rewritten question into 1 to 3 search questions; each gets today's search and cross-encoder (Modal); lists merged round-robin to 30. 115 of 176 questions were split (the model splits most questions, as in the literature).
- Gold in top 12: base 0.776, decomp 0.754, -0.022 ±0.015 (CI -0.050 to 0.007).
- Gold in top 30: -0.005 ±0.009.
- Gold acts with no пункт in the top 30: 28 to 22.
Verdict: fails the pre-set rule (top 12 must rise). It does recover 6 missed acts, but round-robin pushes out gold the single search had found. Dropped as a replacement. The recovered acts point to an additive variant (mentor's two-hop "what is missing" lookup, 16 Nov): keep today's list and fill only free slots from a follow-up search.

## R42 Missed-act gold: in the pool or not, and a per-act cap (17 Nov, dev, $0)

Of the 61 "other act" misses (R40), checked against the HyDE base arm's search pool (eval/runs/hyde-dev.json, median 348 rows): 18 gold пункты are in the pool but ranked out by the cross-encoder, 27 are in an act that is in the pool (пункт not), 16 are in acts search never finds.
Per-act cap on the 12 (at most 4, 6 or 8 пункты per act, filled from the cross-encoder's 30): -0.021, -0.007, -0.002 gold @12, multi-act items within noise. The missing-act gold is mostly below the 30, so a cap on the 30 cannot reach it; diversity would have to act on the full pool, which round-robin decomposition already approximated (R41).

## R43 Does messy chunk text hurt, and what would K=15 add (17 Nov, dev, $0)

Gold shown in the 12 (saved K=12 run): acts with an Uzbek title 67% (208 gold) vs Russian title 62% (255); gold whose path has a heading segment over 160 characters (6,695 chunks in 103 acts, mostly long official titles) 64% (149) vs 64% (314); пункты with Uzbek words in the text 168 of 17,207 chunks, 6 dev gold. The Russian title added to paths (R19) already covers the Uzbek-title acts; cleaning text is not worth a re-embed for retrieval.
Gold share by K in the cross-encoder order (176 items): 8 0.733, 12 0.776, 15 0.792, 20 0.819, 30 0.852. 15 vs 12: +0.017 ±0.005 (real, about 40% of the 8 to 12 step, which gave F1 +0.056). F1 effect needs a paid run; precision risk grows with K.

## R44 Share of gold пункты reached, per stage (18 Nov, dev 463 gold пункты, $0)

LLM reranker's 12 (live K=12 run) 64.4%; cross-encoder top 12 65.4%, 15 67.8%, 20 71.5%, 25 75.2%, 30 76.2%; whole search pool (about 350 rows, HyDE base arm) 86.8%. Reaching 75% by K alone needs K=25, which doubles the answer context (neighbour and K tests: more context raises recall, not F1). The 22-point gap between pool and top 12 is ranking: the cross-encoder does not rate those gold пункты relevant. Candidate fix: adapt the cross-encoder to this corpus with synthetic question-пункт pairs (no golden questions, golden gold пункты excluded).

## R45 Review W1 and W5, free checks (18 Nov, dev, $0)

W1 fact-set metric: already in eval/score.py. f1() with an equivalents file treats a "same" citation as covering its gold пункт (a fact with two acceptable IDs) and an "extra-valid" one as correct for precision; report prints strict and valid lines. K=12 run with current gold: strict 0.52, valid 0.56. No code needed. Limits: the 83 counted labels (80 extra-valid, 3 same) were judged by Claude, not by hand; they cover only extras cited in the K=12 run, so other runs' new extras count as wrong.
W5 number check (every number in a cited segment must be in its cited пункты, path included), K=12 run: 204 answered, 480 segments, 15 flagged. By hand: 4 numbers come from the user's question, 4 are written as words in the пункт (пяти, тридцати, десяти), 1 is 18.00 written as 18:00, 2 are arithmetic the question asked for; 2 are in a shown but uncited пункт; 2 to 3 (s2-d20 tariff figures, s4-f08 a ТН ВЭД code, s2-d25 one code) are not in any shown пункт. Most flags are not errors and real ones are about 1% of segments: not a gate, dropped.

## R46 Context embedding: previous пункт inside the vector (18 Nov, dev, $0, Modal GPU)

Each пункт re-embedded with bge-m3 as path + "…" + last 500 characters of the previous пункт + its text (eval/context_embed.py, column embedding_bge_ctx, HNSW index like the base). Same search, cross-encoder and question vectors for both arms, 176 dev questions, 108 groups. Gold share @12: base 0.751, context 0.751, -0.000 ±0.009. @30: 0.839 vs 0.854, +0.015 ±0.009 (95% CI -0.003 to 0.034, not beyond noise). Gold next to a shown пункт but not in the 12: 52 vs 51. Fails both keep conditions: dropped. The cross-encoder, not the vector side, decides the 12, and it still scores the пункт text alone. Column embedding_bge_ctx and its index stay until the user decides to drop them.

## R47 Cross-encoder fine-tuned on made-up questions (18 Nov, dev, $0.60 OpenAI + Modal GPU)

Data (eval/ce_data.py): 3,000 random пункты of at least 120 characters, golden citations and seeds of all splits skipped (852 IDs; only those fields read); gpt-4.1-mini wrote one user-style question per пункт; 7 negatives per question from our own search top 30, skipping the source, its ±2 neighbours and golden пункты. 2,972 rows kept. A first build used golden пункты as negatives (1,017 rows, 510 golden пункты); that model (v1) was discarded unevaluated and the rows rebuilt.
Training (modal_ce_train.py, removed 22 Nov, in git history): bge-reranker-v2-m3, one epoch, softmax over positive + 7 negatives, lr 5e-6 (1e-5 was unsteady), 4 questions per step, 150 rows held out. Held-out positive ranked first: 0.760 to 0.867.
Dev, same search and cached vectors, only the cross-encoder changed (176 questions, 108 groups): gold @12 0.777 to 0.769, -0.008 ±0.011; @30 0.852 to 0.834, -0.018 ±0.009 (95% CI -0.036 to -0.001); neighbour misses 46 to 48. Dropped. The model learned the made-up task, not ours: questions written from one пункт share its words and point to one act, while real gold is missed for other reasons (R44, R46). Model kept on the Modal volume at /cache/tuned/v2, unused.

## R48 K=15 shown пункты vs K=12 (18 Nov, dev 217, paid about $1.75)

Pair on today's search: TOP_K=15 full run (eval/runs/score-dev-k15.jsonl), K=12 answer step on the same search (eval/runs/score-dev-k15-fixed12.jsonl, first 12 of the same candidates). The saved K=12 run (15 Nov) predates three search changes, so it was not reused. Run stopped twice on network drops and resumed from saved rows.
Rule set before the run: keep only if F1 rises by more than twice its paired SE; then val.
- Strict F1 0.556 to 0.561: +0.004 ±0.017 (95% CI -0.030 to 0.038). Precision 0.572 both, recall +0.011 ±0.016, status 0.834 both.
- With valid extras: F1 0.590 to 0.596, +0.006 ±0.017.
- The +0.017 gold share of R43 shows as about +0.01 recall, half of which the answer step does not cite.
Verdict: dropped, TOP_K stays 12. Three more пункты add a little recall and no precision. New dev reference on today's search: strict 0.556, valid 0.590 (the 0.536 / 0.553 of R34 used the 15 Nov search).

## R49 Citations decided by code, word 3-gram overlap (18 Nov, dev 217, $0)

Idea from a reviewer's production chatbot: the model writes, code attaches sources. eval/cite_by_code.py on the saved K=12 answers (score-dev-k15-fixed12.jsonl): each cited segment scored against each shown пункт (path + text) by word 3-grams, words cut to 5 letters. Arms: code = every shown пункт with support >= t (best one if none); filter = the model's citations with support >= t (its best one if none).
Strict F1 vs the model's own citations (0.556), paired: code -0.225 (t 0.05) to -0.028 ±0.010 (t 0.5), -0.044 at best-only; filter -0.002 ±0.004 (t 0.2) to -0.031 (best-only). Valid F1 the same picture. No threshold beats the model; val not run. Dropped: the model's citations are already better than text overlap, which misses paraphrase and Russian word order. Same lesson as the cross-encoder citation filter.

## R50 Reviewer's search: vector top 15, keyword re-pick inside (18 Nov, dev 175, $0)

Cached question vectors, local SQL (scratchpad script, not in repo). Share of gold пункты shown: ours K=12 0.811; vector top 12 0.572; vector 15 re-picked by keyword to 12 0.583 (-0.228 ±0.027 vs ours), to 8 0.536 (-0.275 ±0.029). Their search uses the raw question, ours the rewrite; the gap is far beyond that. Dropped: with 17,207 пункты (theirs 698 chunks) a 15-row vector cut loses a quarter of the gold that hybrid search plus the cross-encoder find.

## R51 Status decided by code, review W2 (18 Nov, dev 217, fixed K=12 context, paid about $0.64)

eval/status_check.py, prompt STATUS_ITEMS (invented examples only: giraffe duty, "Какие сроки?" vs "... при транзите?"). gpt-4.1-mini lists what the question asks and, per item, the shown пункт that states it, or null, plus specific true/false. Code: not specific -> clarification_needed; no item backed by a shown ID -> not_found; else answered, reusing the saved K=12 answer (3 questions code answered had no saved answer and scored with no citations).
Rule set before the run: F1 gain > 2 SE and answerable wrongly stopped <= 5; then val.
- Strict F1 0.556 to 0.566: +0.009 ±0.018 (95% CI -0.026 to 0.045). Valid the same (+0.009).
- Wrong status 36 to 36: not-in-documents answered 16 to 12, vague answered 17 to 15, but answerable stopped 2 to 8.
- specific=false for 2 of 18 vague questions and 0 others: the model almost never sees a question as open.
Verdict: dropped (fails both conditions), val not run. The narrower question finds 4 more not-found cases but stops 6 answerable ones: the same trade as R34. Neither the decision prompt nor this structured check moves status on gpt-4.1-mini.

## R52 New structure: decide step after search + answer cites only selected пункты (18 Nov, dev 217, fixed K=12, gpt-4.1-mini, $0.99 OpenAI)

Built from the user's 18 Nov action plan and diagram plus the review's "model proposes, code decides": app/graph.py decide (prompt DECIDE, invented examples only) returns a verdict and every shown пункт stating each asked item; code turns "sufficient" with no shown пункт into not found, routes ambiguous to ask back; generate reads and cites only the selected пункты. ANSWER_MODEL=gpt-4.1-mini for this run (both arms mini). Fixed context from score-dev-k15.jsonl; 44 earlier turns of multi-turn items are not in that file and used real search (Modal), as in the base arm.
Rule set before the run: paired F1 95% CI above 0 and answerable wrongly stopped <= 5.
- Strict F1 0.556 to 0.598: +0.041 ±0.019 (95% CI 0.004 to 0.078). Valid F1 0.590 to 0.627, +0.037 (CI -0.000 to 0.074).
- Precision 0.572 to 0.640 (+0.068 ±0.020); recall +0.009 (noise). Select-then-write is the gain.
- Status 0.834 to 0.839 (noise): not in documents answered 16 to 11, vague answered 17 to 13 (4 asked back, first time), but answerable stopped 2 to 10 (6 not found, 4 asked back). Those 10 had base F1 summing to 4.86, about 0.022 of F1.
- Wrongly stopped by hand: s2-d05 asked "personal or commercial" though the question says личных вещей (stated case ignored); s3-c01, s1-b08, s1-b10, s2-b18 had all gold shown and were still called not found.
Verdict: fails the second condition (10 > 5), so not kept as is. The precision gain is real and beyond noise; the status part trades as before. Next: same structure with gpt-4.1 (the plan's Step 1 model) to see if the stronger model stops fewer answerable questions.

## R53 Code fixes in Decide, stage report, inside-act grid (18 Nov, dev, all free)

- Decide code fixes: named shown пункты decide the route outside an ask-back (not_in_context with IDs now answers);
  IDs with words appended ("p-2 п. 2 е)") match the shown ID; generate cannot refuse after Decide picked пункты
  (it is asked again without the refusal rule). Replay of the new rule on all 217 cached Decide outputs: 2 answerable
  questions move from not_found to generate (s1-b08, s2-c04), 0 not-found questions newly answered.
- Stage report (eval/stages.py) on R52 vs base: gold shown 0.815, picked by Decide 0.696, cited 0.658
  (cited vs base -0.041, CI -0.068 to -0.013). Status vs base: 8 broke, 9 fixed. Decide is a narrow filter.
- Citing audit: no citation outside shown or picked пункты, no piece IDs, every gold ID in the DB. Code citing rules on
  saved answers: cite picks -0.015 (CI -0.028 to -0.002), cited+picks -0.015, cited within picks 0.000. Dropped.
- Search audit (104 questions with cached vectors): 61 gold miss the pool; 21 are in SQL hits but ranked out by the
  cross-encoder, 40 never found (31 in an act already found).
- Inside-act grid at the same 250-row budget, gold in SQL hits: 5x50 (today) 0.902; 10x25 -0.020; 25x10 -0.021;
  50x5 -0.030 (CI -0.054 to -0.005). Today's setting kept.
- New: eval/verify.py (tests, selftests, stage report in one command); invariant test over 500 random Decide outputs.

## R54 Cross-encoder blend and pool sweep, keyword inside acts, stage split by acts (18 Nov, dev, Modal about 25 min, $0 OpenAI)

- Keyword search added inside the 5 best acts (top 10 or 20 per act): gold in SQL hits +0.000 both (6.1 and 14.8 new
  пункты per question, none gold). Search already holds 0.902 of gold (104 questions with cached vectors).
- Cross-encoder best-window scores saved for every hit (104 questions), blend and pool swept offline.
  Gold @30: today (blend 0.3) 0.845; other blends 0 to -0.066. @50: +0.024 (CI 0.006 to 0.042) but about 20 more
  non-gold пункты per question for the LLM reranker. Kept today's setting.
- Stage report now prints non-gold per item and a 1-act / 2+-act split (R52 run, 176): pool 0.945 vs 0.733,
  top 12 0.922 vs 0.667, picked 0.808 vs 0.541, cited 0.779 vs 0.492. Non-gold per item: pool 28.0, top 10.1,
  picked 1.3, cited 0.8. Multi-act questions lose about a quarter of gold before any LLM step.
- DECIDE_NEIGHBOURS switch (off): shown пункты within N numbers of a Decide pick in the same act also go to generate.
  Offline gold kept: ±1 +0.009, ±2 +0.018 (CI 0.006 to 0.030) for about 1 more non-gold пункт per question.
- Additive multi-act fill (free, from R41's saved base and decomp lists, 176): swap the last N of today's 30 for
  пункты from acts the base list misses. Swap 5: all +0.010 (CI 0.002 to 0.018), 2+ acts +0.024 (CI 0.006 to 0.042),
  1 act 0.000. Not built: gain at the pool is far below what dev can detect at F1, and it costs 2 to 3 searches per split question.

## R55 Val confirmation: new structure and gpt-4.1 (18 Nov, val 69, fixed 12 from score-val-k12, $1.89 OpenAI, Modal about 30 min)

| Arm | F1 | Cost |
|---|---|---|
| 1 old flow, mini | 0.533 | $0.32 |
| 2 Decide + fixes, mini | 0.558 | $0.27 |
| 3 Decide + fixes, gpt-4.1 | 0.702 | $1.30 |

- 2 vs 1: +0.025 ±0.031 (CI -0.036 to 0.086); 2 wrong stops. Dev and val pooled (286): +0.037 (CI 0.006 to 0.069).
- 3 vs 2: +0.144 ±0.039 (CI 0.069 to 0.220). 3 vs 1: +0.170 (CI 0.082 to 0.258). Status 0.86 to 0.94; F 5 of 10
  right to 10 of 10; G 0 to 1 of 3; precision 0.64 to 0.82; non-gold cited per item 0.8 to 0.4; cited gold +0.022 (noise).
  Status changes vs arm 2: 7 fixed, 1 broke. Wrongly stopped answerable: 2.
- Cost per question: gpt-4.1 $0.0188 vs mini $0.0039.
Verdict: the model is the big lever for status and precision; gpt-4.1 stays the ANSWER_MODEL default.

## R56 Multi-act search: literature round and a free dev check (18 Nov, $0)

Remaining loss on the gpt-4.1 val run (F1 0.702): gold never in the 12 0.129, wrong status 0.058, extra citations
0.054, shown but not picked 0.044, picked but not cited 0.013. One act F1 0.81, 2+ acts 0.51.
Literature: gap-driven iterative retrieval fits best (S2G-RAG 2604.23783: judge names missing items, they become the
next query; HotpotQA F1 56.5 vs 43.3 best prior; judge is a trained 3B model; about 4x latency). Also PAR2-RAG
2603.29085, PRISM 2510.14278. Set or coverage selection (SetR 2507.06838, 2606.29328): SetR already lost as
RERANK_MODE=set. Legal cross-reference graphs (2610.13695, 2505.00039): only 3% of missed gold reachable (R40).
Free dev check (saved mini Decide outputs, 176): gold missing from the 12 in 60 questions, a whole gold act in 34;
Decide left an item without пункт in only 5 (1 with gold missing). Decide does not notice gaps, so a gap loop needs
its own judge prompt. Not tested: a dev run with gpt-4.1 costs $3 to $9 and the remaining budget (about $4.10) must
cover the test run (about $2.30). Left as the next step for the report.

## R57. Gap search built as a switch (19 Nov, code only)

- `app/rag/gaps.py`: a mini judge reads the question and the shown пункты and returns 0 to 3 Russian queries, one per asked thing no shown пункт states. Each query runs the normal search and cross-encoder; from each, 2 of its first 5 new пункты are kept, unseen acts first, queries taking turns, at most 4 added. Additive: the shown 12 are never replaced.
- Graph: `retrieve` adds them when `GAP_SEARCH=1` (off by default) and the question passes the off-topic gate. Decide then sees up to 16.
- Check: `python -m eval.gap_search run eval/score-dev-k12.jsonl OUT --embed` on 74 multi-act dev questions plus 30 single-act controls. Dry run: 356,900 input tokens, at most $0.17 OpenAI, plus the cross-encoder on Modal.
- Keep rule, set before the run: multi-act gold kept rises by at least +0.05 with a 95% interval above 0, and the control gets under 1 added пункт per question on average.
- Offline: 60 unit tests and every selftest pass. Not run yet.

- Result (19 Nov, OpenAI $0.16, `eval/gap-dev.json`): multi-act gold kept 0.595 to 0.673, +0.078 (CI 0.043 to 0.113). Against simply adding the same number of next пункты from the 30 pool: +0.067 (CI 0.030 to 0.105), so the gain comes from the gap queries, not from a bigger context. 14 gold acts newly reached; 15 of 20 added gold were outside the 30 pool.
- Control (30 single-act): the judge flagged gaps in 28 of 30, added 3.2 пункты (3.07 not gold), gold kept +0.083 (CI 0.003 to 0.164). The noise part of the keep rule fails: the judge almost always finds a gap.
- Free re-fill from saved lists: gain and noise move together (1 per query cap 2: +0.041, 1.7 noise; 2 per query cap 4: +0.078, 3.4 noise; 3 per query cap 6: +0.119, 5.1 noise). Whether Decide skips the noise needs an F1 run.
- F1 check (19 Nov, mini Decide and answer, fixed 12 from score-dev-k12 where the rewrite matched, same fresh search otherwise; 104 items; OpenAI $0.83 for both arms): F1 0.560 to 0.580, +0.020 (CI -0.018 to 0.058). Precision +0.013, recall +0.029, status 99 = 99. Multi-act +0.023 (CI -0.021 to 0.066), single-act +0.014.
- Stages: gold in context 0.701 to 0.757, picked 0.582 to 0.607, cited 0.550 to 0.579. Non-gold cited unchanged (1.06 to 1.06): Decide filtered the added noise. But mini picked only about half the added gold.
- Verdict: harmless and positive, not beyond noise. Stays a switch, off. Not for the test run under the rule that only a change beating noise goes forward. Files: eval/runs/score-dev-gap-base-mini.jsonl, eval/runs/score-dev-gap-mini.jsonl.

## R58. Final test run (19 Nov, test 114, gpt-4.1 Decide and answer, GAP_SEARCH=1, fresh search, OpenAI $3.57 + $0.21 smoke)

- Smoke first: 10 dev questions, no errors, all statuses right. Its $0.0205 per item underestimated the test ($0.0313) because the dev rewrite and rerank calls were cached.
- Strict F1 0.637 ±0.033 (95% CI 0.573 to 0.702; 87 groups). Status 0.87, precision 0.72, recall 0.62.
- By type: A 0.85, B 0.55, C 0.50, D 0.64, E 0.58, F 0.60 (9 of 15), G 0.29 (2 of 7), H 0.67.
- Gold kept by stage (92 with gold): pool 0.811, shown 0.816 (gap search adds gold from outside the pool), picked 0.683, cited 0.647. Multi-act (42): 0.722, 0.756, 0.557, 0.509. Single-act (50): 0.885, 0.866, 0.789, 0.762.
- Non-gold per item: shown 13.6, picked 1.0, cited 0.6.
- Wrong status (15): ask-back expected but answered 5, not_found expected but answered 3 or asked back 3, answerable but asked back 2 or refused 2.
- Largest remaining loss: Decide drops shown gold (0.816 to 0.683), most on multi-act (0.756 to 0.557).
- Not comparable item by item with val 0.702 (different questions, val used fixed context and no gap search).

## R59. Why the test lost F1 and where Decide drops gold (19 Nov, dev, $0)

- Test vs val: almost all of the 0.065 gap is F and G (val about 0.85 on 13 items, test 0.50 on 22). Answerable items: single-act 0.81 to 0.755, multi-act 0.51 to 0.57.
- Decide's raw verdicts from the LLM cache (dev, mini, 217): F (23) got sufficient with IDs 14 times, not_in_context 9; G (18) got sufficient 13, ambiguous 4. Answerable items with not_in_context plus IDs (the case the 18 Nov rule changed): 1, and it held gold. So the rule is not the cause; Decide is confidently wrong, and no verdict rule can catch it.
- Shown gold Decide dropped (dev decide-mini, 34 answered items, 43 gold пункты): 14 within 3 numbers of a pick, 16 elsewhere in a picked act, 13 in an act Decide did not pick from (21 of the 34 items multi-act).
- Neighbours of picks among the shown (DECIDE_NEIGHBOURS): picked recall +0.009 / +0.018 / +0.022 for ±1/2/3, with 0.6 / 1.0 / 1.3 extra non-gold. Same as R54; small.

## R60. Decide wording: cover and quote (19 Nov, dev 217, mini, fixed 12 from score-dev-k12, about $2.05 OpenAI)

Switch DECIDE_RULE (strict default, prompt unchanged). Base rerun with current code: eval/score-dev-decide-strict-mini.jsonl ($0.64).
- quote (each named пункт with copied words; code keeps it only if the words are in it, `graph.proven`): F1 0.565 to 0.574, +0.009 (CI -0.017 to 0.035). Precision +0.015, recall 0.000, status -0.005. F right 11 to 9, G 5 to 6, answerable wrongly stopped 10 = 10. Cited non-gold 0.89 to 0.77. Dropped: Decide quotes real words from related пункты, so the check passes on F questions.
- cover (name every пункт a complete answer needs, other acts included): stopped at 107 of 217 on the user's OK. F1 -0.029 (CI -0.078 to 0.020), precision -0.037 (breaks the keep rule), recall -0.024, picked gold 0.626 to 0.592, answerable wrongly stopped 5 to 8. Dropped: asking for more пункты added wrong ones and did not recover the dropped gold.
- Conclusion: neither wording moves Decide's misses. With R59 (confident wrong verdicts), the remaining Decide loss looks like model judgment, not prompt wording. Files: eval/runs/score-dev-decide-quote-mini.jsonl, eval/runs/score-dev-decide-cover-mini.jsonl (partial).

## R61. Decide confidence gate (20 Nov), dropped

Idea: hold a "sufficient" verdict when the probability Decide gives the verdict's first token is low. Script `eval/decide_confidence.py`, gpt-4.1-mini, same 12 пункты as `score-dev-k12`, Decide only, all 217 dev questions, $0.57.

- Decide said "sufficient" on 22 of 42 F/G questions (F 13 of 24, G 9 of 18) and 164 of 175 answerable ones.
- AUC of doubt, F/G vs answerable: 0.811 overall, but 0.713 among "sufficient" verdicts, which is the only place a gate acts. Below the 0.75 bar.
- Best threshold t=0.999: catches 12 of 22 wrong "sufficient", holds 27 of 164 answerable. Upper-bound net F1 on dev: +0.009 (t=0.995: +0.006), tuned on the same data. Noise level.
- Side finding: answerable questions with low confidence score F1 about 0.40 against the run's usual level, so the probability marks weak answers. Usable as a "low confidence" flag in the UI, not as a gate.

## R62. Hand review of F/G questions Decide called sufficient (20 Nov, dev, $0)

22 items from R61. One (s2-a17) was a stale label: gold was fixed to answerable on 17 Nov but `score-dev-k12` still carries the old expected_status, so R61 counts are 21 real (12 F, 9 G).
- F (12): the gold is right on all 12 (s3-b25 borderline). Pattern: the question asks one specific thing (a price, a deadline, a rate, a VAT exemption, a refund) and Decide answers with a neighbouring general rule that does not state it. 8 of 12 ask a number or date (сколько, срок, до какого числа, минимальная сумма); the cited пункты hold no such value for that case.
- G (9): gold is ask-back with no citations, so any answer scores 0. In 6 or 7 of the 9 the 12 shown пункты contain every branch (e.g. s3-a14 p-65/66/67, s3-c09 the full time table, s2-d21 the full norms list) and Decide's answer cites exactly them. These are policy cases (17 Nov ask-back decision), not model errors.

## R63. "Asked value" code check on Decide quotes (20 Nov, dev, $0), dropped

Rule: question asks a number or date (сколько, срок, до какого числа, минимальн, по какому курсу) and no quote holds a number, so the verdict becomes not_found. Offline on the cached quote-run decisions (R60, mini, 217 matched).
- Answerable said sufficient 168, of which 46 ask a value: 0 stopped. F said sufficient 14, 10 ask a value: 1 stopped (s2-c19). G: 0.
- Why it misses: Decide's quotes do hold numbers, for a different subject. s3-a16 (annual statistics report) quotes "не позднее 25 числа" from a quarterly narcotics report; s3-g11 (connection fee) quotes the 68 sum price per code; s0-11 quotes "в течение одного рабочего дня" for customs clearance, not the transport-type check. The miss is subject mismatch, which only a semantic check can see.

## R64. Rewrite check, gpt-5-mini Decide sample, missed gold inside acts, next options (21 Nov, dev, $0)

Test score stays 0.637 (R58). The test loss analysis (R58, R59) now steers fixes, so a second test run would overstate the system; new fixes are confirmed on dev and val only, and any later test run is reported as a second run influenced by the first.

- Rewrite vs user's words, 76 failed dev items (score-dev-decide-strict-mini): about 72 faithful. Real errors: s2-d07 ДТС became ДТ; s2-b05 ГТД expanded as "Государственной таможенной декларации"; s2-c08 days for delivery became transit storage period; s2-a13 the benefit moved from the company to the foreign partner. Fix candidate: keep abbreviations and terms as written (one prompt line). s2-d05 kept "личных вещей", so that ask-back is the model's.
- gpt-5-mini Decide (decide-dev-gpt5mini, all 41 F/G plus a seeded random 17 answerable, same 12 пункты): F right 19 of 23, G asked back 13 of 18 (gpt-4.1-mini about 9 and 4), but answerable stopped 9 of 17 (gpt-4.1-mini 2 of the same 17). It moves the stop line, it does not separate better. Not used.
- Loss on val, gpt-4.1 (R56): gold never shown 0.129, status 0.058, extra citations 0.054, shown not picked 0.044, picked not cited 0.013. Search is the largest bucket.
- Missed gold inside acts (105 dev questions with cached vectors, SQL search only, 40 gold пункты never returned): act among the 5 searched inside 3 (gold ranks 111, 132, 443 in big acts); act in the hit list but not among the 5 searched 28; act never found 9. For the 28 the act vector search ranks the gold high: 19 of 28 in the act's top 20. Act rank in the hit list for those 28: 6 to 12 for 10 (gold mostly deep), 13 to 21 for 10 (gold all in act top 20), 26 to 59 for 8 (gold in act top 20). The 5 acts come only from the top 30 citations, so these acts are never searched inside.
- Conclusion: a bigger embedder can help at most the 3 deep cases. The lever is which acts get the inside search.
- More acts searched inside (same 105 questions, 75 groups; today's 5 acts x 50 kept, next K acts of the wide list add M rows each; gold share in SQL hits, today 0.903; paired 95% CI clustered by group):

| Extra acts x rows | Gold in hits | Diff | 95% CI | New пункты per question |
|---|---|---|---|---|
| 5 x 10 | 0.904 | +0.001 | -0.001 to +0.003 | 20.5 |
| 10 x 10 | 0.913 | +0.009 | +0.000 to +0.019 | 48.6 |
| 15 x 10 | 0.926 | +0.023 | +0.006 to +0.040 | 82.4 |
| 15 x 20 | 0.926 | +0.023 | +0.006 to +0.040 | 202.0 |
| 25 x 10 | 0.929 | +0.026 | +0.008 to +0.044 | 155.5 |
| 25 x 20 | 0.931 | +0.028 | +0.010 to +0.046 | 356.9 |

  15 x 10 is the knee: +0.023 beyond noise for about 82 more пункты per question for the cross-encoder; 20 rows add nothing over 10.
- Cross-encoder on Modal, today vs 15 x 10 (same 105 questions, 85.6 more candidates per question, scores cached per text): gold @30 0.842 to 0.850, +0.008 (CI -0.002 to +0.019), 3 questions better, 0 worse; gold @12 (cross-encoder order) 0.762 to 0.763, +0.001 (CI -0.012 to +0.015). The cross-encoder ranks most of the newly found gold below 30. Dropped: search-stage gain does not survive reranking, same pattern as BM25 and keyword-inside-acts (R25, R54). The retrieval loss now sits in the cross-encoder step, not the act choice.

Options, in order: (1) inside search over more acts from the wide list with fewer rows each, measured offline as gold in SQL hits and gold @30 after the cross-encoder (Modal, $0 OpenAI); (2) newer cross-encoder for the 250 to 30 step; (3) act-first search for the 9 never-found; (4) rewrite prompt fix; (5) stack the small positives once on dev and val with the pass rule set first. If none beats noise, stop and report.

## R65. Reranker swap, rewrite count, loss buckets redefined, Decide and retrieval audits (21 Nov, dev, $0 OpenAI)

- Cross-encoder swap (Modal test app `customs-rag-reranker-test`, live reranker untouched; raw best-window scores saved per question, blends scored offline against bge-reranker-v2-m3 at blend 0.3). Qwen3-Reranker-0.6B (seq-cls copy, official yes/no template), 53 dev questions: worse at every blend weight, @12 -0.10 to -0.18, @30 -0.07 to -0.14, all beyond noise; median gold rank 10.5 vs 5.0. Input checked: the pair tokenizes exactly as the official joined string, so the loss is the model, not the setup. Qwen3-Reranker-4B: its copy ships a chat template that drops (query, document) pairs in sentence-transformers 6.3; with a join template it ran at 1 to 2 minutes per question (about 380 пункты), too slow to ship whatever its ranking. Stopped after 1 question (gold rank 147 vs bge 5, a rewrite case below). bge stays; the test-only code change was reverted.
- Rewrite, all 27 dev multi-turn items (score-dev-decide-strict-mini): 1 loses the earlier turn's subject and misses gold (s3-a02: certification testing of a batch became customs inspection, gold пункт never in the pool). 2 more have small flaws with gold still found (s3-c01 payment question became "is insurance mandatory"; s2-b23 added "в налоговом и таможенном законодательстве", against the prompt's own rule). At most 1 of 217 dev items to gain: no paid test.
- Loss buckets redefined (`loss_buckets.py` in the session scratchpad; definition kept here). Per item: wrong status takes the whole loss. Otherwise a ladder on F1: 1 - F1(gold shown) = never shown; F1(gold shown) - F1(gold picked) = shown not picked; F1(gold picked) - F1(gold cited) = picked not cited; F1(gold cited) - F1(cited) = extra citations. Buckets are exclusive and sum to 1 - mean F1. The R56 numbers do not reproduce and their method was not saved; they are replaced:

| F1 lost | val, gpt-4.1 (F1 0.702) | dev, mini (F1 0.565) | R56 (old) |
|---|---|---|---|
| Gold never among the 12 shown | 0.138 | 0.138 | 0.129 |
| Wrong status | 0.058 | 0.161 | 0.058 |
| Shown not picked by Decide | 0.056 | 0.054 | 0.044 |
| Extra citations | 0.025 | 0.055 | 0.054 |
| Picked not cited | 0.021 | 0.026 | 0.013 |

  On val, Decide dropping shown gold costs twice the extra citations; search stays the largest bucket.
- Diagram (reports/workflow-2026-11-21.png) fixed: the gold funnel now shows one run only (test R58: top 30 0.811, shown with gap 0.816, picked 0.683, cited 0.647); the dev search share 0.903 is out of the chart; the table uses the ladder above.
- Decide audit (dev, mini Decide, decisions from the LLM cache, 31 of 40 matched; read by hand): 51 shown gold пункты not picked in 40 questions.
  - 19 answer part of the question directly. Typical: Decide takes the base rule and skips the пункт that changes it for the user's case (s3-d03 +0.1% per 50 km beyond 100 km; s2-a24 raising the investment; s2-d06 no repeat check, rank 1; s3-b16 exception for securities; s0-04 third-country carriage; s3-a25 who issues the transit permit; s3-b17 who checks baggage).
  - 17 context пункты: definitions, the decree that approves a list, general rate types. The prompt excludes these on purpose ("a general rule that does not name the asked thing does not count"); including them is a gold-policy question.
  - 11 in questions with a wrong status: Decide asked back or stopped although the case was given (s2-d05 says "летаю": air travel stated). Same as R59: confident wrong verdicts.
  - 4 looked like doubtful gold; checked against the DB text, none is wrong, gold unchanged. s2-d07: the user asks about ДТС, the rewrite changed it to ДТ (rewrite error, R64). s4-f06 and s1-b19: amending act 7387486 part-2/p-2 states the same p-13 and p-19 wording as the consolidated act 4966540, so it is a redundant gold пункт, not a wrong one.
  - Caveat: mini, not the gpt-4.1 Decide used in production. A Decide fix needs a gpt-4.1 Decide-only dev run; R60 "cover" (ask for every needed пункт) already failed, so an exception or condition line must beat it.
- Retrieval audit (105 dev questions with saved scores, today's search and cross-encoder, gold counted per пункт; per-question averages match R64: 0.903 in hits, 0.842 in top 30). The dev run's own top 30 came from the 15 Nov context (score-dev-k12), so it is not used for these stages.

| Gold пункты (269) | all | single-act (83) | multi-act (186) |
|---|---|---|---|
| Fused top 12 | 0.636 | 0.819 | 0.554 |
| 13 to 30 (LLM reranker chooses from these) | 0.130 | 0.072 | 0.156 |
| Searched, ranked below 30 | 0.086 | 0.048 | 0.102 |
| Never returned by search | 0.149 | 0.060 | 0.188 |

  Ranked below 30: 20 of 23 are in an act already in the top 30 (ranks 31 to 50: 4, 51 to 100: 12, over 100: 7). Never returned: R64's split holds (28 act in the hit list but not searched inside, 9 act never found, 3 deep in huge acts).
- Conclusion: one pattern runs through search, rerank and Decide. The system finds the main пункт of a question and loses its companions: the condition or exception пункт in the same act, and the second act of multi-act questions (54 of 186 multi-act gold lost before the top 30, against 9 of 83 single-act). Bigger rerankers and rewrite wording do not address it. Earlier neighbour expansion (R54, R59: +0.01 to +0.02) and "cover" (R60) did not either.

## R66. Companion пункты by content rules (21 Nov, dev, $0), dropped

Question: can a content rule point Decide to the shown пункты it skipped (the 19 direct misses of R65)? Saved dev run score-dev-decide-strict-mini (mini Decide), 166 answered questions with picks, all 19 direct misses among them. Candidates = shown пункты not picked; each rule proposes some of them. Keep rule set before the run: at least 8 of 19 recovered with at most 1 non-gold пункт added per question.

| Rule | Direct misses recovered (of 19) | All gold recovered | Non-gold added per question |
|---|---|---|---|
| Same act as a pick (ceiling for same-act rules) | 12 | 25 | 4.16 |
| Neighbour within 2 numbers (R59 baseline) | 4 | 9 | 1.02 |
| Cross-reference: one names the other's пункт or статья number | 1 | 2 | 0.14 |
| Exception wording, same act ("за исключением", "не применяется", "не распространяется", "не допускается", "кроме") | 1 | 3 | 0.66 |
| Any condition wording, same act (adds "в случае", "если", "при этом", "увеличивается", "свыше", "сверх"...) | 4 | 11 | 1.71 |
| Cross-reference or exception wording | 2 | 5 | 0.76 |

- Parser checked on known cases: s2-d08 p-3 cites статья 318 (the pick) and fires; s3-d03 p-3 carries "увеличивается", "свыше".
- 7 of the 19 sit in an act Decide did not pick from, so no same-act rule can reach them. Cross-references are rare in the misses (the R40 finding again: 3% of missed gold reachable by references).
- Verdict: dropped. No content rule beats neighbours by number, and none passes the keep rule. Telling the companion from the noise needs reading the text against the question, which is Decide's own job; the remaining lever there is the model, not a pre-filter. Script: session scratchpad companion.py.

## R67. gpt-4.1 Decide on the 40 dev questions mini failed (21 Nov, dev, OpenAI $0.61, 65 s)

Same 12 пункты, same rewritten question and same prompt (DECIDE_RULE strict, `app.graph.decide`) as score-dev-decide-strict-mini; only ANSWER_MODEL changed to gpt-4.1. Questions: the 40 from the R65 audit with shown gold that mini did not pick.
- Shown gold mini skipped (51): gpt-4.1 picks 20. Direct misses (19): gpt-4.1 picks 8 (s0-04, s2-b05, s2-c02, s3-a04 one of two, s3-a25, s3-b06, s3-b17 both). Still skipped: 11 direct, among them s3-d03 (citrus distance rule), s2-a24 (investment increase), s2-d06 (no repeat check), s3-b16 (securities exception).
- Wrong ask-backs: mini 9 of these questions, gpt-4.1 2.
- Shown gold picked in these 40: mini 44, gpt-4.1 61 (it drops 3 that mini picked). Non-gold picked: mini 45, gpt-4.1 36.
- Caveat: the 40 were chosen because mini failed on them, so this overstates gpt-4.1's gain in general (regression to the mean); no all-dev rate is claimed.
- Reading: the stronger model fixes about 4 in 10 of mini's Decide misses and most of its wrong ask-backs, consistent with the val jump (R55). About 6 in 10 remain, including the clearest condition and exception cases, so the companion loss is not a mini artefact.

## R68. Whole sections instead of top пункты at the same text budget (21 Nov, dev, $0), dropped

Idea: rank and show sections (the path minus the пункт: an article's chapter, an annex's part) so Decide sees a rule with its conditions and exceptions. Check on 105 dev questions with saved cross-encoder scores (raw-bge-w1500, blend 0.3): sections taken in the order of their best пункт, each filled with its пункты nearest that one in document order, up to a per-section cap; budget = characters of today's top 12 пункты. Gold share per question, paired, 95% CI clustered by group. Keep rule set before: +0.05 with CI above 0.

| Budget | Top пункты | Whole sections | Diff (95% CI) | Single-act | Multi-act |
|---|---|---|---|---|---|
| x1, cap 1/2 | 0.762 | 0.735 | -0.026 (-0.081 to +0.028) | -0.019 | -0.034 |
| x1, cap 1/3 | 0.762 | 0.734 | -0.028 (-0.084 to +0.028) | -0.019 | -0.038 |
| x1.5, cap 1/2 | 0.830 | 0.795 | -0.035 (-0.074 to +0.004) | -0.020 | -0.051 |
| x1.5, cap 1/3 | 0.830 | 0.797 | -0.033 (-0.072 to +0.007) | +0.002 | -0.069 |

- Sections spend the budget on non-gold neighbours and crowd out other acts, so multi-act loses most. Baseline here 0.762, not R64's 0.743, because пункты missing from the chunks table are skipped when packing; the comparison is paired on the same lists.
- Verdict: dropped. Section structure does not help coverage. Whether it helps Decide read the 12 it already gets (11 of 19 direct misses remain on gpt-4.1, R67) would need a paid run; with these numbers the expected gain is small. Script: session scratchpad sections.py.

## R69. gpt-5.6-sol Decide, reranker score checks, gold roles (22 Nov, dev, OpenAI about $1.52 to $2.00)

- gpt-5.6-sol Decide on the R67 questions (40, same 12 пункты, prompt and DECIDE_RULE strict; temperature not sent, reasoning model; 288,318 in + 18,512 out tokens; price $4/$20 or $5/$30 per 1M, sources disagree; 3 min 48 s). Output: eval/runs/decide-dev-gpt56sol.jsonl.

| | gpt-4.1 (R67) | gpt-5.6-sol |
|---|---|---|
| Shown gold mini skipped, now picked (of 51) | 20 | 22 |
| Direct misses picked (of 19) | 8 | 8 |
| Shown gold picked | 61 | 55 |
| Non-gold picked | 36 | 17 |
| Asked back on answerable questions | 2 | 8 |

  Sol catches s2-d06, s3-c07, s3-d03 (citrus distance rule) and loses s3-a04, s3-a25, s3-b06. Same pattern as gpt-5-mini (R64): stricter stop line, not better separation. gpt-4.1 stays.
- Reranker checks from a reviewer (saved bge scores, raw-bge-w1500, 105 questions, 75 groups, $0). The pool the cross-encoder sees is about 350 to 390 пункты per question, not 250.
  - fp16 ties: 26 of 3,150 top-30 scores share an exact value, 5 at 0.999 or more. Not a problem.
  - Smaller pool (first K search hits only), gold @30 vs full pool 0.842: K 200 -0.063 (CI -0.109 to -0.017), K 100 -0.069 (-0.117 to -0.020), K 50 -0.095 (-0.146 to -0.043). The big pool stays.
  - Score threshold instead of top-k: at the same 12 пункты per question, score >= 0.2 keeps 0.608 of gold vs 0.762 for the fixed top 12; relative cuts (0.2 x top score) 0.733 at 15.5 пункты. bge scores are not comparable across questions; Decide is the precision gate. Dropped.
- Gold roles (reviewer: are second acts mostly adopting decrees?). Text patterns on dev gold (176 answerable, local SQL): "Утвердить / Принять к сведению / Одобрить / Внести изменения" = adopting, "понимается / означает / понятия" = definition. 463 gold citations (386 distinct): 440 other, 12 adopting, 11 definition. Multi-act items 74, still multi-act without those 66; acts inside multi-act items 161 with an operative пункт, 12 adopting or definition only. Gold not among the 12 shown 159, of which 9 adopting or definition. The multi-act gap is not a labelling artefact. Heuristic, not a hand relabel.
- How the 5 inside-searched acts are chosen: the first 5 distinct acts of the wide hybrid list (app/retrieval.py), so act choice is query-relative.
- Grouped packet for Decide (act > section, document order, role tag per пункт from its own wording; same 12, prompt and gpt-4.1): built, not run. OpenAI returned 429, no credits; dry count 320,670 input tokens, about $0.64 + up to $0.10.
- Max over sub-questions (reviewer: score each пункт against each sub-question, keep the best). R41's saved sub-questions (eval/decompose-dev.json), same hits and 1,500-char windows as raw-bge-w1500, bge on Modal, $0 OpenAI; 67 split questions scored (1 skipped, search hits differ), unsplit questions unchanged, blend 0.3. Paired vs today, 95% CI by group:

| Arm | Gold @12, all 105 | Gold @30, all 105 | @12 multi-act split (34) |
|---|---|---|---|
| max(question, subs) | -0.011 (-0.037 to +0.015) | +0.002 (-0.013 to +0.017) | +0.025 (-0.034 to +0.083) |
| max(subs only) | -0.019 (-0.051 to +0.013) | +0.005 (-0.008 to +0.019) | +0.010 (-0.057 to +0.077) |
| mean(question, max subs) | -0.003 (-0.023 to +0.017) | +0.009 (-0.003 to +0.020) | +0.015 (-0.036 to +0.066) |

  Dropped: nothing beyond noise at 12 or 30 overall; multi-act @30 +0.026 (CI +0.002 to +0.050) for the mean arm only, for one extra LLM call and 2 to 3x reranker work per question. Same pattern as R41 and R64: sub-questions find a little more, not enough to change what Decide sees.

## R70. Companions by anchor and by parsed legal links (22 Nov, dev, $0)

Both on 105 dev questions with saved bge scores (raw-bge-w1500, blend 0.3); "shown" = cross-encoder top 12 (stand-in for the LLM rerank). Each arm is paired against adding the same number of next пункты from today's ranked list (fair baseline), 95% CI clustered by group. Keep rule set before: beyond noise vs next-N with at most about 2 non-gold added per question.
- Today, gold lost before the top 30: multi-act 54 of 186, single-act 9 of 83.
- Anchor as query (stored vectors, nearest пункты to the top 1 or 3 shown): any act, 1 x 3: +2.9 пункты (2.8 non-gold), vs next-N +0.010 (-0.010 to +0.031); 3 x 5: -0.023. Other acts only: 1 x 3 -0.013 (-0.027 to +0.001); 3 x 5 -0.050 (-0.076 to -0.023), multi-act -0.075 (-0.123 to -0.027). Nearest neighbours are copies of the anchor (same rule in other decrees or versions), not its exceptions. Dropped.
- Parsed links from act text (93 gold missed by the top 12): forward refs ("пункт N / статья N" in a shown пункт, resolved in its annex or act) +1.3 пункты (1.2 non-gold), 9 missed gold reached (7 multi-act), vs next-N +0.011 (+0.001 to +0.021): passes, small. Backward refs (another пункт cites a shown one) 3 reached, +0.006 (noise). Siblings within 5 numbers with exception/condition markers: 4 reached, 7.6 added, -0.033 (-0.056 to -0.010). All three: 14 of 93 reached.
- Reading: 79 of 93 missed gold have no textual link to the shown пункты; companions are tied by legal meaning, not wording or vector similarity. Forward refs are the only free, code-only add that beats "show more"; expected F1 effect under 0.01, not confirmable at current set sizes. Candidate as an always-on extra (at most about 2 per question) if the project continues; a real rule-exception structure would need annotation.

## R71. Stacked run: Decide sees the pool, cited пункты and neighbours, plus gap search (22 Nov, dev+val 286, plan set before the run)

Mentor's review: single small gains stay inside dev noise (about ±0.035), so stack them and test once on a bigger set.
- Switch `DECIDE_STACK` (`app/graph.py` `stack_documents`): after the top 12 (and gap search), Decide also sees the rest of the cross-encoder top 30, the пункты the top 12 and the pool cite by number (`app/retrieval.py` `reference_ids`, the R70 parser) and the пункты within 2 numbers of the top 12. Generate still reads only Decide's picks.
- Free check through the real code (saved runs score-dev-decide-strict-mini and score-val-fixed12-decide-41, 232 questions with gold, 160 groups): gold shown 0.758 to 0.850; +0.090 (CI 0.069 to 0.112). Top 30 alone +0.050, with references +0.058, with neighbours +0.090. Multi-act 0.620 to 0.748. Пункты shown 12 to 55, non-gold 10 to 51.
- Decide input per question: 6.3k to 23.2k tokens (median 5.4k to 22.1k, max 71k). Estimated OpenAI cost with gpt-4.1: base arm about $6, stack arm about $17 (Decide $14, answer $2, gap judge $0.6), total about $23.
- Expected effect: Decide picked 0.83 of shown gold, but only about half of added gold (R57 mini) and 4 in 10 of hard misses (R67 gpt-4.1). Projected recall +0.04 to +0.06, F1 +0.025 to +0.035, against a detection limit of about ±0.03 on 286 questions.
- Arms, same fixed context (dev from score-dev-decide-strict-mini, val from score-val-fixed12-decide-41), ANSWER_MODEL gpt-4.1: base `DECIDE_STACK=0 GAP_SEARCH=0`; stack `DECIDE_STACK=1 GAP_SEARCH=1`. Dev and val pooled, compared with `python -m eval.stages` (paired, clustered by group).
- Keep rule, set before the run: strict F1 95% CI above 0, precision not lower, at most 5 more wrong statuses than base. Kept: the stack becomes the default and test is rerun once, reported as a second run next to 0.637. Dropped: this design is finished; the switch and its code are deleted.
- Val is used up by pooling (no separate confirmation); accepted because val alone (69, about ±0.08) cannot confirm a +0.03 effect.
- Screen before the full run (gpt-4.1 Decide only, both arms, no answer step): the 61 questions where the stack adds gold (86 gold пункты), 20 answerable where it adds none and 20 that expect not found or ask back (seed 71). Dry count: 0.60M input tokens today, 2.35M stack, about $6.3. Go to the full run only if: at least half of the 86 added gold are picked, gold picked with 12 drops by at most 3%, non-gold picks rise by at most 0.5 per question, and wrong statuses on the 20 no-gold questions rise by at most 2. Otherwise stop: the design is finished.
- Result (22 Nov, OpenAI $5.66, 2.75M input tokens; 42 of the 101 base calls came from cache): stop. Gain set (61): gold picked 106 to 137; added gold picked 36 of 86 (42%, rule: at least half); gold already picked with 12 fell 132 to 126 over the answerable sets (-4.5%, rule: at most 3%). Non-gold picks +0.21 per question (rule passed). No-gold set (20): non-gold picks 0.10 to 0.90 per question, wrong status 4 to 6 (+2, rule passed at its limit). Same set (20): gold 26 to 25, non-gold 1.75 to 1.00.
- Verdict: dropped, the full $23 run is not made. Scaled to 286 the net gain is about +0.015 to +0.02 F1, under what the run could detect. Reading: shown the companion пункты, gpt-4.1 still picks only about 4 in 10, and a longer context costs it some gold it found among 12; retrieval alone cannot close the companion gap. Switch and code stay only on branch exp/stacked-decide (commits 50054b8, 4a93d85); main never had them. Files: eval/runs/decide-r71-screen.jsonl, eval/runs/decide-r71-screen.sets.json, eval/decide_stack_r71.py (copied from the scratchpad; it imports `graph.stack_documents`, so it runs only on that branch).

## R72. Per-act quota in the top 30, forward links on top, act vs пункт split, question-gold overlap (25 Nov, dev, $0)

Setup: 148 of 176 dev questions with gold (28 have no cached vector for the last turn, skipped; no OpenAI call). Last turn as query, `app.retrieval.search` + `rank` (cross-encoder on Modal), cached in eval/rank-dev-full.jsonl (98 groups, 68 multi-act). Code: eval/act_quota.py (quota, R70 `reference_ids` copied from exp/stacked-decide), eval/act_split.py (A and B). Paired 95% CI clustered by group.
- quota(A, q): the A acts with the best-ranked пункты each get their first q пункты inside the 30, displacing the lowest-ranked others; ranked order kept, top 12 = first 12. Keep rule set before the run: gold@30 +0.02 or more with CI above 0, and gold@12 CI lower bound above -0.01.
- Ceiling (full ranked pool, mean 351 пункты): 0.889 (multi-act 0.822, single-act 0.945). Base gold@30 0.822 (multi 0.708, single 0.920); gold@12 0.734 (multi 0.623, single 0.828).

| Arm | gold@30 vs base | multi-act @30 | gold@12 vs base |
|---|---|---|---|
| A=2 q=4 | +0.004 (-0.007 to +0.015) | +0.016 (-0.003 to +0.034) | 0.000 |
| A=2 q=6 | -0.002 (-0.016 to +0.013) | -0.000 | 0.000 |
| A=2 q=8 | -0.003 (-0.019 to +0.012) | -0.002 | 0.000 |
| A=3 q=4 | -0.001 (-0.014 to +0.012) | +0.005 | 0.000 |
| A=3 q=6 | -0.006 (-0.021 to +0.009) | -0.007 | 0.000 |
| A=3 q=8 | -0.023 (-0.049 to +0.002) | -0.009 | +0.002 (-0.002 to +0.007) |
| A=5 q=4 | -0.012 (-0.029 to +0.006) | -0.016 | 0.000 |
| A=5 q=6 | -0.044 (-0.073 to -0.014) | -0.026 | -0.013 (-0.030 to +0.003) |
| A=5 q=8 | -0.035 (-0.063 to -0.007) | -0.026 | -0.006 (-0.018 to +0.007) |

- Verdict: no arm passes; dropped. The best (A=2 q=4) gains +0.016 on multi-act inside noise and costs single-act. Acts already crowd the top 30 (wrong-act share 0.59); a quota mostly swaps one act's пункты for another's.
- Forward links (up to 2 пункты the top 12 cite by number, on base; A=2 q=4 has the same top 12, so the same result): 107 added to 66 questions, 3 gold reached (2 multi-act), 104 non-gold. Links minus the same number of next ranked пункты -0.003 (-0.008 to +0.003); minus next 2 -0.007 (-0.016 to +0.001). R70's +0.011 does not repeat on this pool (last turn query, full dev). Dropped.
- A, right act or right пункт (rank cache; пункт recall counted only over gold whose act is in the list):

| List | act recall all / multi / single | пункт given act all / multi / single | wrong-act share |
|---|---|---|---|
| full ranked pool | 0.961 / 0.929 / 0.988 | 0.914 / 0.863 / 0.957 | 0.85 |
| top 30 | 0.912 / 0.822 / 0.988 | 0.881 / 0.820 / 0.932 | 0.59 |
| top 12 | 0.885 / 0.779 / 0.975 | 0.800 / 0.742 / 0.850 | 0.49 |
| saved run score-dev-gap-mini (104), candidates 30 | 0.870 / 0.845 / 0.933 | 0.833 / 0.788 / 0.948 | 0.56 |
| same run, top 12 shown | 0.826 / 0.783 / 0.933 | 0.797 / 0.747 / 0.924 | 0.44 |

  Reading: single-act questions almost always reach the right act (0.975 at 12) and lose gold on the пункт (0.850). Multi-act questions lose both: about one gold act in five is missing from the top 12, and inside found acts one gold пункт in four is missing. "Right act, wrong пункт" is real, but a per-act quota does not fix it: the missing пункты rank too low inside their own act.
- B, question-gold word overlap (176 dev items, all turns vs joined gold пункт text, stems = first 5 letters, TF-IDF fit on all 17,207 chunks): TF-IDF cosine mean 0.125, median 0.108 (A 0.144, B 0.127, C 0.086, D 0.092, E 0.115, H 0.159); stem Jaccard mean 0.053, median 0.042. Overlap vs base gold@30: Spearman +0.375; low third (cosine 0.042) gold@30 0.683, mid (0.099) 0.835, high (0.216) 0.946.
  Reading: our generated questions overlap their gold more than the about 0.07 to 0.09 reported for real user legal queries (cited by the coordinator, not checked here), and retrieval depends on that overlap. Expect lower recall on real questions; types C and D are closest to the real-user range.

## R73. NotebookLM outside baseline on test, and two test gold fixes (25 Nov, test 39 of 70, $0)

Test split read with the owner's approval. The owner asked the 70-question sheet in NotebookLM (39 answered so far); scored with `python -m eval.notebooklm score` against R58 (eval/runs/score-test-gap41.jsonl), 34 groups.
- Old gold: NotebookLM F1 0.64 (P 0.59, R 0.76, status 0.90); R58 0.65 (P 0.73, R 0.64, status 0.85). Difference -0.010 (CI -0.107 to +0.087). NotebookLM cites more (recall up, precision down); R58 is better on A (0.88 vs 0.68), NotebookLM on C (0.38 vs 0.18) and E (0.76 vs 0.58). All answers parsed, 0 invented IDs.
- Audit of 8 flagged items (reports/notebooklm/gold-review.md), owner approved: 2 gold additions (s4-c12, s4-c11), 4 extra-valid пункты in eval/golden/equivalents-test.jsonl, 0 status changes. Log: eval/golden/LOG.md, 25 Nov.
- After the fix, on the 39: NotebookLM 0.65 vs R58 0.67 strict, -0.016 (CI -0.112 to +0.080); lenient 0.659 vs 0.670, -0.012 (CI -0.108 to +0.085).
- R58 on the full test (114): strict F1 0.637 with old gold, 0.643 with new gold, 0.644 lenient. The fixes can only raise scores (picked where systems agreed off gold), so 0.637 stays the reported number with 0.643 next to it.
- Reading: an outside system from another model family lands at the same F1. The remaining gap is shared, not specific to our pipeline.

## R74. Landscape for the mentor's questions: chunking types, parsers, customs and legal chatbots, graph databases (25 Nov, web only, $0)

Answers to Arsen's list (fields to discover, how ingestion links chunks, competitors). "Read" = page or paper text read; "summary" = only a search or directory summary, not checked against the source.

### 1. What our chunking is, and the other types
Ours: structural, rule-based chunking (ingest/chunker.py). lex.uz Markdown is split on the law's own units: headings, статья, приложение and numbered пункты. Each chunk carries its path (act > part/annex > пункт) and the act's lex_id. Pieces over 6,000 characters are cut, but they keep the пункт's citation ID. The пункт is also the citation unit, so chunk = what the answer cites.

| Type | What it does | Status here | Evidence |
|---|---|---|---|
| Fixed-size / recursive character | cut every N tokens, with overlap | not used: it breaks citation IDs | R19, R8-3 (Chroma) |
| Structural (ours) | cut on the document's own hierarchy | used | same design as the lex.uz paper below (provision chunks + heading path) |
| Semantic | cut where sentence-embedding similarity drops | skipped | Vectara 2410.13070 (read): no better than fixed-size on real documents (R8-2) |
| Parent-child / small-to-big | search small pieces, return the parent | used for long пункты (rerank windows, R22) | Habr R5-3 (read): +0.11 recall@1 |
| Late chunking | embed the whole document, then pool per chunk | not done: re-embed 17,207 chunks, mixed legal results | R18-5 (abstract) |
| Contextual retrieval (Anthropic) | an LLM writes a 50-100 token context per chunk, prefixed before embedding and BM25 | not done (one LLM call per chunk); nearest free test: previous пункт in the vector, R46, +0.015 noise | Anthropic post (summary): top-20 failure 5.7% to 2.9% |
| Proposition chunking (Dense X) | split into atomic facts | not done | not read |
| RAPTOR | cluster chunks, LLM summaries in a tree | not done: built for long narrative questions | R4-7 (read): +2 to +5 points |
| Act-first (hierarchical search) | find the act, then search inside it | used (INSIDE_ACTS=5) | R18-4: pool recall 0.73 to 0.79 |
| Whole sections | show a chapter or annex section, not single пункты | dropped | R68: -0.03 |

### 2. The "lex.uz paper" and the comparison
- Source: Danielyan, Avetisyan, Davtyan, "Cloud and On-Premises Deployment of Uzbek Legal RAG via Targeted Retriever Fine-Tuning", arXiv 2608.29284, EMNLP 2026 Industry Track. Authors are from Metric AI Lab (Armenia; emails at metricailab.com). The product is not named (double-blind); the acknowledgements name BalcomSoft and Tuzuk.AI as data and annotation providers. Read: sections 1-7, tables 1-3, limitations; appendices only as summary.
- Design: provision-level chunks with code/chapter/article headings prepended; big tables split and re-expanded on retrieval; hybrid dense + lexical in Weaviate; k=50 chunks, 55k-90k tokens of context per query; no reranker mentioned.
- Retrieval (178 expert questions, top-5): gemini-embedding-001 0.961, their open UTE-1 0.916, Qwen3-Embedding-4B 0.893.
- End to end (504 questions, LLM judge muse-spark-1.1, rho 0.70 with experts): gemini-3-flash 0.850, claude-sonnet-4-6 0.839, gpt-5.4 0.809. About 30k questions a month in production, 78% positive votes.
- No closed-book baseline and no comparison with other systems in the paper.
- "Comparison" on our side means two things, neither done: (a) run our system on their benchmark, or theirs on ours; their data is promised but not checked as released, and their metric (top-5 hit, LLM-judged answers) differs from ours (citation F1 against gold пункты). (b) A closed-book baseline: gpt-4.1 answers our questions with no documents, to show what retrieval adds. Paid (about $1-2 on test), never approved.
- What differs from us: they use Uzbek-language queries, a far bigger context (50 chunks vs our 12), and a judge score; we use Russian text, a strict citation score, a local cross-encoder and a Decide step.

### 3. Existing chatbots (customs and Uzbek legal)
| System | Who | What | Cites sources? | Status of evidence |
|---|---|---|---|---|
| XiaoHui | Hong Kong Customs, 25 Mar 2026 | customs enquiries; web, WeChat, WhatsApp, Facebook, control points | not stated; RAG knowledge base + local LLM | read (official page) |
| Telegram AI assistant | Ukraine State Customs Service, Oct 2025 | fallback AI when the official bot does not understand; voice questions | not stated | summary (page blocked) |
| Singapore Customs | 2025 annual report | "tapping on generative AI for customer service" | not stated | summary |
| Russia FTS | AT Consulting (Rosatom), to 2028 | AI inside internal systems (declaration checks, risk); no public chatbot found | n/a | summary |
| Kazakhstan KGD (Keden) | "elements of AI" in Keden; support via Telegram @kedenkgdgovkz | no AI chatbot found | n/a | summary |
| Uzbekistan Customs Committee | none found in search (customs.uz not checked directly) | | | search only |
| Conex ALBA (France) | vendor, Feb-Mar 2026 | tariff classification inside declarant software; claims 95% accuracy, method not published | "cross-references regulatory sources" | read (vendor page) |
| FedEx Customs AI, Digicust, TariffLens, Wonderchat | vendors | HS classification, paperwork | mostly not stated | summary |
| LexAI | Uzbekistan Ministry of Justice, Dec 2024 / Jan 2025 | legal chatbot over the national legislative database, 34,000 acts | not stated | read (news) |
| WakilAI | Uzbek startup | legal assistant on lex.uz, RAG, Uzbek/Russian/English | claims citation-backed answers | directory text (Stanford CodeX TechIndex) |
| SafeLaw, Tuzuk, Lexora | Uzbek startups | legal Q&A, drafting; SafeLaw links answers to lex.uz articles | SafeLaw yes (claimed) | directory text |
| Odil, G'azna AI, Muxlisa | Uzbek government bots | justice services, procurement, voice assistant | not stated | summary |
- WCO "Detailed Report on the Adoption of AI and ML in Customs" (March 2025, read in part): focuses on risk targeting, fraud and classification; LLMs "responding to inquiries" mentioned in one line; no country list of chatbots.
- Reading: no customs authority publishes accuracy or citation numbers for its bot. The closest public system to ours is a general Uzbek legal RAG on lex.uz (the paper above; WakilAI, SafeLaw). None is customs-specific or scored on citations. We tested one general outside system on our test set: NotebookLM, F1 0.65 vs ours 0.67 (R73).
- Not done: asking our questions to LexAI, WakilAI or SafeLaw by hand. That would be the real competitor test; it needs accounts and the owner's time.

### 4. Document parsers
Parsers turn PDFs or scans into text with structure (headings, tables). Main open tools: Docling (IBM, MIT), Marker (GPL code), MinerU (AGPL, strong on Chinese and cross-page tables), Unstructured (Apache); paid: LlamaParse, Azure Document Intelligence, Reducto. Benchmarks are mostly vendor-run: LlamaIndex ParseBench puts its own LlamaParse first (82.8); opendataloader-bench (open) gives Marker 0.861, Unstructured hi_res 0.841, MinerU 0.831 (summaries). Both measure conversion, not answer quality.
- Our case: the source is lex.uz HTML saved as Markdown, not PDF or scans, so there is no layout to recover; our parser is the regex chunker. Checked today in the DB: 446 chunk IDs keep superscript article numbers (st-7¹ style) and no text has the damaged form "Статья 7 1.". Weak spot: tables are whole chunks of about 3,800 characters (35 dev items, F1 0.475 vs 0.555, not proven at that size). A parser would matter only if we add PDFs (scanned decrees, forms).

### 5. Graph databases and graph RAG
- Databases: Neo4j (property graph, most used), FalkorDB (Redis-based, aimed at GraphRAG), Memgraph, Amazon Neptune, ArangoDB, Kùzu (embedded), and Apache AGE (graph queries inside Postgres). A plain Postgres edge table (from_id, to_id, kind) does the same for one-hop links. No source found that benchmarks these backends for legal RAG accuracy.
- Methods: Microsoft GraphRAG (LLM-extracted entity graph + community summaries, for "global" questions), LightRAG and HippoRAG (lighter graph + vector hybrids).
- Legal evidence: a CEUR workshop benchmark of HippoRAG 2, LightRAG, Nano GraphRAG and LlamaIndex on legal QA found the hybrid modes (LightRAG mix, LlamaIndex hybrid) best and graph-only systems worse, because they miss text meaning (summary). A NeurIPS 2026 statute study: structure-aware graph retriever 0.312 vs hybrid 0.344 (R24-2, abstract). GraphRAG paper: vector RAG gives the most direct answers (R4-8, read).
- Our measurements: only 3% of missed gold is reachable by an explicit reference from a shown пункт (R40); reference links added 3 gold of 107 (R72), +0.011 at best (R70); content rules found no companions (R66). What a graph would store (references, same-act, neighbours) is already used at search time. So a graph database adds a dependency without new links to follow.
- The one graph worth building: repeal and amendment links (which act cancels which, R10-3; 346 repeal commands parse by regex). A Postgres edge table is enough. It fixes outdated answers, not recall. Not built.

### Sources
https://arxiv.org/abs/2608.29284 ; https://www.customs.gov.hk/en/customs-announcement/whats-new/index_id_176.html ; https://mezha.ua/news/novi-funkciji-u-boti-derzhmitsluzhbi-305765/ ; https://file.go.gov.sg/customsannual2025.pdf ; https://www.tks.ru/news/nearby/2026/05/08/0003/fts-vnedrit-iskusstvennyij-intellekt-v-svoi-sistemyi-cherez-strukturu-rosatoma/ ; https://www.inform.kz/ru/kakie-elementi-iivnedryayut-vtamozhennoy-sisteme-kazahstana-59d87b ; https://www.conex.net/uk/conex-lance-alba-chatbot-tariff-classification-customs-clearance-software/ ; https://www.uzdaily.uz/en/lexai-platform-to-launch-in-uzbekistan/ ; https://techindex.law.stanford.edu/companies/wakilai ; https://techindex.law.stanford.edu/companies/safelaw ; https://techindex.law.stanford.edu/companies/tuzuk ; https://techindex.law.stanford.edu/companies/lexora ; https://ad.kun.uz/en/news/2025/02/21/justice-ministry-launches-ai-powered-odil-chatbot-for-government-services ; https://scp.wcoomd.org/sites/default/files/2026-06/EN_public%20version_Detailed%20Report%20on%20the%20Adoption%20of%20AI%20and%20ML%20in%20Customs.pdf ; https://www.llamaindex.ai/agents/best-document-parsers-for-rag-in-2026 ; https://github.com/opendataloader-project/opendataloader-bench ; https://ceur-ws.org/Vol-4079/paper6.pdf ; https://www.anthropic.com/engineering/contextual-retrieval ; https://arxiv.org/abs/2410.13070

## R76. Repeal links, step A: how much retrieved text is repealed (25 Nov, offline, $0)
Question: do search results or gold rest on acts or пункты that a later act in our corpus repealed? Tool: `eval/repeal.py` (build, report, test). Acts matched on adoption date and number digits from `documents.adopted_by`; repeal context is "утратив... силу" in the chunk text or in its path (annex lists "ПЕРЕЧЕНЬ ... утративших силу"). Output `eval/repeal-links.jsonl`.
Keep rule for step B, set before the run: repealed citations in the dev top 12 on at least 5% of questions.

- Coverage: 251 of 301 acts have a date and number (50 have an empty `adopted_by`, e.g. lex-1912510, so they cannot be matched). 602 chunks carry repeal words; only 26 name an act we hold. Most repealed acts are not in our corpus.
- Links: 2 acts repealed whole (lex-5313465 customs audit, lex-5788310 postal and courier, both by lex-7816457/pril-23, both still labelled in force, both already in known_issues.md); 7 partial links with пункт IDs (8 IDs); 17 partial links whose parts (an annex Положение, "статью XX") are not mapped to IDs.
- Rank cache (148 dev questions): top 12 has 6 of 1,776 citations on repealed text, on 2 questions (1.4%); top 30 has 28 of 4,440, on 13 questions (8.8%). Acts with unmapped repealed parts appear in the top 12 of 46 questions (upper bound only; most of their пункты stay in force).
- Gold: 0 of 416 dev gold citations rest on repealed text. The gold already avoids it.
- The one heavy case: s1-b14, where 5 of its top 12 are the repealed audit regulation lex-5313465 (gold lex-4966540/pril-1/p-34, lex-7387486/part-2/p-2).
- Verdict: fails the keep rule (1.4% < 5%). Step B (push repealed text down) is not worth a run: at most 2 dev questions can move. Repeal links stay useful for answer safety (show "repealed" in the context header, R10 item 2), not for F1. Fixing the two stale `status` labels is free and is the cheapest version of that.

## R75. How the cross-encoder slices long пункты: fixed vs sentence vs semantic windows (25 Nov, offline, Modal only, $0)
Question: the cross-encoder scores long пункты in fixed 1,500-character windows and keeps the best one. Do windows cut at sentence ends, or at meaning shifts, rank gold higher? Tool: `eval/semantic_windows.py` (run, report, test). Same search and citations; only the reranker's slices change. Semantic arm: bge-m3 vectors per sentence on Modal (53,196 sentences of long пункты), cut at the weakest quarter of neighbour similarities once a piece reaches 300 characters, never longer than 1,500. 148 dev questions, 98 groups, paired CI by group.
Keep rule, set before the run: gold@12 +0.01 or more with CI above 0, and gold@30 CI lower bound above -0.01.

| Arm | gold@12 | vs fixed | gold@30 | vs fixed |
|---|---|---|---|---|
| fixed 1,500 (today) | 0.736 | | 0.822 | |
| sentence-packed | 0.737 | +0.001 (-0.007 to +0.010) | 0.823 | +0.000 (-0.003 to +0.004) |
| semantic (bge-m3) | 0.739 | +0.003 (-0.006 to +0.012) | 0.820 | -0.002 (-0.010 to +0.006) |

- Multi-act: sentence -0.004 and semantic -0.004 at @12; single-act +0.006 and +0.009, all CIs cross 0.
- The fixed arm matches the R72 rank cache on gold@12 and gold@30 (0.736 vs 0.734, 0.822 vs 0.822) but the exact order equals it on only 22 of 148 questions: ties and parallel calls reorder near-equal scores. Arms are compared within this run, so the paired test holds.
- Verdict: dropped, both arms. How a long пункт is sliced for the cross-encoder is not where our ranking loses gold. Semantic chunking at the reranker step joins the R46 and R72 results: the structural пункт chunk is the right unit, and the sub-пункт slicing does not matter at this size.
- Cost: 0 OpenAI tokens; Modal GPU time only. Score cache `eval/.rerank-cache.json` (1.9 GB) is gitignored; `eval/semantic-windows-dev.jsonl` (3.8 MB) stays untracked.

## R77. Gemini embeddings (the lex.uz paper's retriever) in place of OpenAI vectors (25 Nov, dev, about $0.90 Google API)
Question: does gemini-embedding-001 (0.961 top-5 in arXiv 2608.29284) rank our gold higher than text-embedding-3-large? Tool: `eval/gemini_embed.py` (embed, queries, rank, report, test). Same chunks, same embed text (path + text), new column `chunks.embedding_gemini vector(1536)` with an HNSW index; chunks as RETRIEVAL_DOCUMENT, questions as RETRIEVAL_QUERY; 1,549 texts over 3,500 characters embedded in pieces and averaged (Gemini reads 2,048 tokens). Everything else unchanged: FTS side, RRF, inside-act search, bge cross-encoder on Modal. Tokens counted exactly by countTokens: 5,983,521 for the corpus, 7,282 for dev questions; price $0.15 per 1M (Google pricing page, 25 Nov). App config untouched.
Keep rule, set before the run: gold@12 +0.02 or more with CI above 0. Compared with the R72 rank cache (OpenAI) on the 148 dev questions both have, paired, clustered by group (98).

| k | Gemini | OpenAI | Gemini - OpenAI (95% CI) | any gold in top k (Gemini / OpenAI) |
|---|---|---|---|---|
| 5 | 0.600 | 0.591 | +0.009 (-0.024 to +0.043) | 0.851 / 0.838 |
| 12 | 0.756 | 0.734 | +0.022 (-0.010 to +0.054) | 0.932 / 0.919 |
| 30 | 0.862 | 0.822 | +0.039 (+0.007 to +0.071) | 0.966 / 0.953 |

- Multi-act at @30: +0.058 (CI +0.002 to +0.114), the weak spot R72 named. Single-act at @12: +0.031 (CI -0.009 to +0.071).
- Verdict against the rule: not kept yet. The @12 gain meets the size but its CI crosses 0. It is the largest retrieval gain measured since the cross-encoder, and the only one with a CI above 0 at @30.
- Run noise: rerunning the OpenAI arm in R75 moved gold@12 by 0.002, far below this gap.
- Next, if approved: confirm on val (Gemini query vectors for val cost under $0.01; ranking is free), then one paid end-to-end F1 run. Switching the app means every question calls Google's API at query time.
- Ranking was interrupted twice by network drops (Modal gRPC); the rank file resumes per question, so no item was ranked twice.
- Val confirmation (25 Nov, 56 val questions with gold, 52 groups; OpenAI val query vectors embedded for the baseline, about $0.0003): gold@5 0.581 vs 0.571 (+0.011, CI -0.047 to +0.069); gold@12 0.699 vs 0.706 (-0.008, CI -0.058 to +0.043); gold@30 0.818 vs 0.808 (+0.010, CI -0.035 to +0.056). Any gold in top 12: 0.893 vs 0.929; top 30: 0.982 vs 0.946. Multi-act @30 +0.003.
- Final verdict: not kept. Val does not reproduce the dev gain at @12 or @30; the dev @30 gain (+0.039) was likely dev-specific. The app stays on text-embedding-3-large. The column `embedding_gemini` stays in the DB (unused) for later tests; drop it with `ALTER TABLE chunks DROP COLUMN embedding_gemini` if space matters.
- Search only, no cross-encoder (25 Nov, free; dev + val pooled, 204 questions, groups per split; the owner's point that the paper invested in embeddings, not reranking): Gemini vectors gold@5 0.514 vs 0.425 (+0.088, CI +0.026 to +0.150), gold@12 0.727 vs 0.574 (+0.153, CI +0.103 to +0.204), gold@30 0.849 vs 0.678 (+0.172, CI +0.122 to +0.221). The embedder matters a lot on its own; our cross-encoder closes almost all of that gap for OpenAI vectors. Gemini search alone (0.727 @12) is about level with OpenAI plus cross-encoder (dev 0.734, val 0.706). Design option, not yet decided: Gemini vectors with no Modal reranker (one Google call per question instead of a GPU call), or Gemini plus reranker (best @30). Needs an end-to-end F1 comparison before any switch.

## R78. Gemini 3.8 Flash as the Decide and answer model vs gpt-4.1 (25 Nov, val 65 single-turn, fixed 12 from score-val-fixed12-decide-41, $0.43 Google, $0 OpenAI)
Switch R78 in app/config.py (ANSWER_BASE_URL, ANSWER_API_KEY_ENV): Decide and answer through Google's OpenAI-compatible endpoint; defaults unchanged, replay of the saved gpt-4.1 val run identical 65 of 65 with 0 tokens. The owner asked for no OpenAI spend, so the baseline is the saved gpt-4.1 val run (same пункты, same prompts, cached rewrite), and val is the screen here, not a confirmation. Keep rule, set before the run: F1 paired CI above 0, precision not lower, wrong statuses not up by 5 or more. Output eval/runs/score-val-fixed12-flash38.jsonl.

| | gemini-3.8-flash | gpt-4.1 | difference (95% CI, 61 groups) |
|---|---|---|---|
| strict F1 | 0.627 | 0.714 | -0.087 (-0.152 to -0.021) |
| precision | 0.710 | 0.804 | -0.094 (-0.172 to -0.015) |
| recall | 0.601 | 0.678 | -0.077 (-0.140 to -0.015) |
| status right | 0.769 | 0.938 | -0.169 (-0.258 to -0.080) |

- Wrong statuses 15 vs 4: flash stopped 12 answerable questions as not_found (gpt-4.1: 1). Flash cites 1.15 пункты per question vs 1.57.
- Cost: 472k input + 16k output tokens reported, $0.0067 per question (thinking tokens may be billed on top; check the Google billing page).
- Verdict: dropped. Flash fails every part of the keep rule; the loss is mostly the Decide step refusing answerable questions. Our prompts were tuned on gpt-4.1, so a prompt change might narrow it, but that is new work. A stronger model (gemini-4-carbon, about $1.50 to $3 on these 65) is the one open arm; the R78 switch stays until that is decided, then it is deleted if no Gemini arm wins.

## R79. Gemini 3.8 Flash with its own Decide and answer prompts (25 Nov, eval/gemini_prompts.py, about $3.00 Google: dev about $2.55, val $0.44; $0 OpenAI)

R78's loss was over-caution: of 12 wrong stops, 7 at Decide (not_in_context, gold shown in 5) and 5 at the answer step (found=false after Decide picked gold); no parse problems. The variant loosens both: Decide counts a general rule when the user's case falls under it and counts partial answers (one new invented example); the answer step always answers from the пункты Decide picked. App prompts unchanged.

Keep rule, set before the run: dev F1 paired CI above 0 vs flash with app prompts, precision not lower; then val within noise of gpt-4.1.

Dev, 190 single-turn, 115 groups, fixed 12 from score-dev-decide-strict-mini (score-dev-k12 misses today's rewrite cache):

| | flash app prompts | flash tuned | difference (CI) |
|---|---|---|---|
| status right | 0.779 | 0.847 | +0.068 (+0.028 to +0.109) |
| precision | 0.700 | 0.721 | +0.021 (-0.013 to +0.054) |
| recall | 0.639 | 0.673 | +0.033 (+0.003 to +0.064) |
| F1 | 0.648 | 0.677 | +0.029 (-0.001 to +0.059) |

Wrong statuses 42 to 29; wrong not_found on answerable questions 28 to 15.

Val, 65 single-turn, 61 groups, fixed 12 from score-val-fixed12-decide-41:

| | gpt-4.1 | flash (R78) | flash tuned | tuned - gpt-4.1 (CI) |
|---|---|---|---|---|
| status right | 0.938 | 0.769 | 0.923 | -0.015 (-0.083 to +0.052) |
| precision | 0.804 | 0.710 | 0.824 | +0.020 (-0.051 to +0.091) |
| recall | 0.678 | 0.601 | 0.720 | +0.042 (-0.013 to +0.098) |
| F1 | 0.714 | 0.627 | 0.737 | +0.023 (-0.036 to +0.083) |

Tuned vs R78 flash on val: F1 +0.110 (CI +0.043 to +0.176). Wrong statuses: gpt-4.1 4, flash 15, tuned 5. Cost $0.0068 per question.

- Verdict: the dev F1 CI touches 0 (-0.001), so strictly the dev rule is missed by a hair; the val check passes: tuned flash is level with gpt-4.1 (F1 +0.023, within noise) and fixes the R78 loss. Not in the app yet: a Gemini answer model in the app needs the owner's decision, an end-to-end run with real search, and then the switch made default or deleted.

## R80 to R83 (25 Nov, branch exp/gemini; details in research_notes/HANDOFF-2026-11-25-gemini.md)

- R80 gemini-embedding-2 (column embedding_gemini2, about $1.20 Google). It ignores taskType, so the task goes in the text. Search only, pooled dev+val 204, gold@12: embedding-2 0.763, Gemini 001 0.727, OpenAI 0.574; today's OpenAI + cross-encoder 0.726. Cross-encoder on top of embedding-2: -0.004 at 12 (CI -0.039 to +0.031).
- R81 LLM reranker (gpt-4.1-mini, 30 to 12): cross-encoder top 12 vs its pick, -0.011 (CI -0.049 to +0.026) and +0.019 (CI -0.024 to +0.062) on two saved dev runs. No measurable gain.
- Multi-act gap with embedding-2 (232 dev+val questions with gold): gold@12 multi-act 0.597 vs single-act 0.833; at 30: 0.737 vs 0.912. A quarter of the gold acts of multi-act questions have no пункт in the top 12.
- R83 act diversity on embedding-2 (free; eval.act_quota.quota on the search order, grid acts 2 to 6 x per_act 1 to 2, keep rule: dev gain with CI above 0, confirmed on val). Best on dev: acts 3, per_act 2, +0.009 (CI -0.006 to +0.024); the same setting on val -0.018 (CI -0.043 to +0.006). Dropped, as in R72: the missing acts are not among the best-ranked acts, so reordering inside the list cannot bring them.

## R82. Flash rewrite check: not needed (25 Nov, $0)
- Blocked twice by Google 503 (12:20, 18:32). Before any run the check was made fair: flash now gets the exact messages the saved gpt-4.1-mini rewrite saw, read back from eval/.llm-cache.sqlite (all 217 dev items found; all 27 multi-turn items include the turn-1 answer).
- Decision (owner, 25 Nov): keep gpt-4.1-mini for rewrite. R64 and R65 found it faithful (about 72 of 76 failed items; 1 of 27 multi-turn items loses the earlier subject), so flash could at best tie. Its only gain would be an all-Gemini pipeline. eval.gemini_prompts rewrite stays for that case.

## R84. Hybrid search settings retuned for gemini-embedding-2 (25 Nov, dev 176 with gold, free: cached vectors, local SQL, no reranker)
eval/hybrid_grid.py runs app.retrieval.search on a grid fixed before the run: keyword:vector weight 0:1, 1:6, 1:3 (today), 1:1; RRF k 20, 60; inside-act search 0 or 5 acts. Keep rule, set before the run: dev gold@12 gain with paired CI above 0 that also holds in both halves of dev's groups; only then one val check.

| setting | gold@12 | diff vs today (CI) | @5 | @30 |
|---|---|---|---|---|
| today 1:3 k60 | 0.731 | 0 | 0 | 0 |
| 1:6 k20 | 0.736 | +0.005 (-0.014 to +0.025) | +0.067 | -0.008 |
| 1:6 k60 | 0.735 | +0.004 (-0.008 to +0.015) | +0.048 | -0.007 |
| 1:3 k20 | 0.734 | +0.003 (-0.008 to +0.015) | +0.070 | -0.004 |
| vector only | 0.726 | -0.005 (-0.029 to +0.019) | +0.067 | -0.018 |
| 1:1 k20 | 0.674 | -0.057 (-0.083 to -0.031) | -0.055 | -0.025 |
| 1:1 k60 | 0.583 | -0.148 (-0.198 to -0.097) | -0.177 | -0.053 |

- Inside-act search cannot change @12 or @30 (its rows are added after the 250-пункт pool), so each pair of rows is identical.
- Verdict: dropped. No setting beats today at @12 beyond noise; today's settings already fit embedding-2. Val not touched. The keyword side still earns its weight at @30 (vector only -0.018), so hybrid stays.
- Side finding, not acted on (outside the fixed rule): k20 lifts gold@5 by about +0.07. It matters only if fewer пункты were shown; TOP_K stays 12.
- Bug found on the way: int weights passed into SEARCH make Postgres divide integers (all scores 0, arbitrary order). The app is safe (config parses floats); the grid now passes floats.
- Rerun on the saved gpt-4.1-mini rewrites (what the app searches with; 217 rewrites embedded with embedding-2, under $0.01 Google), same grid and rule: today 0.794 at @12 (raw last turn 0.731). Best 1:6 k60 +0.009 (CI -0.003 to +0.021), 1:3 k20 +0.005, vector only -0.010, 1:1 -0.063 and -0.137. Same verdict: dropped, today's settings stay. Rewrite search is the baseline for later search rounds.

## R85. Additive question split on gemini-embedding-2 (25 Nov, dev 176 with gold, search only, 255 sub-questions embedded, under $0.01 Google)
eval/split_fill.py. Search text: the saved gpt-4.1-mini rewrite (R84 baseline 0.794 at @12). Sub-questions: R41's saved gpt-4.1-mini splits (eval/decompose-dev.json, 115 of 176 split). Keep today's first 12 - N, fill N slots round-robin from the sub-question searches (top 30 each) with пункты whose act is not in the kept part; unsplit questions unchanged. Keep rule, set before the run: all-question gold@12 gain with paired CI above 0 and mean > 0 in both dev halves.

| fill N | gold@12 vs base (CI) | halves | multi-act (74) | single-act |
|---|---|---|---|---|
| 2 | +0.008 (-0.013 to +0.029) | -0.000 / +0.015 | +0.003 | +0.011 |
| 3 | +0.002 (-0.020 to +0.024) | -0.009 / +0.012 | -0.008 | +0.009 |
| 4 | -0.002 (-0.025 to +0.021) | -0.017 / +0.012 | -0.014 | +0.007 |

- Verdict: dropped. The small gain sits on single-act questions; multi-act does not move. Sub-question searches mostly return the acts the main search already has, so the missing act is not reached by splitting the question either (same as R41, R43, R69 on OpenAI vectors).

## R86. Where the missing acts of multi-act questions are (25 Nov, dev, diagnosis, 301 act titles embedded, under $0.01 Google)
Rewrite search on embedding-2 (R84 baseline), 74 multi-act dev questions; a gold act counts as missing when none of its пункты is in the top 12. Script: session scratchpad missing_acts.py.
- 40 missing gold acts. First пункт of that act in today's list: rank 13 to 30 for 21, rank 31 to 250 for 18, absent for 1. On the rewrite with embedding-2, the missing act is almost always found; it is ranked just below the cut. This corrects the R72/R80 reading ("not in the list at all"), which came from raw last-turn search.
- One act dominates: the Customs Code (lex-2876352) is the missing act 11 times of 40; the licensing law (lex-5511900) and the digital-marking decree (lex-5429990) 4 each. Questions need a specific decree plus a general Code article, and the specific пункты outrank the general article.
- Act-title search (act-level step considered in the plan): the missing act's title ranks median 31 of 301 by embedding-2 similarity to the question; top 5 for 6 of 40, top 10 for 10. 115 of 301 titles are in Uzbek, not Russian. Not built: titles cannot pick the missing act.
- Gold share by list length (all / multi-act / single-act): @12 0.794 / 0.639 / 0.906; @15 0.818 / 0.675 / 0.922; @20 0.839 / 0.712 / 0.931; @30 0.877 / 0.778 / 0.949. The multi-act gap is mostly a cut-off problem now, so the remaining lever is how many пункты the answer step reads, a paid end-to-end question. R71 warns that gpt-4.1 picked only 4 in 10 of added gold from a long list; flash has not been measured on that.

## R88. BM25 rerun without the cross-encoder (26 Nov, dev 176 with gold, free)
R25 dropped BM25 because the cross-encoder erased its gain and said to retry if the reranker stage changed; R80 removed the cross-encoder from the Gemini plan. eval/bm25_grid.py: BM25 (k1 1.2, b 0.75) over the stored lexemes (chunks.tsv), query lexemes from to_tsvector('russian'), OR match; both arms fused with the app's weighted RRF (k 60, 200 rows per side) on the embedding-2 rewrite search. The Python fusion of today's list reproduces the app (0.794 at @12). Keep rule, set before the run: gold@12 gain with paired CI above 0 and mean > 0 in both dev halves.
- Keyword list alone, gold in its top 200: ts_rank_cd 0.466, BM25 0.789 (R25 saw 0.47 to 0.70 on the old pipeline).
- Fused, gold@5 / @12 / @30: today 0.638 / 0.794 / 0.877; BM25 1:3 0.660 / 0.788 / 0.875 (@12 -0.006, CI -0.025 to +0.013); BM25 2:3 0.621 / 0.759 / 0.864 (@12 -0.035, CI -0.071 to +0.001).
- Verdict: dropped again. BM25 is a much better keyword list on its own, but embedding-2 already finds what it adds; the fused top 12 does not move. Only @5 rises (+0.022 at 1:3), outside the rule.

## R89. Dropped search ideas rechecked on embedding-2 without the cross-encoder (26 Nov, dev 176 with gold, free)
eval/recheck_e2.py, rewrite search (base gold@12 0.794). Keep rule, set before the run: gain vs its fair baseline with paired CI above 0 and mean > 0 in both dev halves.
- Act quota on the first 12 (R83 grid, acts 2 to 6 x per_act 1 to 2): every arm 0 or worse (-0.012 to -0.193); acts 2 per_act 1 changes nothing.
- Forward links (up to 2 пункты the top 12 cite by number) vs the next 2 ranked: +0.002 (CI -0.004 to +0.008).
- Neighbours of the top 3 vs the same number of next ranked: ±1 -0.011 (CI -0.025 to +0.003), ±2 -0.022 (CI -0.038 to -0.005). Showing the next ranked пункты beats showing neighbours.
- Verdict: all three dropped again. On embedding-2, the ranked list itself is the best source of extra пункты.
- Incident: a first run imported app.retrieval before eval.hybrid_grid, so the config loaded the OpenAI column; 112 rewrites were embedded with gemini-embedding-001 (under $0.01) and cached under the text-embedding-3-large key. Found by best similarity to the OpenAI column (112 under 0.2, the 105 real ones 0.4 to 0.6), removed; backup in the session scratchpad. Import order fixed with a comment.

## R90. Four papers read in full text (26 Nov, $0; arXiv HTML via fetch; each fetch returned roughly the first 30 to 40% verbatim and the rest as an extracted summary, marked [S])
- LegalMALR (2601.17692): reformulation agents (Qwen3-4B), up to 4 steps, 2.01 retrieval calls per query on average. Recall@14 base / zero-shot agents / agents trained with GRPO: STARD (1.76 gold statutes per query) 0.785 / 0.801 / 0.840; CSAID (7.16 per query, implicit questions) 0.632 / 0.697 / 0.748 [S]. The "one rewrite 0.56, several 0.70" figure in R4 comes from a figure whose dataset is unclear [S]. Reading: zero-shot reformulation gains little on few-gold questions (+0.017) and more on many-gold implicit ones (+0.065), our multi-act case; the bigger gain needs RL training.
- A Small Model Asks Better (2610.28686): decide whether to ask back, then write one question. ClariEdge 3,892 items (train 3,509, test 383): 1,071 ambiguous (mostly human-written), 2,000 clear, 821 clear-but-look-ambiguous hard negatives (LLM-written, human-checked). Granite-4.1-3B with LoRA (rank 32) on 1 H100: 96.6% accuracy vs GPT-4o 79.4%; after retrieval 100.0% vs best prompted 82.1%; before retrieval its F1 equals GPT-5.6 Sol (84.9 vs 85.1) [S]. Without hard negatives the clear-but-hard accuracy falls 87.3% to 35.4% [S]. English only.
- Knowing but Not Showing (2605.25284): AmbigQA, 1,000 items, 10 models. Models detect ambiguity often but almost never ask (asking rate on ambiguous questions 0.3% to 4.9%) [S], and retrieved context lowers it further (verbatim). No method to raise asking was tested.
- Legal Retrieval for Public Defenders (2601.14348): 170 queries, 96,032 paragraphs. Recall@5: the best zero-shot model (Qwen3-Embedding-8B 37.08, verbatim) is about level with the best fine-tuned small model (E5-large on expanded-query synthetic data 36.26) [S]. Fine-tuning on other legal datasets often hurt (E5-base 25.23 to 7.46 on LePaRD) [S].
- Together with the lex.uz paper (gemini-embedding 0.938 to 0.961 vs their tuned UTE-1 0.916): a strong untuned embedder matches or beats fine-tuned small ones. Fine-tuning pays only where a strong embedder cannot be used. For G, a trained small classifier with hard negatives beats prompting; prompting a big model to ask more is not supported by any of the four.

## R91. Uzbek act titles check, and a slot for the domain codes (26 Nov, dev 176 with gold, free)
- Uzbek titles: 115 of 301 acts (8,241 chunks) have Uzbek titles and hold 208 of 463 dev gold пункты (45%). Their gold@12 is 0.712 vs 0.651 for Russian-titled acts: the пункт text and inner heading path are Russian, so search is not hurt. No fix needed.
- Code slot (eval/code_slot.py): code acts = titles with "кодекс" (Customs, Tax, Administrative, Air). When the top 12 holds no code пункт (121 of 176 questions), the best-ranked code пункт is added as the 13th or swapped in for the 12th. Keep rule, set before the run: paired CI above 0 and mean > 0 in both dev halves.
  - add vs the 13th ranked: +0.001 (CI -0.012 to +0.014), halves +0.015 / -0.011.
  - swap vs today's 12: +0.010 (CI -0.000 to +0.019), halves +0.020 / +0.000.
- Verdict: dropped by the rule. Swap misses it narrowly (CI touches 0, one half flat). Not re-tuned after seeing the result, to avoid fitting dev; it may be revisited only as one arm of a future stacked test set before the run.

## R92. Flash Decide screen, 12 vs 15 пункты shown (26 Nov, dev, Google about $0.60, no OpenAI)
eval/read20_screen.py with ARMS (12, 15), output eval/runs/read15-screen-dev.jsonl. Embedding-2 rewrite search, no reranker, flash with the R79 tuned Decide prompt. 16 gain items (ranks 13 to 15 hold gold not in the 12) + 20 control (seed 85). Rule set before the run (R71's): added gold picked at least 50%; gold picked with 12 drops at most 3%; non-gold picks rise at most 0.5 per item; control wrong statuses rise at most 2.
- Added gold picked: 11 of 16 (69%), passes (gpt-4.1 in R71: 42%).
- Gold picked with 12 still picked with 15: 36 of 39, drop 7.7%, FAILS (3 пункты).
- Non-gold picks per item 0.75 to 0.81 (+0.06), passes. Control wrong statuses 5 to 4, passes.
- Net gold picked: +11 - 3 = +8 over 36 items.
- Verdict by the rule: stop, TOP_K stays 12. The failing check rests on 3 пункты, and flash at temperature 0 is not fully repeatable, so part of the drop may be run noise; not measured. Flash uses the extra пункты far better than gpt-4.1 did.
- Report bug fixed: the item filter still keyed on the old 20 arm (0 items, division by zero).
- Noise check (same day, about $0.30): the 12 arm rerun on the same 36 items (eval/runs/read15-screen-dev-rerun12.jsonl). Gold picked 39 then 40; all 39 from run 1 picked again (drop 0.0%); status changed on 1 item. Flash is close to repeatable here, so the 3 gold lost with 15 are most likely a real distraction effect, not noise. The fail stands; net still +8 gold picked. Only an end-to-end F1 run (about $3) can say whether +11 found outweighs 3 lost.

## R93. R57's saved gap queries on embedding-2 (26 Nov, dev 104 = 74 multi-act + 30 single-act, 257 queries embedded, under $0.01 Google)
eval/gap_recheck.py: base = embedding-2 rewrite top 12; each saved query searched the same way; the app's add rule (2 of the first 5 new per query, unseen acts first, at most 4). The queries were written against the old OpenAI top 12. Keep rule, set before the run: multi-act gold shown vs adding as many next-ranked пункты, paired CI above 0.
- Multi-act (74): base 0.639, + gap 0.698, + next ranked 0.685; gap vs next +0.013 (CI -0.020 to +0.046). 3.6 added per question, 17 of them gold.
- Single-act (30): base 0.926, + gap 0.932, + next 0.937; gap vs next -0.004. 3.2 added, 1 gold.
- Verdict: fails the rule. On embedding-2, simply showing the next ranked пункты gets almost all of what the gap queries add (+0.046 vs +0.059 over base). R57's +0.067 edge came mostly from the weaker OpenAI search. A fresh judge written against the new top 12 could differ (paid, not run).

## R94. Two free checks from the Gemini research pass (26 Nov, dev, $0)
- Max fusion (RefWalk's RRM) of the question and R41's saved sub-questions, eval/max_fusion.py (176 dev, 115 split): each пункт scores its best view, sub-question weight W. W 0.5 and 0.8: no change at all (the full question's list already wins every top-12 slot). W 1.0: -0.003 (CI -0.020 to +0.015), multi-act -0.015. Dropped.
- Off-by-one citations (CiteFix's "attribution swap"), from saved flash-tuned runs: wrong extra citations sitting ±1 from a missed gold in the same part: dev 2 of 100, val 1 of 20; none with that gold among the shown. Our extra citations are not swapped neighbours, so citation re-pointing has nothing to fix. Dropped.
- Procedure-retrieval reading (one agent, fetch summaries, Reddit blocked): LlamaIndex auto-merging "roughly the same" as top-6; HiChunk (arXiv 2509.11552) auto-merge on multi-evidence questions, evidence recall 72.95 to 80.65; RAPTOR small QASPER gains (+0.5 F1); SAC (arXiv 2510.06999) halves wrong-document picks on LegalBench-RAG; German BGB chunking (arXiv 2605.19806) keeps structural units best. No legal paper reports multi-provision-of-one-procedure questions separately. Candidates: section summary nodes with sibling expansion; sibling-count triggered merge with a token cap; annex summary prefix.

## R95. Sibling merge with a cap (26 Nov, dev 176, $0)
eval/sibling_merge.py: a section (id up to its last "/") with at least T пункты in the top 12 adds its next C пункты by cosine to the query (max 6 added), vs adding as many next-ranked пункты. Rule set before the run: paired CI above 0, mean > 0 in both halves.
- T2 C2 +0.007 (CI -0.009 to +0.024), T2 C4 -0.001, T3 C2 +0.008 (CI -0.005 to +0.022), T3 C4 -0.000. Halves split in sign for every arm. Multi-act -0.007 to +0.006, CIs about ±0.035. Adds 19 to 29 gold, but the next-ranked list adds about as many.
- Dropped. Embedding-2 already ranks the closest siblings next; the missing siblings (R93: ranks 31 to 250) are not close to the question either, so cosine-to-question cannot pick them. What links them is the procedure, not the wording.

## R96. Section nodes as mean vectors (26 Nov, dev 176, $0)
Check first: of 124 missing multi-act gold пункты, 45 sit in a section already in the top 12 (median section 35 пункты), 79 in a section with nothing shown. eval/section_nodes.py: section vector = normalised mean of its пункт vectors (1141 sections); the S best sections not shown add their P пункты closest to the query, vs as many next-ranked. Free stand-in for LLM section summaries (about 2.5M input tokens, $2 to $3, not run).
- S1 P2 -0.011 (CI -0.020 to -0.001); S2 P1 -0.007; S2 P2 -0.020 (CI -0.036 to -0.003); S3 P1 -0.018 (CI -0.031 to -0.004). Multi-act -0.016 to -0.034. Only 3 to 6 gold added in total.
- Dropped, and significantly worse than plain next-ranked. Unshown sections found by meaning are not the gold sections. LLM summaries not worth $2 to $3 on this evidence.

## R97. Act reference graph (26 Nov, dev, $0)
eval/act_graph.py: edges from the text by regex. An act's own date and number come from documents.adopted_by ("12.10.2022, № 393"); a пункт citing "от 12 октября 2022 года № ПП-393" links its act to that act. Also "статьи N Таможенного кодекса" to Code articles. 301 acts, 117 cite others, 201 act edges; 92 пункты cite 111 Code articles.
- Reach: of 40 missing gold acts on multi-act dev questions, 21 are linked to an act in the top 12 (13 cited by it, 11 citing it). Missing gold Code articles cited by a shown пункт: 2.
- Expansion (linked unshown acts by best rank, their best-ranked пункты, vs as many next-ranked): acts 1 per 1 -0.003; 1 per 2 -0.003; 2 per 1 +0.002; 2 per 2 -0.006; 3 per 1 +0.004 (CI -0.016 to +0.025). Multi-act at most +0.010, CIs about ±0.035. Halves disagree in four of five arms. Dropped as a search add-on.
- Reading: the graph finds the right act half the time, but the пункт chosen inside it by rank is mostly not the gold one. Same wall as R95/R96: picking the пункт inside a found act.

## R98. HyDE on embedding-2 (26 Nov, dev 176, flash wrote 176 made-up пункты, Google about $0.10)
eval/hyde_e2.py, same HYDE prompt as R33 (no examples, no golden details), cached in eval/hyde-dev-flash.json. Keyword side keeps the question. Rule set before the run: gold@12 gain over today with paired CI above 0 and mean > 0 in both dev halves.
- hyde (made-up пункт vector alone): @12 0.777, -0.017 (CI -0.055 to +0.021). Fails.
- mix (normalised mean of question and made-up пункт vectors): @12 0.794 to 0.823, +0.029 (CI +0.003 to +0.055), halves +0.010 / +0.046. PASSES. Multi-act +0.048 (CI +0.009 to +0.087). @30 0.877 to 0.909.
- First search change to pass on embedding-2. Next: confirm once on val, same rule, before any end-to-end run.
- Val confirmation (same day, 52 val items with gold and a saved rewrite from score-val-fixed12-flash-tuned, about $0.03): base @12 0.714. mix 0.756, +0.042 (CI +0.014 to +0.071), halves +0.052 / +0.030; multi-act +0.085 (CI +0.028 to +0.141). @30 0.836 to 0.835 (flat). hyde alone +0.009 (CI -0.042 to +0.059). CONFIRMED on val: mix is a kept search change, pending the end-to-end run. Made-up пункты cached in eval/hyde-flash.json (dev and val).

## R99. Gap search with a fresh flash judge (26 Nov, dev 74 multi-act + 30 single-act, Google about $0.5 to $0.9)
eval/gap_fresh.py: app/rag/gaps.find_gaps with the app GAPS prompt, flash (answer_llm) sees today's embedding-2 top 12; app fill rule (2 of first 5 new per query, unseen acts first, at most 4). Judge output in eval/gap-fresh-dev.json. A first attempt called graph.llm (OpenAI mini) and was stopped by the invalid key, $0. Rule set before the run: multi-act gold shown vs as many next-ranked, CI above 0 and both halves > 0; controls under 1 non-gold added.
- Multi-act: base 0.639, + gap 0.689, + next 0.665; gap vs next +0.024 (CI -0.006 to +0.053), halves +0.039 / +0.007. Flash asked only 0.6 queries per question, 1.2 пункты added.
- Controls: judge flagged 8 of 30 (R57's mini: 28 of 30), non-gold added 0.73 (passes), gap vs next +0.000.
- Verdict: fails (CI touches 0), but the best gap result on embedding-2 (R93 +0.013) and the noise problem of R57 is gone. Not stacked; kept as the next candidate if HyDE plus contextual retrieval leave multi-act short.

## R100. Relative score fusion, Weaviate's hybrid option (26 Nov, dev 176, $0)
eval/score_fusion.py: min-max scaled ts_rank_cd and cosine scores, fused = A * vector + (1 - A) * keyword, vs our RRF 1:3 with the same vector. Rule: CI above 0, both halves > 0.
- Question vector (RRF 0.794): A 0.5 -0.027 (CI -0.045 to -0.008); 0.65 -0.004; 0.75 -0.005; 0.85 -0.009. No gain.
- HyDE mix vector (RRF 0.823): A 0.5 -0.038; 0.65 +0.003; 0.75 +0.008; 0.85 +0.014 (CI -0.005 to +0.032), halves +0.025 / +0.003. Fails (CI touches 0).
- Dropped. RRF stays; no reason to move to Weaviate for its fusion.

## R101. Cost probe: contextual retrieval and doc2query (26 Nov, flash, 50 random chunks seed 101, about $0.08)
eval/context_probe.py, prompts eval/prompts.CONTEXT and DOC2QUERY; outputs in eval/context-probe.json. Contextual input: act title + up to 4000 chars of the same section's other пункты + the chunk.
- Measured per chunk: contextual 1253 input + 71 output tokens; doc2query 306 input + 45 output.
- For all 17,207 chunks: contextual 21.6M in + 1.2M out; doc2query 5.3M in + 0.8M out.
- At the flash rate reported by third-party pages ($0.75 / $3.75 per M, intro until 31 Dec 2026, not confirmed on Google's own page): contextual about $21 standard, about $10 batch; doc2query about $7 standard, about $3.4 batch. Plus re-embedding (not priced). Both above the $3 per round cap: owner decision.
- Quality by eye on the first chunks: context sentences name the procedure and the step in the act's terms; doc2query gives 3 everyday questions or "-" for non-answering пункты.

## R102. Annex names in the heading path (26 Nov, dev 176, re-embedding 2,015 chunks, cents)
eval/annex_names.py: 2,117 chunk paths carry a bare annex label (ПОЛОЖЕНИЕ 1,334, ПЕРЕЧЕНЬ 466, УСТАВ 176, ...); 2,015 get the annex name from its intro chunk ("ПОЛОЖЕНИЕ о порядке ..."), re-embedded with the ingest text and prefix (eval/annex-vectors.json) and re-indexed for keywords in a TEMP table. Both arms searched the same way in Python (exact cosine, ts_rank_cd, RRF 1:3); the baseline reproduces 0.794 / 0.823. Diagnosis first: 27 of 149 missing dev gold пункты sit in those chunks.
- Question vector: 0.794 to 0.799, +0.005 (CI -0.013 to +0.024), halves +0.002 / +0.009.
- HyDE mix vector: 0.823 to 0.826, +0.003 (CI -0.002 to +0.008), halves +0.006 / +0.001.
- Fails the rule (CI touches 0). Positive and harmless, but too few missing gold sit there. Not adopted on its own; a data-quality fix worth folding into the next re-ingest.

## R103. HyDE written by gpt-4.1-mini, the rewrite model (26 Nov, dev 176, OpenAI about $0.10)
eval/hyde_e2.py with HYDE_WRITER=mini (eval/runs/hyde-mini.json): same HYDE prompt, same rewritten questions; only the writer differs from R98. Rule as R98.
- hyde alone: -0.028 (CI -0.066 to +0.011). mix: 0.794 to 0.809, +0.015 (CI -0.015 to +0.045), halves +0.023 / +0.008; multi-act +0.053 (CI +0.019 to +0.088); @30 0.882.
- Fails overall (flash mix +0.029, CI above 0); multi-act gain about the same as flash. Mini's made-up пункты help less on single-act questions.
- Decision input: flash writes HyDE (R98); if flash fails or times out, mini's HyDE is a measured second best (+0.015), then the plain question vector.

## R104. End-to-end dev: HyDE mix vs today's search, Flash Decide and answer (26 Nov, dev 217, $2.81 Google, $0 OpenAI)
Fixed context from `eval/hyde_fixed.py` (arm A `eval/fixed-dev-e2.jsonl`, arm B `eval/fixed-dev-e2-hyde.jsonl`), run with `eval/e2_run.py` (saved rewrite per last turn, no OpenAI calls; 27 last turns without a saved rewrite ran on their own text in both arms). Outputs `eval/score-dev-e2-flash.jsonl`, `eval/runs/score-dev-e2-hyde-flash.jsonl`. Keep rule, set before the run: F1 gain with paired CI above 0, status not worse.
- All 217: A 0.685, B 0.701, +0.015 (CI -0.018 to +0.049), halves -0.002 / +0.028. Status right 183 vs 186.
- Multi-act 74: 0.516 to 0.567, +0.051 (CI +0.004 to +0.099), halves +0.069 / +0.033. Single-act 102: -0.014 (CI -0.057 to +0.029).
- E 21: +0.065 (CI +0.017 to +0.112). C 23: +0.070 (CI -0.015 to +0.155).
- Multi-act gold fate (286): cited 119 to 130, shown not cited 43 to 50, never shown 124 to 106. s3-a04: base law lex-13906/main/st-7 never shown in A, all 3 gold cited in B.
- Cost measured: A $1.48, B $1.34 ($0.0062 to $0.0068 per question).
- Verdict: fails the overall keep rule; passes on multi-act and procedure. Next: val run (~$0.5) before any app change. Reported to the mentor as section 11 of the Google Doc report.

## R105. Scoring code cross-checked with Ragas ID metrics (26 Nov, $0)
`eval/ragas_check.py` (ragas 0.4.4, `_IDBasedContextPrecision` / `_IDBasedContextRecall`, no LLM). On R104's runs, answerable items with the right status: A 150, B 152. Citation F1 from Ragas P and R equals eval.score's F1 on every item (0 mismatches): 0.771 and 0.776. Context recall on the 12 shown: 0.835 and 0.860. This checks the scoring arithmetic only; both tools read the same model-written gold. Also measured for the explainer (s3-a04): the OR keyword query matches 16,029 of 17,207 chunks; the base law st-7 is vector rank 11, fused rank 13 (0.04225 vs 0.04286 at 12), shown at 10 with HyDE. Golden dev and val exported to reports/golden-csv/ for an expert check (test not exported).

## R106. HyDE as a separate search fused by RRF, mentor's idea (26 Nov, dev 176, $0)
eval/hyde_e2.py arm sep: two hybrid searches (question vector, made-up пункт vector), ranked lists fused by RRF k 60 (keyword side in both). Same cached flash пункты and rewrites as R98. Rule as R98, set before the run.
- sep: @12 0.809, +0.015 (CI -0.017 to +0.047), halves -0.011 / +0.038; multi-act +0.037 (CI +0.003 to +0.070); single-act -0.001. Fails.
- mix (R98) on the same run: +0.029 (CI +0.003 to +0.055); single-act +0.015, multi-act +0.048.
- The premise does not hold at search level: mix does not hurt single-act search (+0.015). R104's single-act -0.014 end to end (CI -0.057 to +0.029) comes after search, or is noise. Mix stays.

## R107. The 0.45 similarity gate on embedding-2, mentor's point 1 (26 Nov, dev, $0)
Best cosine of the top chunk per dev question (saved rewrites, cached vectors, exact SQL), vs app MIN_SIMILARITY 0.45 (app/graph.py:77).
- OpenAI column (105 of 217 with a cached vector, all answerable): median 0.606, min 0.478, 0 below 0.45. The mentor's "24 answerable below 0.45" is not reproduced on dev rewrites (source table not checked).
- embedding-2 (all 217): answered median 0.764 (min 0.691), not_found 0.753 (min 0.705), clarification 0.768 (min 0.721). 0 below 0.45.
- On embedding-2 the gate never fires, and not_found and answerable overlap fully, so no cosine value can separate them. Remove the gate when the app switches to embedding-2; not-found stays Decide's call.

## R108. Literal-match not-found check, mentor's point 6 (26 Nov, dev, $0)
Free proxy (scratch script): share of the question's Russian stems (Postgres to_tsvector) found in the пункты Decide selected, on R104's dev runs, rows with status answered.
- Flash with tuned prompts answered 0 not_found items in either run (F already 23/23 on dev, 10/10 on val): nothing left to catch. The mentor's F 0.60 on test comes from the gpt-4.1 pipeline.
- Real answers cover only a median 0.42 of the question's stems; a 0.4 gate would hold 63 of 150 right answers.
- Dropped: no loss to fix with flash, and the check would refuse many good answers. With R63 (number check, dropped), a literal check is closed. Recheck F on val/test only if the answer model changes.

## R109. Decide in exclude mode, mentor's point 5 (26 Nov, dev 217, Decide only, Google about $0.6)
eval/exclude_screen.py, prompt eval/gemini_prompts.DECIDE_EXCLUDE (step a: keep a пункт unless clearly about another subject). Same 12 shown and rewrite as R104 arm B; B's saved picks are the select arm (B's status is the final pipeline status). Rule set before the run: gold picked up with paired CI above 0; non-gold picks up at most 0.5 per item; wrong statuses not up.
- Gold picked 283 to 293, +0.046 per item (95% CI +0.00003 to +0.092): passes, but only just.
- Non-gold picks 0.76 to 1.12 per item, +0.36: passes the at-most-0.5 rule. Wrong statuses 31 to 27: passes.
- Verdict: screen passes. Next is one end-to-end dev run with exclude mode against saved R104 arm B, estimated about $1.34 Google. It needs separate approval.

## R110. Stage attribution and blinded gold audit packet (27 Nov, dev and val, $0)
`eval/gold_audit.py` reads saved runs only for the diagnostic, then creates a review CSV from local chunk text. It never calls an API, reads test, or edits golden labels. The CSV hides original gold IDs, expected status, reference answer, and model answer. It shows the question and a deterministic shuffled union of old gold, retrieved, cited, and previously flagged acceptable-alternative provisions, so an expert can select status and support independently.
- R104 HyDE dev run, 217 rows, 176 with citation gold: 125 gold provisions not shown in top 12, 55 shown but not selected by Decide, 22 selected but not cited. Single-act (102 items): 19 / 22 / 5. Multi-act (74): 106 / 33 / 17. These are stage-loss counts, not independent causes: a gold provision can be absent before later stages.
- `reports/bottleneck-stage-diagnostic-2026-11-27.csv` is the row-level trace. Retrieval/top-12 allocation is still the largest loss, especially multi-act, but Decide and generation retain enough loss to test only after causal attribution.
- `reports/golden-audit-packet-2026-11-27.csv`: 30 blinded cases, 15 dev and 15 val, types A 4, B 4, C 4, D 4, E 7, F 2, G 3, H 2. It is a proposal packet only. No gold change is valid until a human customs-law reviewer records a decision before looking at experiment outcomes.

## R111. Full system and all-400 gold integrity audit (27 Nov, $0; owner explicitly approved label-only test access)
Read-only audit of live code, the 26 Nov architecture report, experiment history, saved dev/val traces, and all 400 final gold rows. Test was read only for structural label integrity: no test run, score, retrieval, prompt, or tuning was performed. Full report: `reports/Full RAG system audit 2026-11-27.md`; detailed notes in `research_notes/Full RAG system audit/`.
- Gold integrity: all 400 final rows pass schema, type/status, source-ID existence, duplicate, split-leakage, and source-text checks. All 852 unique seed/citation IDs resolve to local text. Finalization chain reconstructs for 398 of 400; `test:s4-c11` and `test:s4-c12` need provenance repair. The generator, judge, and attorney-role reviewer were all Claude sub-agents, not humans.
- Human legal-review queue before any gold revision: one repealed source (`test:s3-i14` / lex-5788310); 70 items touching sources whose local status is unknown; seven seed-to-final authority handoffs; two inferred source boundaries. These are review flags, not findings that the labels are legally wrong.
- System diagnosis: R104 HyDE dev stage trace remains 125 gold not shown, 55 shown not selected, 22 selected not cited; multi-act contributes 106 / 33 / 17. Current app defaults are still the older OpenAI embedding plus cross-encoder profile. Gemini embedding-2 plus Flash is the simpler measured candidate, not yet promoted: overall end-to-end dev F1 +0.015 (CI -0.018 to +0.049) requires confirmation on val.

## R112. Primary-source research on gold risks and bottleneck actions (27 Nov, $0)
Source research only, no gold, corpus, metadata, or test edits. Details: `reports/Gold corrections and bottleneck plan 2026-11-27.md`, `research_notes/Gold corrections and bottlenecks/`.
- `test:s3-i14` intentionally asks a not-found question and already identifies the replacement for repealed lex-5788310 (officially repealed 8 Feb 2026; replacement Resolution 700, Appendix 3). Keep its status and no-citation gold unchanged.
- Official Lex records for all 38 distinct locally `unknown` documents have no repeal banner. Proposed future action is metadata-only normalization to `in_force`, with Lex IDs, URLs, and verification date retained. This does not establish provision-level freshness and does not change gold.
- Keep six authority handoffs and both inferred-boundary citations. One proposed dev-only gold completeness change: `dev:s2-a17` retains lex-5131865 p-8 and adds lex-5131865/pril-1/p-2, which links the Centre to the 20-day list-examination procedure. It requires a separate approved patch.
- `test:s4-c11` and `test:s4-c12` have source-supported conclusions but missing authorized post-review citation mutations. Quarantine them from provenance-sensitive claims until their chain is repaired. Do not change test labels from this research.
- For performance, next free step is an oracle-style rank-13-to-30 one-for-one exchange-frontier diagnostic on saved dev traces. It is not a deployable policy unless it yields a pre-registered label-free trigger with zero shown-gold evictions. The next paid step remains Decide exclude mode end-to-end on R104 HyDE context, about $1.34 Google, only after explicit approval.

## R113. Multi-act exchange frontier oracle (27 Nov, dev 74 multi-act, $0)
`eval/gold_audit.py frontier` reconstructs each R104 HyDE mix hybrid ranking from cached vectors and local SQL (all 74 reconstructed top 12 exactly), then asks an oracle-only question: can a gold provision at ranks 13 to 30 from an act absent from the recorded top 12 replace the lowest-ranked non-gold shown provision? Output: `eval/runs/exchange-frontier-dev-r113.jsonl`.
- 11 of 74 multi-act items have such an eligible companion, at ranks 14, 17 to 20, or 30. The other 63 have no candidate meeting this narrow condition.
- Oracle gold recall: +0.028 (95% CI +0.009 to +0.047). Complete required-act coverage: +0.054 (CI +0.021 to +0.087), halves +0.064 / +0.044. Passes the pre-set headroom screen.
- This is not a system change: gold chooses both the companion and the non-gold eviction. Next only with owner approval: a new free label-free policy simulator, whose trigger must be declared before its dev result and must preserve shown gold without using labels at runtime.

## R114. Label-free absent-act exchange policy (27 Nov, dev 74 multi-act, $0)
`eval/gold_audit.py policy`, registered before the run: add the first rank-13-to-30 provision from an act absent from top 12, remove the lowest-ranked provision from an act represented at least twice, at most once per question. Keep only if complete-act coverage CI above 0 with both halves positive, overall gold recall non-negative, and zero shown-gold evictions. Output: `eval/runs/exchange-policy-dev-r114.jsonl`.
- 68 of 74 questions exchange; 6 exchanges evict shown gold. Gold recall -0.007 (95% CI -0.031 to +0.017). Complete-act coverage +0.014 (CI -0.021 to +0.048), halves +0.042 / -0.016.
- Verdict: dropped. R113's oracle headroom cannot be turned into this label-free act-diversity rule. It repeats R83's result with a narrower policy: generic diversity cannot identify the right companion provision safely. No allocation end-to-end arm.

## R115. Decide exclude mode, end to end (27 Nov, dev 217, approved Google run)
Same fixed HyDE context as R104 arm B, same Flash answer prompt and saved rewrites; only Decide used the R109 exclude wording. Compared with saved R104 B. Pre-set keep rule: overall strict citation F1 paired CI above 0, no material status or precision regression, no multi-act regression.
- Decide stage passes again: selected gold recall +0.022 (95% CI +0.002 to +0.042). But final cited gold recall +0.010 (CI -0.007 to +0.027), not beyond noise.
- Strict F1 0.701 to 0.705, +0.004 (CI -0.017 to +0.026): fails. Precision -0.005 (CI -0.031 to +0.021); non-gold final citations 0.502 to 0.590 per item. Correct statuses 186 to 192, but paired status +0.028 (CI -0.0005 to +0.056); multi-act F1 -0.009 (CI -0.040 to +0.022).
- Verdict: dropped. More retained evidence reaches Decide but does not become reliable final citations. `eval/exclude_screen.py`, `DECIDE_EXCLUDE`, and the eval runner flag were deleted. Saved output `eval/runs/score-dev-e2-hyde-exclude-flash.jsonl` remains for replay and analysis. No val run.

## R116. HyDE end-to-end validation confirmation (27 Nov, val 69, approved Google run)
Same Gemini embedding-2 search and tuned Flash Decide and answer configuration as R104. The only arm difference is fixed retrieval context: normal hybrid versus the R98 HyDE vector mixture. Both arms used the same 69 validation items and saved rewrites. Keep rule registered before scoring: overall strict citation F1 must improve with paired 95% CI wholly above zero; multi-act is reported separately, not a substitute for the overall decision.
- Overall: strict citation F1 0.670 to 0.662, -0.009 (95% CI -0.038 to +0.021). Status accuracy 0.841 to 0.841; precision 0.750 to 0.751; recall 0.657 to 0.650.
- Multi-act (26 items): F1 0.496 to 0.515, +0.019 (CI -0.004 to +0.042). The direction is promising but remains statistically inconclusive and cannot offset the overall result.
- Verdict: dropped. Do not promote HyDE to the default Gemini or application pipeline. Preserve saved arms `eval/score-val-e2-flash.jsonl` and `eval/runs/score-val-e2-hyde-flash.jsonl` for replay. The first HyDE output had a resumable-run artifact during execution; the final paired score used the 69 exact val IDs present in both outputs.

## R117. Root-cause preparation: source currency, complementary headroom, and frozen LLM audit (27 Nov, free)
No production or gold change. The earlier proposal to normalize 38 local `unknown` document statuses to `in_force` was withdrawn: absence of a Lex repeal banner is insufficient. A header-only live Lex check confirms document-level repeal for `lex-5670118` (21 Jul 2026, Resolution 393; one test item) and `lex-6524632` (26 Mar 2026, Resolution 114; six dev and one val items). The remaining 36 records have no repeal header but no stored positive current-status evidence, so remain `unknown`. Do not edit any gold label until each affected proposition is checked against the replacement text.
- NotebookLM comparison, completed 39-question shared subset: NotebookLM F1 0.651, R58 F1 0.667, per-question best-of-both oracle 0.763. Each system uniquely wins 12 items, with 15 ties. This is descriptive evidence of complementary headroom, not a tuning target because the subset is test-derived.
- `eval/llm_audit.py` builds an immutable 30-dev / 20-val, group-aware diagnostic bundle from saved normal-Gemini runs. It excludes contexts containing the two confirmed repealed acts, saves the exact evidence snippets and prompt SHA-256 hashes, and has `dry`, `run`, and `report` modes. The frozen lock `eval/runs/llm-audit-lock.jsonl` has 50 rows. Dry run: 242,679 input tokens and at most 20,000 output tokens, approximately $0.13 with the configured small OpenAI judge. No judge call has been made. The audit measures citation entailment, faithfulness, completeness, reference alignment, and status justification as exploratory diagnostics only; deterministic citation F1 remains primary.

## R118. Frozen LLM grounding audit, dev calibration (27 Nov, 30 items, approved OpenAI run)
The first 30-call prompt was discarded as calibration-only: it let the judge import reference-answer claims into the faithfulness list for refusal cases. The rubric was corrected to extract claims only from the system answer, return no substantive claims for a pure refusal, and hash the complete system rubric plus item prompt. A fresh lock was built; the corrected run is `eval/runs/llm-audit-results-v2.jsonl`.
- Status justification: 30/30. Citation/claim support: 57 supported, 0 partial, 0 unsupported claims. Completeness: 29 complete, 1 not applicable. Reference alignment: 25 agrees, 2 partially agrees, 3 cannot assess. All model confidence values were high.
- Interpretation: this is evidence that the sampled answers are grounded in the *shown* evidence, not proof that retrieval found the legally correct source. `s2-d10` demonstrates the distinction: the not-found output is justified by its shown context, but the reference answer requires a tariff rule absent from that context. Do not use this audit as a headline correctness score or as evidence that gold is fully sound.
- Next: before spending on val, decide whether this calibration is sufficiently coherent for a report-only val confirmation. A stronger calibration would compare citation-entailment labels against a pre-specified manually checked or otherwise independent evidence sample. Deterministic citation F1 remains the promotion score.

## R119. LLM citation-judge calibration: not reliable enough (27 Nov, 30 dev rows, approved OpenAI run)
Frozen `eval/runs/cite-judge-calibration-dev.jsonl` used existing labelled citations from the normal Gemini dev run: 12 known wrong, 9 partial, 21 extra-valid, and 1 equivalent citation; rows involving the two confirmed repealed acts were excluded. Cost dry run was about $0.03. `eval/runs/cite-judge-calibration-results.jsonl` was compared only to existing labels, not used to change a result.
- 88 citation pairs overlap the existing labels. Keep/drop agreement is 62/88, 70%.
- Critical error pattern: the judge labelled 9 known wrong and 5 known partial citations `NECESSARY`; it emitted `WRONG` zero times. It is generous, not conservative.
- Simulated post-hoc filtering does not establish a safe effect: dropping judge `WRONG` changes F1 by 0; dropping `WRONG+PARTIAL` changes F1 +0.036 with CI -0.001 to +0.073; necessary-only is +0.006 with CI -0.052 to +0.065.
- Verdict: do not run the val grounding confirmation, do not use this judge as a production sentence filter, and do not make it a headline metric. It may remain a qualitative trace diagnostic. Deterministic citation F1 remains the deciding score.

## R120. Completed NotebookLM external baseline and gold-risk triage (27 Nov, test-derived comparison only, $0)
The owner completed the existing 70-question NotebookLM sheet using only the twelve uploaded corpus files. The exported workbook is retained as `reports/notebooklm/questions-complete-2026-11-27.xlsx` (SHA-256 `449b8a81d7e5563fa76cdfe36c4609af1af56bec407cef02e8e46f9a5a63bdc4`). `eval.notebooklm` now has a standard-library XLSX fallback, so this offline scorer does not require `openpyxl`.
- Validation: 70 populated answers, every one had an explicit status, and zero cited IDs were outside the uploaded corpus. The workbook also has 929 blank formatted rows, which are ignored.
- Same 70 test rows: NotebookLM status accuracy 0.929, P 0.580, R 0.792, F1 0.641. R58 status accuracy 0.843, P 0.720, R 0.623, F1 0.630. F1 difference +0.002, 95% CI -0.083 to +0.086. NotebookLM's status advantage is +0.086, CI +0.009 to +0.163.
- Per-question max of the two systems is 0.762. NotebookLM wins 25 rows, R58 wins 23, and 22 tie. This is complementary headroom, not an accuracy ceiling and not a test-tuning objective.
- The models share four wrong statuses and seven zero-F1 rows. Exact local corpus review confirms five as valid gold and system failures: `s3-h08`, `s4-d12`, `s3-o08`, `s3-k06`, and `s4-f03`. Two G labels, `s3-o01` and `s3-l15`, are candidates for a later declared `test-v1.1`: their source text gives a conditional answer, so clarification may be unnecessary. Test v1.0 remains unchanged.
- Full candidate ledger: `research_notes/Gold corrections and bottlenecks/gold-v1.1-candidates.md`. Do not use these test-derived findings for retrieval or prompt tuning.

## R121. Versioned current-law corpus refresh and affected-row audit (27 Nov, about $0.04 OpenAI embeddings)
Official Lex replacements were downloaded, source-hashed, parsed reproducibly, and added without deleting historical sources: `lex-8343102` (Resolution 393, 111 chunks) and `lex-8096631` (Resolution 114, 94 chunks). The local records for old `lex-5670118` (36 chunks) and `lex-6524632` (66 chunks) are now explicitly `repealed`; all old chunks remain available for provenance. Final database check: both new acts are `in_force` and have 205/205 vectors.
- A parser-title issue was caught before finalization, so the two source files were re-synced. The two embedding inputs were 146,101 and 144,649 tokens, about $0.04 combined at the configured `text-embedding-3-large` rate.
- New current-law equivalents are clear for dev `s0-04`, `s0-06`, `s0-09`, `s0-15`, and val `s3-l01`, principally `lex-8096631/part-1/p-2` and p-55. `s0-01` needs a different current authority and `s0-08` is superseded by the new information-system workflow. The old export-compensation rule behind test `s3-i09` is repealed without a successor in Resolution 393. No gold change was made. Full review: `research_notes/Gold corrections and bottlenecks/dev-val-current-law-review.md`.
- Safety finding: production retrieval currently does not join `documents` or use the status field. Thus a `repealed` label alone does not stop a source being retrieved. A status-aware exclusion is a separate dev then val experiment, to be assessed only after the proposed dev/val benchmark revision is stable. Test stays frozen.

## R122. Current-law retrieval safety guard (27 Nov, $0)
`app/retrieval.py` now joins `documents` on both hybrid-search branches and inside-act search. With the default `RETRIEVE_REPEALED=0`, it excludes only records explicitly marked `repealed`; `unknown`, `in_force`, and null statuses remain searchable. The original chunks remain in the corpus and can be deliberately included only by setting `RETRIEVE_REPEALED=1` for a historical-law query or evaluation.
- Offline regression: `tests/test_retrieval.py` verifies the guard parameter on the normal path. Live read-only local Postgres check for "компенсация расходов" returned 436 rows across 57 acts and zero hits from the two verified repealed IDs (`5670118`, `6524632`). No embedding or model API was called.
- This is a legal-safety default, not an F1 claim. No gold, dev score, val score, or test data was changed. A future benchmark must state this retrieval-policy version.

## R123. Dev/val current-law gold candidate resolution (27 Nov, $0)
The official replacement-text review now classifies all seven dev/val rows whose gold cites repealed `lex-6524632`. Five are evidence-correctable: `dev:s0-04`, `s0-06`, `s0-09`, `s0-15`, and `val:s3-l01`. Four need a direct citation substitution to `lex-8096631`; `s0-09` additionally needs its reference answer rewritten around current p-2 and p-56. `dev:s0-01` is unresolved because the new regulation does not reproduce its border-officer claim. `dev:s0-08` describes a superseded manual workflow and is a quarantine candidate, not a citation swap.
- No label was overwritten. The exact old-to-new ledger and re-baseline protocol are in `research_notes/Gold corrections and bottlenecks/dev-val-current-law-review.md`.
- The next end-to-end re-baseline is paid. Existing comparable full-dev Gemini runs cost about $1.34, which is above the $0.50 authorization. It requires a new explicit cost approval. Test remains frozen.
- The subsequent dev-only oracle is registered before execution: same prompts and 12-item context, containing v1.1 gold provisions plus deterministic saved-context distractors, with no gold answer or instruction in the prompt. Its paired contrast against the re-baseline will identify whether retrieval/allocation or Decide/answer remains the larger observed loss. It is also about $1.34 and requires separate approval.

## R124. Free current-law successor retrieval check (27 Nov, $0)
With the normal OpenAI-vector profile, cached query vectors, local Postgres, and the new default repealed-act guard, all five legally identified successor provisions were absent from the returned candidate pool: `lex-8096631/part-1/p-2` for dev `s0-04`, `s0-06`, and `s0-15`; p-2 and p-56 for `s0-09`; and p-55 for val `s3-l01`. The four dev rows used saved standalone rewrites; val used its cached raw question because its old rewrite has no cached OpenAI vector. All five had zero stale hits from the two verified repealed acts.
- This is a retrieval observation, not an F1 result. It establishes that the status guard is operating but the newly ingested current procedure has no coverage under this query profile. Do not produce a v1.1 benchmark score yet: a citation update would mix legal-corpus repair with a known retrieval failure.
- Next is free diagnosis of the new-act title/path and keyword terms, followed by one pre-registered retrieval-only change tested on these five rows plus unchanged dev recall. No model call is required.
- Diagnosis: Resolution 114 is Uzbek-language text while the affected questions and rewrites are Russian. Local Russian full-text queries produced zero hits from `lex-8096631` for representative bilateral, transit, and permit-validity queries. The next candidate is a generic source-language and Russian-alias keyword-index mechanism, not a question-specific boost. It must first show all five successors entering the dev candidate pool with zero top-12 gold loss on unchanged dev; only then may its val check be read. Dense re-embedding is a separate paid corpus change.

## R125. Restore original-corpus evaluation scope (28 Nov, $0)
The owner chose the conservative benchmark policy: answers must be retrieved from the originally supplied corpus only. Successor acts downloaded during source-currentness research remain preserved locally, but may not silently replace original evidence, alter gold, or enter normal retrieval until a mentor approves a broader corpus version.
- `documents.searchable` is now the generic corpus-scope control. It defaults to true for original documents. The two successor documents declare `Corpus scope: research_only`, so `lex-8096631` and `lex-8343102` are `searchable=false`; original repealed acts remain `searchable=true` but are excluded by the R122 status filter.
- Focused tests: 32 passed. Metadata-only re-sync embedded zero chunks. Read-only normal-search check verified zero results from all four IDs: old repealed `5670118`, `6524632` and research-only successors `8096631`, `8343102`.
- R124's Russian-alias proposal is deferred, not rejected. It is relevant only if a mentor authorizes the successor acts as part of a new corpus benchmark.

Later on 28 Nov, the owner removed the two downloaded successor source files and their local database records. The original corpus remains the only retained corpus scope. The preceding current-law research is preserved as a historical note, not an available retrieval source.

## Nizom repository review (28 Nov, read-only research, $0)

Reviewed upstream commit `2ece570ea1d5d8460e1fe5270211f672d56ad5a5`: README, experiment-log sections, MCP design, evaluation implementation, quote verifier, embedding training script, and retrieval implementation excerpts. Source: https://github.com/muzaffar-murodovich/nizom . This is not a reproduction of its reported scores or a complete security audit.

- `qat'iy` means strict original-label scoring. `evaluation.first_rank` accepts ANY expected article. This is alternative evidence, not a solution to requiring ALL complementary provisions across acts. Their Recall@10 is a question-level hit rate, not our final citation F1. README reports strict 0.822 versus judge-expanded 0.875 on its 208-question set.
- Their quote verifier checks a minimum-five-word normalized substring in source text. This establishes quote existence, not legal applicability or answer sufficiency. Our R119 judge failures require calibration before any analogous automated acceptance. Preserve distinctions between equivalent evidence, complementary evidence, background, and wrong evidence; never replace multi-act gold with a flat OR list.
- HNSW approximate versus exact retrieval uncovered a large upstream infrastructure loss. Recheck our live filtered queries against exact search using identical cached vectors and corpus eligibility. Our pool already sets ef_search to at least twice SEARCH_DEPTH, and earlier exact experiments exist, so upstream's failure cannot be presumed here.
- Upstream's IDF keyword gain is not a fresh untested fix for us: R88 already improved standalone keyword recall substantially without improving fused top-12 recall. Do not repeat that experiment without new evidence.
- Epochs refer to passes over embedding/reranker training pairs, not repetitions of evaluation. Upstream trains e5-small with contrastive in-batch negatives and reports seed variation. Fine-tuning is a possible later direction, but multi-act companion provisions and valid alternatives must not become false negatives. Its reported GPU cost excludes some broader data-generation/deployment costs and does not estimate our run.
- MCP endpoint documented as https://nizom.org/mcp with Google OAuth, 30 searches/day and 200 other requests/day. No Nizom tools are connected in this session. Use as an external evidence-discovery aid only; map any candidate back to the approved original corpus before gold review. Its broader corpus must not silently enter production answers. Upstream's ten-question agent test used 3-8 tool calls and 19-61 seconds, unsuitable as evidence that an agent loop meets our latency constraint.
- Recommended next diagnosis: verify live vector-index fidelity, then review a bounded dev disagreement set with evidence quotes and per-fact support groups. Add all-required-provision coverage alongside any-hit retrieval. A promising alternative citation is a review candidate, not an automatic gold correction.
- Correction to earlier advice: neither similarity to NotebookLM nor the corpus-scope report proves an accuracy ceiling. Rows touching excluded gold acts are scope-conflict flags, not proven unanswerable questions; other supplied acts may answer them. Saved-run subset scores are not post-filter end-to-end results. Gold corrections should depend on source evidence, never on whether retrieval can achieve them.

## R127. Original question plus rewrite retrieval screen (28 Nov, free, registered before results)

`eval/raw_rewrite_check.py` compares normal Gemini embedding-2 hybrid retrieval on saved rewrites against equal-weight RRF of raw-question and rewrite hybrid rankings, k=60. No reranker or API calls. Single-turn questions use both texts; follow-ups retain the standalone rewrite in both arms. All 170 answerable dev items whose gold acts are searchable have cached inputs; six excluded-act rows and 41 no-citation F/G rows are reported separately. No citation-recall conclusion applies to F/G.

Keep rule: grouped paired 95% interval for recall@12 wholly above zero, positive differences in both deterministic group halves, and no decline in full-gold-set coverage@12. Single-act and multi-act results reported separately. Validation only after dev passes. Live retrieval is also compared with the same SQL under index/bitmap scans disabled; vector top-SEARCH_DEPTH overlap is measured. This diagnoses current filtered-query fidelity, not a new embedding model. Exact retrieval here is a reference, not a proposed production configuration.

Completed result: 170 rows, 106 golden groups. Recall@12 0.796912 to 0.803550, delta +0.006639, grouped 95% CI approximately [-0.007, +0.021]; both halves positive (+0.00508, +0.00809). Full-gold-set coverage 105/170 to 106/170. Multi-act (68): recall 0.637553 to 0.642630, CI [-0.027,+0.037], complete coverage unchanged at 21/68. Single-act (102): recall 0.903151 to 0.910831, CI [-0.001,+0.017]. Verdict: FAIL, no validation or paid end-to-end run, no production promotion.

Normal SQL versus forced exact: gold recall@12 difference exactly zero on all included rows; mean vector top-depth set overlap 0.999970588. This comparison provides no evidence that approximate retrieval explains the current gold loss. It compares the normal planner path with disabled index scans, without claiming every normal query used HNSW. Saved per-item rankings: `eval/runs/raw-rewrite-dev-check.jsonl`.

## R126. Corpus-aware benchmark report (28 Nov, $0)
`eval/corpus_scope.py` reports a saved run two ways without changing labels: historical strict-ID metrics over all rows, and eligible-corpus metrics excluding a row only when one of its gold acts is non-searchable, missing, or explicitly repealed. It also reports the corpus-gap acts. This is a reporting view, not a higher score and not a replacement for v1.0.
- Saved normal-Gemini dev run: 211/217 eligible, with 6 corpus-gap rows from repealed `lex-6524632`. Historical F1 0.685; eligible-corpus F1 0.689. Status 0.843 / 0.844, P 0.726 / 0.731, R 0.686 / 0.689.
- Saved normal-Gemini val run: 68/69 eligible, with 1 corpus-gap row from the same act. Historical F1 0.670; eligible-corpus F1 0.666. Status 0.841 / 0.838, P 0.750 / 0.746, R 0.657 / 0.652.
- Interpretation: corpus gaps are real but small, and they do not explain the overall performance ceiling. Continue reporting historical v1.0 as the primary result, alongside eligibility and corpus-gap counts. The report never reads test unless an owner explicitly supplies a test run.

## R128. Corpus-v2 readiness audit and bounded-chunk repair (28 Nov, $0)

Owner-directed corpus work uses only the original source scope. The two downloaded successor acts were removed from `md_files/` and local Postgres, including 205 chunks. The remaining corpus is 301 source files.

- Static ledger: `reports/corpus-v2-cleaning-ledger.csv`. It records 46 files with blank or absent status/date metadata, 21 unique structural-boundary review candidates, 119 long-heading review candidates, 104 table-layout review candidates, and 24 high-Uzbek-share documents. These overlap and are review leads, not a finding that 187 acts are corrupted. Unknown status remains unknown.
- Actual parser defect repaired: `_split_long` previously could recreate an over-limit chunk by adding repeated table context after splitting a long row. The output had 30 chunks over the configured 6,000-character limit. The repaired splitter produces 17,209 chunks, zero over the limit, and zero duplicate IDs. It adds two correctly bounded pieces without changing source wording or citation roots. `tests/test_chunker.py` covers a long table row.
- The current source headers now parse to 248 `in_force`, 9 `repealed`, and 44 `unknown` records. The two verified repealed source headers were repaired, and ingestion refuses to downgrade a known database status to `unknown` merely because a legacy source header is blank.
- Inferred boundaries require evidence review, not a global rewrite. There are 31 inferred chunks across 26 acts. For example, `lex-4587239/pril-1/p-1` preserves an unnumbered definitions block before formal paragraph 2. It is not cited by dev or val gold, so no remap is justified. Existing citable IDs remain stable.
- The extended `reports/corpus-validation-2026-11-28.csv` adds dev/val citation counts, inferred-chunk count, maximum path length, preamble-heading signal, Uzbek-annex parsing signal, and a read-only database-status comparison. It is sorted by benchmark use before warnings. All 301 current source headers match the database status. The ingestion guard now also prevents a routine re-ingest from turning `searchable=false` back to true.

No corpus-v2 source-text rewrite, vector deletion, embedding call, end-to-end run, or F1 claim has been made. Next: verify the 44 unknown-status sources from official Lex records, then review only source-language/table/heading cases that change a provision boundary or a benchmark-used chunk. Estimate changed embedding inputs only after that review.

## R129. Gemini made the active corpus-v2 runtime (28 Nov, implementation and tests only, $0)

The owner selected the measured Gemini stack for corpus-v2. `gemini-embedding-2` and `chunks.embedding_gemini2` are now the configured active embedding model and vector column; Gemini Flash is the configured rewrite, Decide, and answer endpoint. The legacy OpenAI vector column remains intact as a rollback baseline.

- `app.rag.embed_gemini` centralizes Gemini Embedding 2 for both ingestion and live retrieval. It applies Google's documented asymmetric retrieval formats: `task: search result | query:` for questions and `title: none | text:` for corpus inputs. Long chunks are split at line boundaries, embedded independently, then normalized after averaging.
- `ingest.load` now knows the Gemini provider and prompts before a paid embedding call. `app.retrieval` dispatches query embeddings to the same provider. Schema support for the `embedding_gemini2` HNSW index is explicit. The local non-secret runtime settings in `.env` now match the Gemini configuration.
- Offline verification: 25 focused retrieval, Gemini embedding, and chunker tests passed. No embedding, chat, database synchronization, gold mutation, or evaluation run occurred.
- Activation remains blocked on a deliberate re-index: source corpus-v2 currently has 17,220 chunks while the database has 17,207, and Russian-path/preamble changes invalidate a substantial set of old inputs. Run ingest and Gemini embeddings only after presenting an exact cost estimate and obtaining owner approval. Gold v1.0 remains unchanged; corpus-v2 enables source-evidence review for a later versioned gold-candidate ledger, not automatic label changes.

## R130. Corpus-v2 structural freeze (28 Nov, $0)

The corpus is frozen for the next embedding run at 301 original source documents and 17,221 parsed chunks. Its source SHA-256 is `81013ea084860dbe918d0762c48bc287f053ae6c42aae5efae73b0a29318b1ca`; the ordered chunk manifest SHA-256 is `9783d0ed78e334bb70d5482a853626d52b8f3565986180346a1672cdd692d16e`. Details: `reports/corpus-v2-freeze-2026-11-28.md`.

- The final safe parser repair treats a numbered provision exported as a Markdown heading as a provision. It yields 17,221 chunks, zero duplicate IDs, zero chunks over 6,000 characters, 30 inferred chunks, and 290 in-force plus 11 repealed document records.
- All 535 distinct dev/val gold citation roots resolve after the repair. Gold v1.0 is unchanged.
- Bilingual duplicate-number blocks, a repeated pair of source fields, blank table rows, and one source-order anomaly remain recorded reviewed exceptions. They are not mechanically rewritten because doing so could silently remap citation IDs. The frozen corpus is therefore clean enough to index while preserving evidence and benchmark identity.

## R131. Corpus-v2 search check (28 Nov, about $1.30 Google for two embeds, checks free)
Search only, cross-encoder off, dev 176 items with gold (108 groups), baseline R80's saved corpus-v1 ranking (`eval/runs/rank-dev-gemini2.jsonl`).
- Corpus-v2 live column: gold@12 0.720 vs 0.756, diff -0.036 (CI -0.080 to +0.007); multi-act -0.066 (CI -0.130 to -0.001); single-act -0.015 (noise).
- Repealed acts allowed: -0.032, so the R122 filter costs about 0.004. Uzbek file titles kept in paths (test column `embedding_gemini2_uz`): -0.031, so the Uzbek-title drop costs about 0.005. HNSW rebuilt (index vs exact top-100 overlap had fallen to 0.99, min 0.75): unchanged, -0.036.
- Search settings identical to R80. The loss is the corpus content: 11 of 44 lost gold пункты are Customs Code (lex-2876352), whose paths did not change; cleaner paths of other acts outrank it.
- Decision (owner, 28 Nov): keep corpus-v2 as correct data; the multi-act / Code crowding is the known R80 weakness, to be fixed in retrieval, not by restoring noisy paths.
- R131 follow-up (free): of 47 gold lost at 12, 25 now rank 13-30, 18 at 31+, 4 out of the pool. Slots taken by acts with long generic customs titles now on every chunk path (4733026 +23, 7816457 +22, 4587239 +22, 5485658 +19 slots). Per-act cap in top 12 (m = 2, 3, 4, 6) never helps: best m=6 -0.016 (CI -0.037 to +0.005) all, single-act -0.030; dropped, as in R72/R83.
- R131 CORRECTION (28 Nov, after rollback): the 25 Nov corpus re-embedded with today's code scores gold@12 0.735 on dev, not R80's 0.756; multi-act still -0.066 vs the R80 file, also with repealed acts allowed (-0.058). So R80's saved ranking is not reproducible today and was the wrong baseline. Fair paired comparison, corpus-v2 minus today's v1, same code: gold@12 -0.015 (CI -0.036 to +0.005), multi-act +0.001, single-act -0.027 (CI -0.053 to -0.000); gold@30 -0.002. The cleanup cost at most a small single-act loss; the multi-act drop comes from something that changed between 25 and 28 Nov outside the chunk text (unexplained). Rollback kept (v1 not worse); the 11 preamble chunks are included in today's v1.
- R131 final (29 Nov): R80's search code (commit c4a0360) replayed on today's DB gives 0.734, same as today's code; chunker, md_files and gold unchanged since c4a0360. So the 0.756 DB had been loaded by an older chunker with different paths (why Codex's sync changed 9,622 rows); those paths were never saved. New dev baseline for the committed corpus: gold@12 0.735 (multi-act 0.588, single-act 0.841). Corpus structure work closed (owner).

## R132. RAGAS diagnostic on saved dev run (29 Nov, about $0.73 OpenAI, diagnostic only)
Tool `~/Desktop/Projects/Ragas_claude/ragas_eval/run.py`, judge gpt-4.1-mini, first 80 of 127 answered items of `eval/score-dev-fixed12-flash-tuned.jsonl`, contexts = the 12 shown пункты (pieces joined). Per-item scores: `eval/runs/score-dev-fixed12-flash-tuned.ragas.csv`.
- Faithfulness mean 0.923 (sd 0.193); 8 items at 0.67 or below. Several of them have citation F1 1.0 (s1-a01, s2-c03, s2-b01), so the judge, not the answer, may be wrong there: calibration by hand is needed before trusting low scores.
- Answer relevancy mean 0.533 (sd 0.113): not usable as is. The judge often returned 1 generated question instead of 3, and it compares Russian questions by text-embedding-3-small similarity.

## R133. RAGAS with Gemini judge (29 Nov, Google, diagnostic only)
Same 80 dev items as R132; judge gemini-3.8-flash (bypass_n), gemini-embedding-2 (78 cached question vectors, 234 new), context budget 6,000 tokens with cited пункты first. Snapshot `eval/runs/score-dev-fixed12-flash-tuned.ragas-gemini-3.8-flash.json`.
- Faithfulness 0.936 (sd 0.175, 79 scored); answer relevancy 0.839 (sd 0.054, 78 scored). Relevancy is now usable (mini + 3-small gave 0.533).
- The four answers R132 scored low but that cite gold exactly: s1-a01, s2-c03, s2-b01 now 1.0; s2-a13 0.66 (hand check: fully supported, so the judge is still not trustworthy below about 0.7).
- Lowest now: s3-c08 0.00, s2-d10 0.43, s1-a06, s2-d13, s3-d05, s3-l13 0.50: next to hand-check. Caveat: the judge is the same model family as the answer model.
- R133 hand check of the 6 lowest faithfulness scores: 5 are fully supported by their cited пункт (s3-c08 0.00 is a verbatim copy of p-3; s1-a06 14 to 60 days in st-329; s2-d13 30 days in st-308; s3-d05 weighing exception in p-17; s3-l13 three years in p-42). Only s2-d10 (0.43) is a real flag: it adds its own arithmetic (10% of 2000) not in the text. With the s2-a13 check: 6 of 7 low scores were judge errors. Use: faithfulness below 0.7 is a reading list, never a metric to optimise.

## R134. Missing-act diagnosis and R135 act-centroid auxiliary retrieval (29 Nov, dev only, $0)

Fresh local search-only baseline: 176 dev answerable rows, cached Gemini embedding-2 query vectors, committed database, cross-encoder off. Gold@12 is 0.735 overall, 0.588 for 74 multi-act rows, and 0.841 for 102 single-act rows. `eval/rank-dev-r133-baseline.jsonl` is the frozen ranking used below.

- The 74 multi-act rows require 173 gold-act appearances. Forty-seven are missing from top 12: 18 first appear at ranks 13 to 30, 23 at rank 31 or later, and six are absent from the ranked pool. `lex-2876352` is missing 12 times. The six `lex-6524632` misses are a repealed corpus gap, not a retrieval target. Full report: `reports/multi-act-diagnosis-r133.md`.
- R135, pre-registered before execution: rank each act from the mean of its existing Gemini chunk vectors, take the best provision from the highest-scoring act absent from the shown 12, and replace only rank 12. It is label-free at runtime, used no model call and no database write. Keep only with a grouped paired 95% CI wholly above zero on dev gold@12 and no single-act loss beyond noise.
- Result: overall 0.735 to 0.729, delta -0.006 (95% CI -0.015 to +0.003); multi-act 0.588 to 0.581, delta -0.007 (CI -0.024 to +0.009); single-act 0.841 to 0.836, delta -0.005 (CI -0.014 to +0.005). Verdict: dropped. The centroid arm and its test were deleted; saved arm output is `eval/runs/act-centroid-r135.jsonl`.

## R136. Decide stage-loss audit and R137 repealed-gold audit (29 Nov, free)

R136 reads the saved `eval/score-dev-fixed12-flash-tuned.jsonl` trace only. It is not a new current-pipeline baseline and makes no model or database call. Of its 149 answerable rows (99 groups), gold recall is 0.802 in the pool, 0.747 in the 12 shown provisions, 0.661 after Decide selection, and 0.630 in final citations. The corresponding multi-act recalls are 0.679, 0.611, 0.520, and 0.466; single-act recalls are 0.905, 0.861, 0.780, and 0.768. Thus Decide loses 0.086 recall after the evidence is shown, and answer citation loses a further 0.031.

There are 36 shown-but-not-selected gold provisions across 26 questions. Thirteen questions have an empty selection because Decide returned `not_found` or `clarification_needed` even though answerable gold was shown. Of the 36 provision misses, 27 omit the gold act entirely and 23 belong to multi-act questions. The remaining pattern is wrong neighbouring or companion provisions selected in the same act. This makes Decide a separate bottleneck from retrieval; it is not evidence to reopen act quotas or centroid retrieval.

R137 checks dev and val gold only. All seven rows that cite repealed `lex-6524632` are registered in `research_notes/Gold corrections and bottlenecks/gold-v1.1-candidates.md`, including the question, citation, repeal date, successor evidence, and proposed handling. The act lost force on 26 March 2026. Five rows have a legal successor provision in `lex-8096631`, one is unresolved, and one describes a superseded workflow. The successor act is deliberately outside the searchable corpus, so these are corpus-scope and future benchmark-version candidates, not current retrieval misses and not automatic gold edits. `lex-1912510` and `lex-828392` have no dev/val gold citation; test was not read.

## R138. Hand review of the 13 false Decide stops and conditional-answer proposal (29 Nov, free, not run)

Read the saved question, result, and shown gold evidence for every answerable row where Decide selected nothing. This is a diagnosis of an older saved trace, not a measurement of today's complete pipeline.

| Item | Decide stop | What the shown evidence says | Classification |
| --- | --- | --- | --- |
| `s4-g02` | Asked whether this was internal transfer or export-import. | p-79 gives the same normal deadline, 15 days, for export-import and interdepartmental transfer. | False ambiguity. |
| `s2-b14` | `not_found`. | Three top-ranked rules require state-language labelling and bar unmarked import, but the annex proving that toys are in scope and companion rules were absent. | Missing coverage, not a status problem. |
| `s2-b21` | Asked whether the goods were medicines or other consumer goods. | p-12 gives the general import restriction; p-2 gives the warehouse labelling exception for medicines. Both branches can be stated. | Conditional answer wrongly treated as ambiguity. |
| `s3-a25` | `not_found`. | Only the general dangerous-goods transit-permit rule was shown; evidence on the named chemical and escort requirement was absent. | Missing companion evidence. |
| `s3-b13` | Asked whether transport was under customs control or internal. | The shown rules already state the common accident duties and re-sealing procedure. | False ambiguity. |
| `s3-h09` | `not_found`. | Two scheme headings identify the driver and preliminary-information process, but detailed contents and deadlines from companion provisions were absent. | Missing companion evidence. |
| `s1-b19` | Asked which AEO certificate type applied. | Shown p-19 gives up to 30 days; Code article 332 expressly exempts AEOs from interest. | False ambiguity. |
| `s2-a16` | `not_found`. | Code article 159 permits more than 90 days only with a Cabinet-set fee; the actual fee rate was not shown. | Missing number/rate. |
| `s1-b10` | `not_found`. | The shown 5,997-character appendix contains no literal `автоклав` entry or code. | Source/gold or chunk-granularity review candidate, not a Decide fix. |
| `s1-b17` | `not_found`. | p-31 gives reapplication after three or five years depending on the removal ground. | Conditional number wrongly treated as no answer. |
| `s1-b06` | `not_found`. | The shown definition says the fee is set by Cabinet rates; the required 75-percent BCA rate was not shown. | Missing number/rate. |
| `s2-d19` | Asked which animal hide was exported. | The table gives different rates for cattle/horse, sheep/lamb, and other hides. | Conditional answer wrongly treated as ambiguity. |
| `s4-f08` | Asked which period the potato shipment falls in. | The table maps the old code to one new code for 20 March to 30 June and another for all other periods. | Conditional answer wrongly treated as ambiguity. |

Single proposed Decide change, not implemented: **conditional-answer-first status policy**. When all material alternatives and their outcomes are present in shown evidence, Decide must select those provisions and return `answered` with labelled conditions. It may return `clarification_needed` only when an unstated fact changes the result and at least one resulting branch cannot be stated from the shown evidence. It may return `not_found` only when the needed fact, including an exact number or date, is absent from the shown evidence. This targets the seven conditional/false-ambiguity rows without pretending to fix the five missing-evidence rows or `s1-b10`.

Pre-registered keep rule for a later fixed-context dev screen: use the same saved 12 provisions and grouped paired estimates. Keep only if selected-gold recall rises with the complete 95% CI above zero, wrong statuses do not increase, non-gold selected provisions rise by at most 0.25 per answerable item, and expected `not_found` (F) and `clarification_needed` (G) status accuracy each do not decline. The saved baseline is 23/23 correct F statuses and 11/18 correct G statuses, so an F error fails the screen and G must stay at least 11/18. If dev passes, confirm on val before any end-to-end comparison. No API call has been made for this proposal.

## R139. Pool-loss shape and citation-precision audit (29 Nov, free)

Read-only analysis of the same older saved dev trace, 149 answerable rows. Of 120 gold provisions absent from the 30-provision pool, 78 have their act present but the wrong provision retrieved, while 42 have the act absent. At question level, 54 rows lose something before the pool: 29 provision-only, 15 act-only, and 10 mixed. Single-act losses are mostly provision-only (16 provisions versus 3 act-absent); multi-act losses contain both mechanisms (62 provision-absent, 39 act-absent; 20 provision-only, 12 act-only, 10 mixed questions). The largest missed acts are Customs Code `lex-2876352` (21 provisions), `lex-5429990` (13), and `lex-249633` (7). This confirms that a single multi-act intervention would be too coarse.

For precision, the 149 answerable rows contain 84 non-gold citations. None is a numeric-path neighbour within plus or minus two of a gold provision. Fifty are from an act already in gold but not a close neighbour; 34 are from a different act. The equivalents ledger already labels 22 as `same` or `extra-valid`, 13 as `partial`, 17 as `no`, and leaves 37 unreviewed. Therefore the current strict-ID precision loss cannot yet be interpreted as 84 system errors. The next precision work is source review of the 37 unreviewed extras, starting with repeated citation patterns, not a prompting change.

## R140. Customs Code strictness, cite-stage, and F/G status audit (29 Nov, free)

Hand review of the 12 multi-act cases where the fresh ranking misses `lex-2876352` separates necessary complementary evidence from support. The Code is essential to the question's requested answer in eight rows: `s2-a01` (90-day vehicle period), `s3-b13` (accident duties), `s2-d10` (combined-duty calculation), `s1-a02` (declaration acceptance), `s0-06` (customs-transit deadline), `s2-d14` (off-site clearance conditions), `s2-d24` (related-party valuation effect), and `s2-c09` (post-acceptance declaration amendment). It is supporting context in four: `s1-a05` (the prohibition itself controls), `s2-b14` (labelling rules control), `s3-h09` (the detailed preliminary-information procedure controls), and `s2-b09` (digital-marking procedure controls). This is a source reading, not a gold revision. It means 8/12 of the concentrated Customs Code loss is genuine retrieval loss, while 4/12 should be reviewed as optional/supporting citation requirements before a future gold version.

The saved trace has 19 selected-but-not-cited gold provisions across 13 answered questions: `s3-a17` (2), `s1-a04`, `s2-d08`, `s3-c07` (2), `s2-d06`, `s3-g06`, `s3-l13` (4), `s3-c10`, `s2-b11` (2), `s2-b06`, `s2-b15`, `s2-c02`, and `s3-h13`. This is smaller than the search and Decide losses and has no evident single repeated structural pattern, so it is a later answer-coverage review rather than the next experiment.

All 23 expected F items have the correct `not_found` status in this trace. The seven F/G status errors are all G items: `s4-g03`, `s3-a21`, `s2-a20`, `s2-d20`, `s0-12`, `s0-13`, and `s2-c20`. Five were incorrectly answered with a generic rule and two incorrectly returned `not_found`; none supports weakening the F/G guard. The conditional-answer proposal therefore retains the separate F and G no-loss rule.

## R141. In-act pool-miss diagnosis and registered rescue arm (29 Nov, dev only, free)

The saved 30-pool trace has 78 gold provisions whose act is already in the pool but whose provision is absent. Read-only local SQL with cached Gemini vectors classifies 24 as within three provision numbers of a shown provision, 19 as in the same structural section but farther away, 15 as other in-act misses, 10 as a different annex, 8 as very short, and 2 as very long. In-act vector rank is recorded for every miss in `reports/in-act-pool-diagnosis-r141.md`. These categories overlap in the raw data only through the retained diagnostics; the primary labels are exclusive for counting.

The largest group is structural neighbours, but neighbour bonus and neighbour expansion were already dropped, so they will not be retried. One distinct label-free arm is registered instead: for each current top-12 act, run the existing cached-vector search restricted to that same act. Among its best provisions that are not already shown, take the strongest one across all represented acts and replace only the weakest shown provision from that same act. It preserves the number of slots per act, uses no gold label at runtime, and differs from act quotas, diversity, centroids, and neighbour scoring.

Before measuring the arm, rerun the normal cross-encoder-off Gemini baseline with the same cached vectors and verify the top-12 lists reproduce the R134 baseline. Keep the arm only if grouped paired dev gold@12 has a 95% CI wholly above zero and the single-act paired CI lower bound is at least -0.010. No val run, production change, model call, or database write is allowed in this round.

The baseline rerun reproduced all 176 top-12 lists exactly. The arm changed all 176 lists and failed: gold@12 0.735 to 0.727, delta -0.008 (95% CI -0.023 to +0.007); single-act delta +0.000 (CI -0.022 to +0.023). Verdict: dropped. The in-act rescue code and test were deleted the same day; only the saved local trace `eval/runs/in-act-rescue-r141.jsonl` remains. The broad failure means a label-free vector sidecar cannot tell a needed companion from another semantically close provision.

## R142. Label-free Customs Code sidecar trigger screen (29 Nov, dev only, free, dropped before run)

Candidate trigger: discover Code acts from corpus metadata, then fire only if the top 12 contains no such act but a shown non-Code provision explicitly mentions the Customs Code. This uses no golden label, item ID, or hard-coded Lex ID. The discovered corpus set contains only `lex-2876352`.

On the reproduced 176-row baseline it fires on 18 questions, including 10 single-act and 8 multi-act. The pre-registered guard was at most twice the eight-item theoretical target, or 16 questions. It therefore fails before a sidecar run. It also catches only one of the eight essential Customs Code misses (`s3-b13`), so its trigger-specific maximum possible improvement is one item, not eight. Verdict: dropped without running the sidecar. No val, API call, code change, or database write.

## R143. Exact fixed-context Decide token count (29 Nov, no generation)

Gemini's `countTokens` endpoint counted the exact input tokens for the 190 saved fixed-context dev prompts in each Decide arm. It performed no inference and incurred no token charge. At the configured Gemini Flash prices of $0.75 per million input and $3.75 per million output tokens:

| Arm | Exact input tokens | Exact input cost | Planned output ceiling | Total cost ceiling |
| --- | ---: | ---: | ---: | ---: |
| Baseline Decide prompt | 1,250,436 | $0.937827 | 60,800 tokens ($0.228000) | $1.165827 |
| Conditional-answer prompt | 1,263,166 | $0.947375 | 60,800 tokens ($0.228000) | $1.175375 |
| Both arms | 2,513,602 | $1.885202 | 121,600 tokens ($0.456000) | $2.341202 |

The output values are a 320-token-per-call ceiling, not a claim about tokens that have not yet been generated. The conditional prompt changes only the ambiguity rule and adds invented storage examples. Its offline guard confirms it contains none of the target-question terms for nuclear material, toys, seals, hides, or potatoes. Saved per-item exact input counts: `reports/decide-token-count-r143-baseline.json` and `reports/decide-token-count-r143-conditional.json`.

No evaluation has been run. If approved, keep the conditional arm only when grouped paired selected-gold recall has a 95% CI wholly above zero, F remains 23/23 correct, G remains at least 11/18 correct, and non-gold selections rise by no more than 0.25 per question. No val run follows this dev screen without a separate decision.

## R144. Multi-query legal rephrasings, fused retrieval (29 Nov, dev only, Google $0.095807)

Owner-approved single paid run, cap $0.15. Tool: `eval/multiquery.py` (eval only, app default unchanged), prompt `eval/prompts.MULTIQUERY` (no examples, nothing from golden questions). For each of the 176 dev rows with gold, gemini-3.8-flash at temperature 0 (thinking level low; minimal is rejected by the model) wrote 3 formal legal rephrasings of the saved standalone rewrite (`eval/score-dev-e2-flash.jsonl`). Saved before any search: `eval/runs/multiquery-alts-dev.jsonl`. 8/176 rows drop a number from the source in at least one rephrasing (counted by code, kept). Rephrasings embedded with gemini-embedding-2 at 1536, cached in `eval/.query-vectors.json`.

Search: the frozen R133 baseline uses the raw last turn, RRF k=60, keyword weight 1, vector weight 3 (app/config.py), cross-encoder off. The arm runs a keyword list and a vector list for the base query and for each rephrasing (8 lists) and fuses them all with that same weighted RRF; top 12 scored. The base rerun with the same code gives the same top-12 set as `eval/rank-dev-r133-baseline.jsonl` on 176/176 rows. One row, s1-b14, swaps two tied non-gold provisions at ranks 9 and 10, so gold@12 is identical. Output: `eval/runs/multiquery-dev-r144.jsonl`.

Cost, exact token counts: Flash 27,077 input + 19,310 output + 0 thinking tokens = $0.092720 at $0.75 / $3.75 per 1M; embeddings 20,577 tokens (countTokens) = $0.003087 at $0.15 per 1M (R77 rate). Total $0.095807.

| gold@12 | n | baseline | multi-query | paired delta (95% CI) |
| --- | ---: | ---: | ---: | --- |
| all | 176 | 0.735 | 0.817 | +0.082 (+0.046 to +0.118) |
| multi-act | 74 | 0.588 | 0.664 | +0.076 (+0.032 to +0.121) |
| single-act | 102 | 0.841 | 0.928 | +0.086 (+0.033 to +0.139) |

Frozen keep rule (overall CI wholly above 0, multi-act gain, single-act no loss beyond noise): PASS on dev. Val did not confirm it (R145), so the arm was dropped.

Free control, same code and cached vectors, because the rephrasings come from the rewrite while the baseline searches the raw last turn: rewrite alone 0.786, base + rewrite 0.785, rephrasings alone 0.801. Multi-query minus base + rewrite: +0.032 (CI +0.009 to +0.055); multi-act +0.022 (CI -0.009 to +0.054); single-act +0.040 (CI +0.007 to +0.072). Multi-query minus rewrite alone: +0.031 (CI +0.002 to +0.060); multi-act +0.040 (CI +0.000 to +0.081). On 27 follow-up (H) rows the raw-turn baseline is 0.541 and the rewrite alone 0.852. About 0.05 of the +0.082 comes from searching with the rewrite. The app already searches with the rewrite (R84), so the gain over today's app search is about +0.03 overall, and the multi-act gain over the rewrite is at the edge of noise.

Next, each needs a separate decision: confirm on val against the rewrite-search baseline (about $0.03 Google); then an app switch (one Flash call per question, about +1 s latency) and an end-to-end run.

## R145. Multi-query val confirmation (29 Nov, val only, Google $0.031629, dropped)

Owner-approved, cap $0.15. Same arm as R144 on the 56 val rows with gold: Flash at temperature 0 wrote 3 legal rephrasings of the saved rewrite (`eval/score-val-e2-flash.jsonl`), saved before search to `eval/runs/multiquery-alts-val.jsonl`. They were embedded with embedding-2, and searched and fused with the app RRF (k=60, weights 1:3), cross-encoder off. Keep rule, set before the run: multi-query minus the app-like base + rewrite fusion, overall gold@12 paired 95% CI wholly above 0. Output: `eval/runs/multiquery-val-r145.jsonl`.

Cost, exact tokens: Flash 8,760 input + 6,409 output + 0 thinking = $0.030604; embeddings 6,837 tokens = $0.001026. Total $0.031629. One of 56 rows drops a number in a rephrasing.

| gold@12 | n | raw | rewrite | base + rewrite | multi-query | multi minus base + rewrite (95% CI) | multi minus raw | multi minus rewrite |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| all | 56 | 0.716 | 0.661 | 0.708 | 0.657 | -0.050 (-0.116 to +0.015) | -0.059 (-0.121 to +0.004) | -0.004 (-0.059 to +0.051) |
| multi-act | 26 | 0.600 | 0.508 | 0.569 | 0.557 | -0.012 (-0.096 to +0.072) | -0.043 (-0.119 to +0.034) | +0.049 (-0.004 to +0.102) |
| single-act | 30 | 0.817 | 0.794 | 0.828 | 0.744 | -0.083 (-0.179 to +0.013) | -0.072 (-0.168 to +0.024) | -0.050 (-0.136 to +0.036) |

Verdict: FAIL, dropped. On val the rewrite searches worse than the raw last turn (0.661 vs 0.716), the reverse of dev, and the rephrasings inherit the rewrite's direction. The only positive sign, +0.049 over rewrite alone on multi-act, is inside noise. The dev gain in R144 does not generalise. The arm code (`eval/multiquery.py`, its test, prompt and settings) was never committed. It was deleted from `eval/`, and a full copy is kept at `research_notes/multiquery-r144-r145-dropped.py.txt`. Saved outputs stay: `eval/multiquery-alts-{dev,val}.jsonl`, `eval/multiquery-{dev-r144,val-r145}.jsonl`, and the cached vectors.

Combined Google spend R144 + R145: $0.127436.

## R146. Thinking effort of the decide/answer model (30 Nov, dev 100, OpenRouter about $0.78)

Gemini 3.8 flash cannot switch thinking off ("Reasoning is mandatory"), but `reasoning_effort` `minimal` gives 0 thinking tokens on a test question where the default spent 344 of 374 output tokens (92%) on thinking, about 10x the cost for the same answer. Fixed context (`--fixed` on the saved Google run), same 12 пункты, app Decide and answer prompts. Paired on the 90 questions with identical pages (10 multi-turn rows search differently because the follow-up rewrite reads the previous answer):

| default → minimal | value | 95% CI |
| --- | --- | --- |
| F1 | 0.691 → 0.656 | -0.035 (-0.080 to +0.009) |
| status | 0.800 → 0.789 | -0.011 (-0.060 to +0.037) |
| F / G correct | 11/11 → 11/11; 6/8 → 4/8 | |
| seconds per question | 25.2 → 7.0 | |

Verdict: kept as the app default (`ANSWER_REASONING_EFFORT=minimal`). Quality within noise on identical pages (all 100: -0.045, CI -0.088 to -0.002), 3.6x faster, about 10x cheaper; about $0.008 per question measured.

## R147. R79 softer Decide alone, without the "always found=true" answer rule (30 Nov, dev 100, about $0.75)

Same fixed context and `minimal`. Strict → soft Decide on 97 identical-page rows: F1 +0.001 (CI -0.028 to +0.030), status +0.010 (CI -0.024 to +0.045), F 11/11 kept, answerable refused 17 → 14. Verdict: no measurable effect; not adopted. Refusal audit of the soft run (14 rows): 7 refuse after an answer was generated, 4 after Decide selected nothing, 2 ask back, 2 had no gold shown. Of the 7, Decide had picked gold in 4 and wrong пункты in 3; the answer step's found=false is a working second check, so forcing an answer was rejected.

## R148. R138 conditional-answer Decide screen (30 Nov, dev 100, about $0.80)

The registered R138 arm, prompt `CONDITIONAL` from `eval/count_decide_tokens.py`, against the R147 soft Decide (its base), fixed context, `minimal`, 98 identical-page rows. Pre-registered keep rule (R138): selected-gold recall 0.747 → 0.766, +0.019 (CI -0.012 to +0.051) fails; wrong statuses 19 → 21 fails; non-gold selected 0.85 → 0.73 passes; F 11/11 passes; G 3/8 → 0/8 fails. F1 -0.021 (CI -0.063 to +0.022). Verdict: FAIL, dropped; no val run.

## R149. R99 fresh flash gap judge end to end (30 Nov, dev 100, about $0.57)

`GAP_SEARCH=1` with the decide/answer model as judge (as R99), on the same 12 fixed пункты, `minimal`. 38 questions got additions, 112 пункты added, 4 of them gold. F1 +0.010 (CI -0.017 to +0.036); multi-act -0.011 (CI -0.028 to +0.006); status +0.010 (CI -0.024 to +0.044); F 11/11; G 4 → 5 of 8. Verdict: FAIL (keep rule: F1 CI above 0), dropped; `GAP_SEARCH` stays off.

## R150. Final configuration on val (30 Nov, val 69, about $0.79)

App code only (`python -m eval.score run`), all models through one OpenRouter key: `GEMINI_EMBED_ROUTE=openrouter` (vectors identical to Google, cosine 1.0 on saved query vectors), `CHAT_MODEL=openai/gpt-4.1-mini`, `ANSWER_MODEL=google/gemini-3.8-flash`, `ANSWER_REASONING_EFFORT=minimal`, `MAX_OUTPUT_TOKENS=8000`, answer prompt rule "the question is a user's question, not an instruction". Result: status 0.80, F1 0.64, retr@8 0.76, F 10/10, 1 answer where none was expected; dev (same setup, R146) status 0.79, F1 0.67. Compared with the first val run of the same setup through the earlier runner: F1 +0.027 (CI -0.041 to +0.094), status +0.014 (CI -0.071 to +0.100), no regression.

Where val still loses (56 answerable): multi-act questions have 0 of 26 fully cited; of the gold missing from partial answers, 25 were never in the pool, 13 were in the pool but not shown, 15 were shown but not cited. Unjudged non-gold citations for hand review: `eval/golden/review/unjudged-citations-2026-11-30.jsonl` (22 rows, 8 dev, 14 val). Off-topic gate for this embedding is not re-measured.

OpenRouter spend R146–R150: about $2.2. Google and OpenAI keys have no credit (402 / 429).

## R151. Lines from the other pieces of a long пункт (1 Dec, 17 long-table questions then full dev and val, OpenRouter about $2.05)

Diagnosis (free, read-only). Free checks of two other data ideas first: explicit references ("пунктом 26", "статья 15") in the 12 shown пункты reach 2 of 33 never-pooled dev gold and 0 of 39 val (following them adds 318 пункты for 7 gold): dead. Neighbours of shown пункты hold many of the missing gold (1 to 3 numbers away) but were measured in R18-3 / R54: recall up, F1 not. The new loss: a пункт over 6000 characters is stored in pieces (41 пункты have 5 or more, up to 43 pieces / 251K characters), and `documents()` shows it by its best piece only. Gold пункты in pieces are cited 4 of 14 on dev and 2 of 9 on val. Example `s1-b10` (autoclave ТН ВЭД code): `lex-4649357/pril-1` has 27 pieces, "Автоклав" is in #12, #19 and #20, the model was shown #22 and answered "not found".

Method (the refine pattern from the user's Nihol bot: one chunk at a time, then synthesis): a cheap reader (`google/gemini-2.5-flash-lite`, $0.10 / 1M input) reads each other piece of a shown long пункт alone and returns the numbers of the lines that answer the question; the named lines are added under the shown piece, same citation. While the named lines exceed 8000 characters they are read again in 20K-character blocks. Rejected on the way: replacing the shown piece by the named lines lost `s3-n03` on val (the reader missed the row the shown piece had); without the narrowing pass the reader's noise lines from pieces without the answer (60 to 95 lines each) filled the budget before the answer row. Only questions whose gold includes a long пункт and which show one were run (dev 11 with `eval` fixed context of `run-dev100-or-minimal`, val 6 with fixed context of the R150 run); other questions are untouched by construction only if they show no long пункт, which about 48 more do.

| Set | n | Better | Worse | Mean F1 (these questions) | Right status |
| --- | --- | --- | --- | --- | --- |
| dev, additive (final) | 11 | 2 (s1-b10 0 → 1.00, s4-f06 0.67 → 1.00) | 0 | 0.358 → 0.479 | 5 → 6 |
| val, replacing (rejected version) | 6 | 2 (s4-c03 0.50 → 1.00, s4-f14 0 → 1.00) | 1 (s3-n03, fixed by the additive version) | 0.494 → 0.578 | 4 → 5 |

Full runs (same day, new key, about $1.50). Two more fixes first, both from real runs: a failed reader call (OpenRouter 502 "empty response") crashed the question, now it names no lines and the shown piece stays; and the reader often names a whole piece that does not hold the answer (s3-n03: 41 of 44 lines of cotton yarn and copper rows, under the 8000 budget, so not narrowed, and the answer step refused). Over 241 val pieces the share of lines named was 0 (167 pieces), 1-20% (specific rows) or 75-100% (whole piece), none between 0.60 and 0.75; a raw piece with more than 70% named now adds nothing (`TABLE_LINES_MAX_SHARE`, chosen from the reader's output only, no gold). App code (`TABLE_LINES=1`, reader `google/gemini-2.5-flash-lite`), fixed context, paired against the same settings with the switch off:

| Set | n | Answers changed | F1 | Status | Wrong statuses | Better / worse |
| --- | --- | --- | --- | --- | --- | --- |
| dev 100 | 100 | 12 | 0.679 → 0.692, +0.013 (CI -0.014 to +0.040) | 0.810 → 0.820, +0.010 (CI -0.024 to +0.044) | 19 → 18 | 4 / 2 |
| val 69 | 69 | 6 | 0.639 → 0.625, -0.014 (CI -0.041 to +0.013) | 0.797 → 0.768, -0.029 (CI -0.069 to +0.011) | 14 → 16 | 1 / 2 |

Dev gains: s1-b10 (autoclave, not found → 1.00), s4-f06 0.67 → 1.00, s4-g01 0.67 → 1.00, s2-a24 not found → 0.50. Losses on both sets have one pattern: lines added to a non-gold пункт (transport costs, a permit fee table) and Decide then selects nothing (val s3-i05, s3-g08) or asks back (dev s1-b19); the cited gold itself did not change.

Verdict: FAIL on the keep rule (F1 CI above 0 on dev and no new wrong statuses on val); the switch stays off. What is proven: when a long table's answer row is in a piece the model does not see, reading the other pieces finds it (s1-b10, s4-f06, s4-c03). What blocks it: added rows in пункты that are not the answer move Decide. Next candidate: extend only the пункты Decide selected (after decide, before generate), so the extra rows cannot change the verdict; a free check first: in how many gains was the long пункт selected by Decide without the lines (s1-b10: not selected, so this variant would lose it).

## R152. In-act search merged into the ranking when the cross-encoder is off (1 Dec, dev 176 with gold, free)

Reviewer finding, confirmed in code (`app/retrieval.py` `search` / `rank` / `documents`): with the cross-encoder off, the in-act rows are appended after the 250-пункт wide pool and `documents()[:30]` keeps the first 30 пункты, so in-act search never reaches the answer candidates (already noted in R84). Free test: cached embedding-2 vectors of the last turn, read-only SQL, `LOCAL_RERANK_MODEL` empty. Tool: scratchpad `merge_r152.py`, not committed.

Baseline reproduction: R133 cannot be reproduced exactly. The HNSW indexes were rebuilt by a `VACUUM FULL` on 30 Nov (after the experimental qwen3 columns were dropped), and the vector side is approximate: on 25 rows index search differed from exact search on all 25, and from R133 on 20. Today's baseline: identical top 12 on 156 of 176 rows, top 30 on 135; gold@12 0.732 vs R133's recorded 0.735. Both arms below use today's lists, so the comparison is exactly paired.

Registered before measuring: score = 1/(60 + wide rank) + 1/(60 + in-act rank), RRF_K of the app, absent list gives 0, in-act rank = best rank inside its own act's list, ties keep the wide order; in-act lists exactly as `search()` builds them. Keep rule: dev gold@12 grouped paired CI wholly above 0 and single-act CI upper bound >= 0.

| Rows | Metric | base → merge | diff (95% CI) |
| --- | --- | --- | --- |
| all 176 | gold@12 | 0.732 → 0.444 | -0.288 (-0.345 to -0.231) |
| all 176 | gold@30 | 0.831 → 0.637 | -0.194 (-0.241 to -0.146) |
| all 176 | complete@12 / @30 | 0.551 → 0.278 / 0.688 → 0.449 | -0.273 / -0.239 |
| single-act 102 | gold@12 | 0.836 → 0.522 | -0.314 (-0.396 to -0.233) |
| multi-act 74 | gold@12 | 0.588 → 0.337 | -0.252 (-0.325 to -0.179) |
| multi-act 74 | complete@12 / @30 | 0.257 → 0.081 / 0.432 → 0.176 | -0.176 / -0.257 |

Verdict: FAIL, dropped; no val run, no app change. Why: `search()` removes from the in-act lists every row already in the wide pool, so the in-act lists hold only new rows and give no support to provisions the wide search found; the merge only interleaves each act's best new row with the wide list's top ranks (in-act rank 1 scores 1/61, the same as wide rank 1). Not tuned after seeing the result. A different arm, if anyone runs it: in-act lists without that deduplication (so in-act rank also supports wide-pool provisions), registered and measured the same way.

## R153. How much gold can in-act search add at all? (1 Dec, dev 176 with gold, free)

Diagnostic after R152, no ranking: gold in the 250-пункт wide pool alone vs in the wide pool plus the complete in-act lists (top 5 acts of the first 30, 50 rows each, no deduplication). Today's index, cached embedding-2 vectors of the last turn, read-only SQL.

| Rows | Gold пункты | In wide pool | Wide + in-act | Newly recovered | Questions with all gold (wide → union) | Missing gold inside a searched act |
| --- | --- | --- | --- | --- | --- | --- |
| single-act 102 | 177 | 96.6% | 96.6% | 0 | 96 → 96 | 0 of 6 |
| multi-act 74 | 286 | 90.2% | 93.4% | 9 | 51 → 57 | 10 of 28 |
| all 176 | 463 | 92.7% | 94.6% | 9 | 147 → 153 | 10 of 34 |

Conclusion: recovery room for in-act search is about 2% of gold (9 пункты, all multi-act); another merge rule can gain little by finding. The large loss is order inside the pool: 92.7% of gold is in the wide pool, 83.1% reaches the top 30 and 73.2% the top 12 (R152 baseline). That is the cross-encoder's job in the app design (R19: gold@30 0.636 → 0.772 on OpenAI vectors), and it has been off in R133 onward and in R146–R153 because the Modal reranker is not authenticated on this machine. Next measurement: the same rankings with the cross-encoder on (Modal, or `RERANK_BACKEND=local` on a GPU), gold@12/@30 paired against today's search order; free of API cost.

## R154. Cross-encoder on vs off over today's search (1 Dec, dev 176 with gold, free, local GPU)

R153 found 92.7% of gold in the wide pool but 73.2% in the search top 12, so the cross-encoder (off in R133 onward because Modal is not authenticated here) was measured. Same hits from `app.retrieval.search` (today's index, cached embedding-2 vectors of the last turn); arm off = search order; arm on = `app.retrieval.rank` with bge-reranker-v2-m3 as configured (1,500-character windows, search weight 0.3). Scores computed on the owner's RTX 5070 Ti with `transformers` (fp16, pair tokenization, `longest_first`, max 512; raw logits, which rank identically to the CrossEncoder's sigmoid) in a separate environment, then fed into the app's own `rank()`; 132,373 pairs. Tool: scratchpad `ce_r154.py`. Registered keep rule: dev gold@12 grouped paired CI wholly above 0.

| Rows | Metric | off → on | diff (95% CI) |
| --- | --- | --- | --- |
| all 176 | gold@5 | 0.539 → 0.586 | +0.047 (-0.002 to +0.096) |
| all 176 | gold@12 | 0.732 → 0.750 | +0.017 (-0.021 to +0.056) |
| all 176 | gold@30 | 0.831 → 0.843 | +0.012 (-0.017 to +0.042) |
| single-act 102 | gold@12 | 0.836 → 0.830 | -0.007 (-0.060 to +0.047) |
| multi-act 74 | gold@12 | 0.588 → 0.639 | +0.050 (-0.006 to +0.107) |
| multi-act 74 | complete@12 | 0.257 → 0.311 | +0.054 (-0.035 to +0.143) |

Verdict: FAIL on the keep rule; no val run, app unchanged. With embedding-2 the cross-encoder adds little (as R80 suggested: embedding-2 alone is about level with OpenAI plus the cross-encoder). Multi-act leans positive within noise. In the app the 12 shown пункты are chosen from the first 30 by the LLM reranker, so the cross-encoder can only change which пункты reach the 30, where it adds +0.012.

## R155. Decide with thinking "medium", answer step "minimal" (1 Dec, dev 100, fixed context, OpenRouter about $0.50)

Why: on answerable questions most lost gold that was shown is lost at Decide (dev: 25 gold in refused or asked-back questions, 14 answered but not selected, 6 selected but not cited; val 14 / 20 / 3), and 11 of 15 refused dev questions stop at Decide with gold shown in 13. Registered as "low"; before the run a real Decide call (s1-a09) gave 0 reasoning tokens at both minimal and low and 803 at medium, so the arm was changed to medium before any outcome was measured. Same runner and fixed context as the baseline `run-dev-notable` (TABLE_LINES off); only Decide's `reasoning_effort` differs. Keep rule: dev F1 grouped paired CI wholly above 0 and wrong statuses not up.

| Metric | minimal → medium | diff (95% CI) |
| --- | --- | --- |
| F1 | 0.679 → 0.711 | +0.033 (-0.002 to +0.067) |
| precision / recall | 0.73 → 0.76 / 0.67 → 0.70 | |
| status | 0.810 → 0.810 | 0.000 (-0.048 to +0.048) |
| wrong statuses | 19 → 19 | |

30 answers changed; 9 changed score: 7 up (s4-g01, s3-b02, s1-b08 to 1.00; s2-c12, s2-b06; s3-b08 and s2-c21 now ask back as expected), 2 down (s1-b19 asks back, s2-a24 partly answered). Verdict: FAIL by a hair (CI lower bound -0.002), not adopted; the best paid result of R146–R155 and the only one where precision and recall both rose. Worth one confirmation if the owner accepts the cost: dev rerun of both arms to see Decide's run-to-run noise, then val.

R155 val confirmation (owner-approved, about $0.32): plain app config of the R150 val run, fixed context of that run, only Decide's thinking at medium. Combined keep rule, set before the run: val F1 up with no new wrong statuses, and the dev+val pooled paired CI above 0. Val: F1 0.639 → 0.636, -0.002 (CI -0.048 to +0.043); precision 0.73 → 0.73, recall 0.61 → 0.61; status 0.797 → 0.783; wrong statuses 14 → 15 (14 answers changed; up: s3-g13, s3-g08, s3-f03, s3-j05 now asks back; down: s3-j12 now refuses instead of asking back, s3-i05 refuses). Pooled dev+val F1 0.662 → 0.681, +0.018 (CI -0.009 to +0.046; 169 rows, 131 groups). Verdict: FAIL, not adopted; Decide stays at minimal. The dev gain did not generalise.

## R156. Show all 30 pool пункты to Decide instead of the LLM reranker's 12 (1 Dec, dev 100, fresh search, OpenRouter about $1.6)

Run by a second session (12-пункт arm, first 14 questions of the 30 arm), finished by this one from its saved rows after a 402 stop; same env (`GEMINI_EMBED_ROUTE=openrouter`, gpt-4.1-mini rewrite/rerank, gemini-3.8-flash Decide and answer at minimal, cross-encoder off, `RERANK_POOL=30`), `python -m eval.score run ... eval/golden/dev.jsonl --limit 100` with `TOP_K=12` vs `TOP_K=30`. Registered keep rule: F1 grouped paired CI wholly above 0; wrong statuses not higher than the 12 arm; F correct count not lower.

| Metric | 12 → 30 | diff (95% CI) |
| --- | --- | --- |
| F1 | 0.644 → 0.655 | +0.011 (-0.023 to +0.045) |
| precision / recall | 0.72 → 0.72 / 0.62 → 0.64 | |
| gold shown (retr@8 column) | 0.80 → 0.87 | |
| status / wrong statuses | 0.82 → 0.82 / 18 → 18 | 0.000 (-0.039 to +0.039) |
| F correct | 8/8 → 8/8 | |
| by type F1 | A 0.85 → 0.82, C 0.49 → 0.58, D 0.66 → 0.75, E 0.45 → 0.49, G 0.50 → 0.40, H 0.72 → 0.69 | |

40 answers changed, 21 changed score (14 up, 7 down). Cost per question 0.0073 → 0.0102 (+40%). Verdict: FAIL on F1, not adopted; TOP_K stays 12. More gold reaches Decide (+7 points shown) and multi-act types C and D gain about 0.09 F1 each, but single-fact (A), vague (G) and H lose some, as in TOP_K 15 and R151: showing more raises recall a little and the extra пункты cost elsewhere.

## R157. Can a label-free signal route questions to 12 or 30 пункты? (1 Dec, dev 100, free, stopped before scoring)

Screen on the saved R156 runs, rule to be frozen before scoring, signal only from what exists before generation: the number of distinct acts in the 30-пункт pool. 96 of 100 rows are comparable (same rewrite and pool in both runs; s3-a11, s2-d24, s2-a24, s3-l14 differ). The threshold had to come from a gap in the signal's own distribution (owner's rule, as in WDE doc 14). Distribution over the 96 rows, acts 1 to 18: 3, 4, 3, 14, 11, 10, 8, 9, 8, 3, 7, 2, 3, 4, 3, 3, 1; there is no gap, so no threshold can be set without choosing one by hand. Diagnostic only: median distinct acts is 8 for multi-act gold questions (quartiles 4 to 11), 6 for single-act (4 to 9) and 7 for no-gold F/G (4 to 10); the groups overlap almost completely, so the signal mostly measures noisy retrieval, not question difficulty. Verdict: stopped, not scored (scoring a hand-picked cut would be fitting to the result); no router, TOP_K stays 12 for every question.

## R158. Complete-evidence (oracle) context with the current model (1 Dec, dev, 82 answerable questions, OpenRouter about $0.2)

Diagnosis, no keep rule. Answerable rows among R156's dev 100. Decide and the answer step see only the gold пункты, each as full text (all pieces of a split пункт joined in order, repeated header lines kept once), labelled like the app; no reference answer is shown. Earlier turns of a conversation use real search (12 calls); the final turn gets the gold. Same env as R156 (gemini-3.8-flash, minimal). Tool: scratchpad `oracle_r158.py`. A Claude Sonnet 5.5 arm was started and stopped by the owner after 16 questions (cost); not reported.

| Arm | Status | Gold kept by Decide | Precision | Recall | F1 | F1 single-act | F1 multi-act |
| --- | --- | --- | --- | --- | --- | --- | --- |
| real search (R156, 12 shown) | 0.84 | 0.64 | 0.71 | 0.60 | 0.63 | 0.73 | 0.53 |
| oracle context | 0.90 | 0.85 | 0.90 | 0.77 | 0.82 | 0.85 | 0.78 |

F1 oracle minus real search: +0.189 (95% CI +0.103 to +0.275; 82 rows, 52 groups). Wrong statuses 13 → 8.

Reading: with the complete necessary text the current model gains about 0.19 F1 on answerable questions and 0.25 on multi-act ones, so context construction (finding all needed пункты, the right table rows, and nothing misleading) is the main limit, not the model. The rest (F1 0.82, Decide keeps 85% of gold, 8 wrong statuses) is Decide's own loss plus possibly incomplete gold labels, the ceiling for this model and these prompts. Caveat: oracle context also removes all distractors; a realistic target lies between the two rows.

## R159. Chunker repairs: numbered пункт written as a heading, pieces over the size limit (1 Dec, offline, $0)

Found by a reviewer and confirmed on the 301 source files. (A) A numbered пункт written as a Markdown heading became a heading label: its rule text lived only in later paths, not as a citable пункт. Exactly 2 cases (lex-2166788 «1. Утвердить Перечень…», lex-7180916 «8. Стационарный пункт…»). Rule, structural, no word lists: a numbered heading is a пункт when the next numbered line continues its number (8 then 9); a section heading «1. Общие положения» followed by пункт 1 stays a heading. Over all files the rule fires on exactly those 2. Only the heading marks are dropped; wording unchanged. (B) 30 pieces exceeded MAX_CHARS (max 6,657): a new piece repeats the first line and table header, then took a full-size line. Now that line is cut at a sentence end to fit after the repeated lines. Code: `ingest/chunker.py` (`_punkt_headings`, `_wrap(limit)`, `_split_long`); tests: 3 in `tests/test_chunker.py` (heading пункт kept, section heading kept, size limit with every word kept in order).

Result against a snapshot of the old output: 17,218 → 17,232 chunks; 0 pieces over 6,000 (max 6,000); 63 new IDs, 49 removed, 88 same ID with a changed embedding input. Changes: lex-2166788 p-1 now holds пункт 1's rule (before: the next paragraph, the rule only in paths of p-1 to p-8); lex-7180916 gets one more part (the file repeats each number in Uzbek and Russian and the chunker opens a part at each repeat), so its later parts shift by one (part-7 → part-8, pril-8 → pril-9 …); table pieces of lex-5871129 and six other annexes are re-split, same citations. Mapping: all 63 changed lex-7180916 chunks map 1:1 to new IDs by identical text (60 citation roots); no dev or val gold cites a removed ID; one frozen-test citation does (counted, not read), so the old → new map is kept for a remap entry. Re-embedding needed: 151 inputs (483,350 characters), of which 79 are identical to inputs already embedded under another ID and 72 are new. Not loaded into the database yet.

## R160. Source-exact table rows and a free row-lookup check (1 Dec, dev only, $0)

Records: `ingest/table_rows.py` (new) cuts every Markdown table inside a пункт into source-exact rows; `ingest/chunker.py` gains `file_units` (each пункт's full lines before splitting; chunk output unchanged, 17,232). One пункт can hold several tables: a new table starts at a `| --- |` rule or where row numbers restart at 1 after an un-numbered row with 2+ filled cells (that row is its header; seen in lex-4649357/pril-1, where the equipment table was glued to the clean-room table and its header read as a row). A one-cell row followed by a row numbered 1 is a section of the table; any other one-cell row is a sub-section of the current item. Each row keeps: exact line, cells, its own table's header, title text before the table, notes after it, section, item (the numbered row an un-numbered row belongs to), act status, entry into force, source URL, path, citation, stable ID `<citation>/t<n>/r<n>`. These are source-exact rows, not legally verified ones. Corpus: 32,578 rows, 930 tables, 753 пункты. Tests: 7 in `tests/test_table_rows.py`. Autoclave: `lex-4649357/pril-1/t3/r5` with the equipment header and the note «Окончательные коды по ТН ВЭД будут определены при таможенном оформлении».

Expectations, written before any lookup code: `eval/golden/review/table-rows-dev-2026-12-01.jsonl`, 35 dev questions with table gold: 16 row questions (expected rows, near-names labelled: similar equipment, packaging, accessory, related item, excluded category, same value other fee) and 19 prose questions (lookup must not replace anything). Families: name→code 3, name→rate 3, code→new code 1, name→code+form 1, name→date 2, fee 3, procedure 2, distance×product norms 1 (multi-row header, out of scope).

Lookup check (scratchpad `row_lookup_check.py`, read-only SQL, gold table given, top 5 rows, rewritten question). Each rule was registered before its run:

| Rule | Questions with an expected row | Expected rows | Rank 1 | Other rows | Prose questions given rows |
| --- | --- | --- | --- | --- | --- |
| 1 ts_rank_cd, any word | 12/16 | 12/22 | 3/16 | 60 | 18/19 (93 rows) |
| 2 BM25 within the table | 12/16 | 13/22 | 7/16 | 56 | 18/19 (93) |
| 3 + prefix lexeme match | 13/16 | 14/22 | 6/16 | 58 | 18/19 (100) |
| 4 + question words found in the table's own path/title/header/notes ignored | 15/16 | 16/22 | 7/16 | 43 | 13/19 (66) |

Finding beyond tables: Postgres 'russian' stems Автоклав → 'автокла' but автоклава → 'автоклав', Чашки → 'чашк' but чашек → 'чашек', so nominative table text and genitive questions do not match; the app's keyword search has the same weakness. Rule 4 finds the autoclave at rank 1 and returns its near-names (water autoclave, autoclaving bags) as separate rows, so Decide can reject them; expected rows found carry header and context 15/15. Not ready: 13 of 19 prose questions would still get rows added (a gate is needed, its threshold from a measured gap), s1-b06 lost its fee row under rule 4, and only 1 of 3 hide rows (s2-d19) and 1 of 3 beer rows (s2-b05) are found. Four rules on 16 questions: stopped here to avoid fitting dev; val untouched. No app or database change.

## R161. Frozen row lookup (R160 rule 4) under real retrieval (1 Dec, dev 100, free)

Correction to R160: 15/16 counts questions with at least one expected row; expected-row recall was 16/22 (72.7%), and the gold table was given. Here the frozen rule runs on every table among the 12 пункты shown in the clean dev run (`run-dev-notable`, all expected statuses), correct or not. Tool: scratchpad `row_lookup_live.py`.

65 of 100 questions show at least one table (179 question-table pairs: 152 answered, 17 not_found, 10 clarification). Row questions present: 9; all required rows found for 7 (s1-b08, s1-b10, s1-b13, s2-d14, s2-b11, s3-b22, s4-f08); s2-d19 1 of 3 hide rows; s1-b06's fee table not shown. Rows added that are neither expected nor labelled near-names: 425 (260 to other answered questions, 121 to the row questions from their other shown tables, 35 to not_found questions, 9 to clarification questions); useful pairs 9 of 179; the autoclave question alone would get 25 extra rows.

Gate signal checked: number of table rows matched by the rarest scoring word of the top row. Pairs with an expected row: 1, 1, 1, 1, 2, 2, 3, 4, 5; other pairs: 64 at 1, 21 at 2, 13 at 3, more higher. No gap, so no threshold (owner's rule). The equipment-name → code family has only 3 questions in this run, too few to develop a gate. Verdict: always-on row addition fails (misleading rows everywhere); no gate from this signal. Next candidate, not run: use the lookup only to choose which piece of a split table is shown (the piece holding the best row) instead of adding rows; context size unchanged, nothing added; to be measured for piece changes on non-row questions.

## R162. Choosing the shown piece of a split пункт by the frozen row lookup (1 Dec, dev 100, free)

Rule, fixed before measuring: for each shown пункт stored in several pieces, run the frozen R160 rule 4 lookup; if it returns a top row, show the piece containing that row's exact source line; otherwise keep the shown piece. Selected пункты and their order never change. Context: `run-dev-notable` (dev 100, all expected statuses). Measured as text, not citation IDs. Tool: scratchpad `piece_select.py`.

Split пункты shown: 73 question-пункт pairs in 29 questions; piece changed in 28; kept for no match 12. Row questions with their table shown (7): s1-b10 autoclave row 0/1 → 1/1 (piece 22 → 19, useful); s1-b08 favipiravir 1/1 → 0/1 (19 → 22, harmful: top row «Машина для … контроля таблеток», the expected row was 2nd); s1-b13 cups 1/1 → 0/1 (19 → 27, harmful: top row the near-name «Чашки Петри», expected 2nd); s3-b22, s2-d19, s4-f08 unchanged with all rows present. Other questions with a split gold table (4): reference numbers in shown text 5 → 5. Negative questions: 6 split пункты shown, 3 changed. Wrong (non-gold) split tables: 62, 24 changed. Totals: useful replacements 1, harmful 2. No question needed rows from several pieces in this run.

Verdict: FAIL, not built. Replacing by the top row is only as good as the top row, and rank 1 is right for about half of row questions (R160: 7/16); a near-name or a non-scope word at rank 1 throws away a piece that already held the answer. The original piece choice (search similarity) already held the expected row in 6 of 7 row questions. As reviewers noted, a same-size context is not noise-free, and a missing gap rejects one gate signal, not every gate.

## R163. Does Decide's selection filter lose needed citations? (1 Dec, dev 82 answerable, complete-evidence context, OpenRouter $0.11)

Same items, oracle context and model as R158 (gold пункты only, full text; gemini-3.8-flash minimal). Only change: the answer step reads and may cite every supplied пункт instead of Decide's selection (`answer_docs` returns all docs); Decide still sets the status, so routing is unchanged (status identical in 82 of 82). Tool: scratchpad `oracle_r163.py`.

| Arm | Status | Precision | Recall | F1 | F1 multi-act |
| --- | --- | --- | --- | --- | --- |
| oracle, answer reads Decide's selection (R158) | 0.90 | 0.90 | 0.77 | 0.82 | 0.78 |
| oracle, answer reads all supplied пункты | 0.90 | 0.90 | 0.78 | 0.82 | 0.79 |

F1 difference +0.007 (CI -0.009 to +0.022). Reading: with complete evidence the selection filter itself loses almost nothing; even with every gold пункт readable the answer step cites only 78% of them (Decide kept 85%). The remaining loss under complete evidence is the answer step citing too little and 8 wrong statuses, not the filter. Under real retrieval (R156: shown 80% → selected 64%) the filter is fed a mix of gold and distractors, where R52 already showed that reading all shown пункты lowers precision; this run does not change that.

## R164. Keyword matching by stem prefix (1 Dec, dev 176, free)

Correction to R163 (reviewer): the 78% recall includes the 8 wrong-status questions scored 0; on the 74 correctly classified ones the answer step cites about 86% of gold (0.78 / (74/82)).

Why: Postgres 'russian' stems Автоклав → 'автокла' but автоклава → 'автоклав' (R160), so table text in the nominative and questions in other cases miss each other in the keyword list. Registered method (scratchpad `kw_prefix_r164.py`): each question word is stemmed as today; a stem of 6+ letters drops its last letter and becomes a prefix term (автоклав → автокла:*); shorter stems and stems with digits stay exact; the same terms build the any-word query and the all-words flag. Everything else frozen (today's index and corpus, RRF 1:3, k 60, in-act search, cross-encoder off, cached vectors of the last turn); the copy of `search()` used matches the app's order on 30 of 30 checked questions. Keep rule: dev gold@12 CI wholly above 0 and no single-act loss.

| Rows | Metric | base → prefix | diff (95% CI) |
| --- | --- | --- | --- |
| all 176 | gold@12 | 0.729 → 0.737 | +0.007 (-0.001 to +0.015) |
| all 176 | gold@30 | 0.831 → 0.834 | +0.003 (-0.004 to +0.010) |
| all 176 | complete@12 | 0.545 → 0.557 | +0.011 (-0.004 to +0.027) |
| single-act 102 | gold@12 / complete@30 | 0.836 → 0.838 / 0.873 → 0.863 | +0.002 / -0.010 |
| multi-act 74 | gold@12 / complete@12 | 0.582 → 0.596 / 0.243 → 0.270 | +0.015 (-0.003 to +0.033) / +0.027 |

Gold entering the top 12: 6 (6 questions); gold leaving it: 2 (2 questions); the top 12 changed in 81 of 176 questions with 116 new non-gold пункты. Verdict: FAIL by a hair (CI lower bound -0.001), no val run, app unchanged. The prefix recovers word forms and helps multi-act a little, but it reshuffles almost half of all rankings with mostly non-gold пункты; better word-form matching alone does not move retrieval beyond noise.

## R165. Blinded expert-review packet of dev failures (1 Dec, free)

Decision after R164: stop small automated retrieval tweaks; gold review improves measurement (it may raise or lower the score), better source representation improves the bot, and both need an expert first. Packet for a customs expert: `eval/golden/review/expert-packet-2026-12-01.html` (read), `.jsonl` (answer sheet, one line per question), `.key.jsonl` (not for the reviewer: passage roles, category, expected status, reference answer). Selection, fixed before building, from the clean dev run: failure categories A answerable but stopped with gold shown (13 → 6 taken), B should refuse or ask but answered (4 → 4), C multi-act partial (23 → 6), D extra citations (8 → 4); within a category by sha1 of the id. Each question shows its user turns and passages P1…Pn in shuffled order (gold, bot-cited and up to 2 shown-but-not-cited; 101 passages, 44 gold), without roles; the bot's answer and status are behind a closed section to open after questions 1–5. Questions: justified answer from these texts; necessary passages; valid alternative citations; conditions or exceptions needed from another provision; answerable without clarification; bot failure type (missed evidence / misinterpreted / cited another valid source / correct / other). Checked: no category text, gold flag or reference answer in the reviewer files (one reference answer quotes its law verbatim, so it appears inside that passage). Next: build only the data structure the findings repeatedly require (table records, rule-exception links, corrected scope or applicability metadata), not a legal graph of all 301 acts.

R165 handoff (same day): the key moved out of the repo to `customs-rag-full/r165-expert-packet-key/` so it is never shared with the packet; the reviewer gets only the `.html` and the blank `.jsonl`. The sheet now records answers 1–5 and `saved_before_opening_bot_answer` separately from question 6, and allows `insufficient_evidence`, `more_text_needed` and `uncertain_or_disputed`; uncertain or disputed findings stay open until adjudicated. Reporting limit: the 20 questions were chosen from failure categories, so they can show which mechanisms are worth fixing, not overall accuracy or how often each failure occurs. After the review, bot errors, valid alternative citations and defective gold labels are counted separately; any gold correction gets a new benchmark version, and its effect is reported apart from software changes. Model experiments are on hold until the answers arrive.
