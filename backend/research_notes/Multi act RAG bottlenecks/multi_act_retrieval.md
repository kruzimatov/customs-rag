# Multi-act legal retrieval

## Which methods improve multi-act retrieval beyond embeddings?

### Takeaway

For this pipeline, the priority is a recall intervention that supplies complementary acts before the top-12 cut. The most credible candidates are the already promising HyDE query view, then a small, legal-role-aware decomposition or multi-reformulation experiment. Structure-aware expansion is valuable only when the corpus has reliable explicit links, while arbitrary act-diversity quotas and a learned passage graph are not currently justified.

### Cited Findings

- Statutory article retrieval differs from ordinary document retrieval because an article's full meaning may depend on the code, title, chapter, section, headings, and neighboring articles. The graph-augmented statutory retriever G-DSR therefore encodes legislative topology; on the expert-annotated French BSARD dataset it beat a pre-finetuned DPR by 6% R@100, 9% R@200, and 5% R@500, and the authors identify neighbour information, rather than a particular GNN, as the important ingredient. [Finding the Law](https://arxiv.org/abs/2301.12847)
- Question decomposition retrieves separately for each sub-question, then merges the pools. On open-domain multi-hop benchmarks, it improved Hits@10 by 2.9 points alone, but its larger gains came with a cross-encoder reranker: the combined system reached 87.2% Hits@10 and 0.635 MRR@10. This is evidence for complementary-evidence recall, not evidence that decomposition should be adopted with this project's current no-reranker stack. [Question Decomposition for RAG](https://aclanthology.org/2025.acl-srw.32/)
- HyDE embeds an LLM-written hypothetical answer rather than the user question. It was designed for zero-shot dense retrieval and the paper reports strong cross-task and non-English performance, but explicitly warns that the generated document is fake and may hallucinate. HyDE is a retrieval view only, never evidence or a citation source. [HyDE](https://aclanthology.org/2023.acl-long.99/)
- Iterative multi-hop retrieval has open-domain support, but its usual cost is several model calls and error propagation. EfficientRAG was proposed specifically because earlier iterative systems repeatedly call an LLM; its evidence is three open-domain multi-hop datasets, not statutes. [EfficientRAG](https://aclanthology.org/2024.emnlp-main.199/)
- Passage-graph retrieval can expand scope beyond lexical or vector neighbours. HopRAG constructs LLM-generated pseudo-query edges at indexing time and traverses them at query time, but its evaluation is multi-hop QA rather than legal statutes, so it is not direct support for building a new learned graph here. [HopRAG](https://aclanthology.org/2025.findings-acl.97/)
- Selecting evidence as a set rather than independently ranked passages has multi-hop evidence support: joint candidate clusters that account for inter-sentence links and query coverage gave 30.5 Recall@2 on QASC and 67.6 F1 on MultiRC. The method uses a trained RoBERTa reranker and has no legal evaluation. [Joint Candidate Evidence Retrieval](https://aclanthology.org/2021.naacl-main.363/)

### Inferences

- Recall before shown top 12: HyDE, decomposition, multi-query fusion, iterative retrieval, and explicitly linked expansion all change the candidate pool. They should be judged primarily by gold coverage at 12, plus the multi-act slice and the number of distinct required acts recovered.
- Ranking within shown evidence: reranking, set selection, and diversity selection mainly decide which candidate survives a fixed context budget. They cannot recover a whole act absent from the pool.
- Project evidence changes the ordering. `Handoff` records embedding-2 gold@12 0.763 overall but 0.597 for multi-act against 0.833 for single-act; the usual failure is a second act absent from the list. The same record says HyDE's dev end-to-end multi-act F1 improved 0.516 to 0.567, while overall change was within noise. This makes validation of the existing HyDE view the first recommendation, not a new graph or a default reranker. [Project handoff](/Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/HANDOFF-2026-11-25-gemini.md)
- The same project record says act-diversity quota was negative on validation and citation/neighbour expansion reached at most about 15% of misses. Treat both as evidence against generic diversification and ungrounded graph traversal in the present corpus. [Project handoff](/Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/HANDOFF-2026-11-25-gemini.md)

### Gaps

- I found no controlled paper evaluation of HyDE, decomposition, multi-query RRF, or learned graph traversal on Russian Uzbekistan customs statutes. The cited open-domain gains therefore do not establish an expected effect size here.
- Multi-query RRF is a useful engineering pattern, but the commonly cited RAG-Fusion preprint reports manual answer assessment rather than a legal retrieval benchmark. It is insufficient as legal-specific efficacy evidence. [RAG-Fusion](https://arxiv.org/abs/2402.03367)

## What legal and statutory evidence supports or limits them?

### Takeaway

The legal literature supports respecting statute structure, precise evidence units, and legal-domain relevance rather than relying on semantic similarity alone. It also provides a caution that a general reranker can be worse than no reranker on legal material. None of this overrides the project's stronger, directly applicable finding that Gemini embedding 2 plus its old cross-encoder did not benefit from reranking.

### Cited Findings

- G-DSR directly studies statutory article retrieval and argues that articles are interdependent rather than complete independent documents. Its gains were strongest on recall-oriented pre-fetch metrics, which is the relevant stage for a missing procedure, annex, exception, or deadline. [Finding the Law](https://arxiv.org/abs/2301.12847)
- LegisSearch represents laws, articles, and attachments as graph nodes with parthood relations, topics, legal-foundation relations, and temporal metadata. It reports that LLM query expansion has domain-dependent benefits, with gains in some thematic areas and failures where contextual meaning is not captured. This supports a conservative, slice-level test of legal-role queries, not broad corpus graph construction. [LegisSearch](https://link.springer.com/article/10.1007/s10506-025-09482-6)
- LegalBench-RAG is a legal retrieval benchmark of 6,889 expert-annotated query-snippet pairs across 714 documents. Its authors argue for minimal exact snippets because excessive context costs more and can increase irrelevant-context risk. [LegalBench-RAG](https://arxiv.org/abs/2408.10343)
- In LegalBench-RAG's reported setup, Recursive Text Character Splitting without Cohere reranking performed best; the general-purpose reranker was inferior, including on technically specialized MAUD contracts. That is compatible with, but does not prove, this project's result that the old cross-encoder did not help Gemini embedding 2. [LegalBench-RAG](https://arxiv.org/abs/2408.10343)
- LeCaRD-Elem shows, in Chinese legal case retrieval, that legal relevance goes beyond general semantic similarity and that explicitly modeling legal elements improved retrieval over prior methods. This is case-law evidence, not statutory multi-act evidence, but it supports expressing a question's legal roles, such as base rule, procedure, exception, annex, and deadline, as separate retrieval intents. [LeCaRD-Elem](https://aclanthology.org/2024.findings-acl.139/)

### Inferences

- Preserve the existing пункт as the citation unit and its act/path metadata. For retrieval, a legal-role query may be an additional view, for example "base entitlement", "procedure or filing step", "exception", "annex/list", or "deadline", but the answer can cite only retrieved source пункты.
- A deterministic graph built from validated act-to-act and пункт-to-пункт references would be qualitatively different from a learned pseudo-query graph. It is auditable and can retrieve a referred procedure or annex after a relevant seed. However, the existing low link reach means it belongs behind a measured coverage gate, not the default path.
- Do not revive cross-encoder or LLM reranking by default. LegalBench-RAG supplies a relevant negative result, and the project has a more decisive changed-stack result: embedding-2 plus the old cross-encoder was -0.004 at search @12 and the LLM reranker was not measurable. [Project handoff](/Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/HANDOFF-2026-11-25-gemini.md)

### Gaps

- LeCaRD and COLIEE primarily cover case retrieval, entailment, or case-law tasks. They cannot by themselves validate retrieval across Uzbekistan base law, subordinate procedure, annex, and deadline documents.
- LegalBench-RAG is contract-focused and mostly evaluates precise snippets, not linked statutory instruments. It is useful for metric discipline and reranker caution, not a substitute for the project's dev/val evidence.

## What should be tested safely in this pipeline?

### Takeaway

Run retrieval-only, cached-vector dev experiments first and select on the predefined multi-act coverage measure. Make one paid call only for a bounded query-generation experiment after an explicit cost estimate and approval. Confirm exactly one dev winner on validation, then consider an end-to-end run. Never use frozen test rows or gold questions as prompt demonstrations.

### Cited Findings

- Legal retrieval evaluation should measure precise relevant snippets, not only document IDs or broad chunks. LegalBench-RAG supplies character-level source locations for this purpose. [LegalBench-RAG](https://arxiv.org/abs/2408.10343)
- The statutory-retrieval paper explicitly distinguishes recall-oriented pre-fetching from rank-aware ranking metrics and optimizes the former for its graph-augmented candidate stage. [Finding the Law](https://arxiv.org/abs/2301.12847)
- Multi-hop decomposition has demonstrated complementary-document gains, but the same study attributes much of the strongest configuration's benefit to reranking. [Question Decomposition for RAG](https://aclanthology.org/2025.acl-srw.32/)

### Inferences

The following experiments are recommendations for this repository, not claims established by the papers. Baseline is the saved Gemini embedding-2 hybrid ranking and its current top-12 selection. The primary outcome is gold пункт recall@12 on the predeclared multi-act dev slice. Report overall recall@12, required-act coverage@12, citation-set recall@12, per-question delta, paired clustered CI by golden `group`, and the number of queries and groups. The dev definition, prompts, parameters, random seed, query-vector cache, and result IDs must be fixed before examining scores.

| Priority and intervention | Stage changed | Minimal dev experiment | Tradeoffs | Pre-registered keep rule |
|---|---|---|---|---|
| 1. Confirm existing HyDE mixture | Candidate recall before 12 | Replay cached base and HyDE query vectors for the fixed dev set. Compare the already selected mixture to base, then run the one frozen validation confirmation only if dev passes. | One extra generation and embedding per query in production, hallucinated pseudo-text, modest context drift. | Keep only if multi-act recall@12 mean delta is positive, its paired clustered 95% CI is entirely above 0, overall recall@12 does not fall, and validation repeats a positive multi-act delta with CI lower bound above 0. Otherwise delete the switch. |
| 2. Legal-role decomposition, 2 or 3 views maximum | Candidate recall before 12 | After cost approval, generate exactly: original legal rewrite plus up to two bounded roles selected from procedure, exception, annex/list, deadline. Retrieve fixed depth per view, fuse with current RRF, deduplicate by пункт ID, select 12 with no reranker. Log every generated view. | Paid query generation, latency, poor decomposition can lose an entity or invent a role. The literature's strongest decomposition result used reranking, which is deliberately excluded here. | Keep only if it beats the confirmed HyDE baseline on multi-act recall@12 with clustered CI entirely above 0, has no negative overall CI, and does not increase median retrieval calls above 3. Confirm once on val before any end-to-end call. |
| 3. Deterministic explicit-reference expansion | Candidate recall before 12 | Offline only: build no new learned graph. From existing parsed citations, for each baseline top-12 seed, add one outgoing validated reference candidate, then replace only the lowest-ranked same-act candidate. Compare reference-only, baseline, and union. First measure oracle reach from top-30. | Cheap and auditable, but parser quality, amendments, repeals, and hub provisions can inject noise. Existing project reach is low, so it may be stopped at diagnosis. | Implement only if the offline reach audit finds at least 20% of currently missing multi-act gold act IDs reachable from top-30 seeds through validated references. Keep the expansion only if multi-act recall@12 CI is above 0 and overall recall@12 does not decline. |
| 4. Explicit set coverage selector, not act quota | Selection within a fixed candidate pool | Offline: take the existing top-30 pool. Select 12 greedily by current RRF score plus novelty for legal-role labels inferred solely from deterministic metadata: act, document type, annex flag, cited-by relation. Include an ablation with score-only selection. | No API cost, but label quality is limited and a diversity objective can replace the actually relevant same-act provisions. The already failed act quota is a warning. | Keep only if it improves multi-act recall@12 with clustered CI entirely above 0 and changes no more than three selections per median query. A negative validation delta drops it permanently. |
| 5. Multi-query paraphrase fusion | Candidate recall before 12 | Only after priority 2 fails or is too costly. Generate two legal-term paraphrases, not a decomposition and not gold-derived examples. Retrieve and RRF-fuse with the original plus confirmed HyDE view. | Similar cost to decomposition but less controllable coverage. Generic RAG-Fusion evidence is weak for law. | Keep only if it exceeds the better of base and HyDE on multi-act recall@12 with CI entirely above 0, and each additional view contributes at least 5% unique gold recovery on dev. |

- Do not test a new learned passage graph, generic nearest-neighbour traversal, generic reranking, or wider context as the next default. These are either expensive/index-changing, target ranking rather than the missing-act pool, or already have a project-specific negative result. The papers support them only in non-legal data or with a different reranking stack. [HopRAG](https://aclanthology.org/2025.findings-acl.97/) [Joint Candidate Evidence Retrieval](https://aclanthology.org/2021.naacl-main.363/) [LegalBench-RAG](https://arxiv.org/abs/2408.10343)

### Gaps

- The current gold schema may not explicitly label required act IDs and legal roles. If so, calculate gold coverage from existing cited chunk IDs first. Do not annotate or derive prompt examples from frozen test items.
- No pre-registered practical budget for extra retrieval calls or p95 latency was found in the supplied project record. Before approving a paid production-like run, set a dollar cap, maximum calls per query, and p95 latency limit. This is an operational decision, not something the literature can settle.
