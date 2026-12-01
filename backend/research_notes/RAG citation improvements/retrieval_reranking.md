# Retrieval and reranking improvements for Russian customs-law RAG

## Which reranker should be tested first?

### Takeaway

Test Qwen3-Reranker-0.6B before 4B, as a local, deterministic replacement or first-pass filter for the current LLM ID-selection reranker. Test it on the full provision where possible, and compare it with the existing BGE reranker using identical candidates. Qwen's vendor evaluation is promising but is not Russian legal evidence, so it is a candidate, not a justified replacement.

### Cited Findings

- Qwen publishes 0.6B, 4B, and 8B rerankers as multilingual, instruction-aware models with a 32K sequence length. Its official implementation formats each input as instruction, query, and document and scores the `yes` versus `no` next-token likelihood. [Qwen model documentation](https://github.com/QwenLM/Qwen3-Embedding/blob/main/README.md)
- In Qwen's own reranking runs over top-100 candidates retrieved by Qwen3-Embedding-0.6B, Qwen3-Reranker-0.6B scored 66.36 MMTEB-R and 67.28 MLDR, versus BGE-reranker-v2-m3 at 58.36 and 59.51; Qwen3-Reranker-4B scored 72.74 and 69.97. These are vendor results, not legal or Russian-specific benchmarks. [Qwen evaluation table](https://github.com/QwenLM/Qwen3-Embedding/blob/main/README.md)
- Qwen recommends a task-specific instruction, reporting a typical 1 to 5 percent drop without one. A Russian task description such as "Найди норму таможенного законодательства Узбекистана, которая прямо отвечает на вопрос" is therefore an experimental variable, not boilerplate. [Qwen model documentation](https://github.com/QwenLM/Qwen3-Embedding/blob/main/README.md)
- BGE-reranker-v2-m3 is explicitly multilingual, Apache-2.0, and is a conventional query-passage cross-encoder that returns a relevance score. It remains a useful lightweight baseline rather than something to discard without an in-corpus comparison. [BGE model card](https://huggingface.co/BAAI/bge-reranker-v2-m3)
- The Qwen official examples use a 2,048-token reranker maximum even though the advertised model context is 32K. The practical test must record actual token length, truncation direction, device, batch size, and latency; a claimed context window is not proof that full-length provision ranking is efficient or accurate. [Qwen reranker example](https://github.com/QwenLM/Qwen3-Embedding/blob/main/examples/qwen3_reranker_transformers.py)
- Existing project research notes that BGE's model-card usage is commonly capped at 512 tokens, so BGE needs sub-provision scoring for long provisions whereas Qwen can plausibly score a complete typical provision. [Project research ledger](../../RAG_RESEARCH.md)

### Inferences

- Start with Qwen 0.6B, not 4B. It is the lower-risk hardware and latency probe, and has a material vendor-reported advantage over BGE on multilingual and long-document reranking. Promote 4B only if 0.6B produces a positive, statistically useful grouped paired result or if an error slice shows that model capacity, rather than context truncation, is the remaining problem.
- Evaluate two representations per provision: (a) the entire provision with heading path and act title, capped only at a predeclared token budget, and (b) overlapping structural windows scored independently, with provision score = maximum window score. The latter avoids hiding a decisive rule deep in a long provision; it should preserve the parent provision as the returned citation.
- Run the cross-encoder on the existing 150-candidate hybrid pool, retain 30 then measure top-8/12 recall. This cleanly tests ranking. Do not first change embeddings, SQL fusion, prompt, or context size in the same experiment.
- Report Recall@8, Recall@12, Recall@30, MRR, nDCG, median/p95 latency, and the share of questions for which a gold provision is moved up or down. Use query-grouped paired bootstrap or the repository's paired clustered standard error, rather than treating individual gold provisions as independent.

### Gaps

- No primary source located that evaluates Qwen3-Reranker on Russian statute provisions or Uzbekistan customs law. The vendor numbers do not establish transfer quality.
- No project measurement yet compares local rerankers on the exact stored candidate pool, full provision text, and real dev questions. That is the decisive offline check.

## Which legal retrieval architecture is most applicable to the observed misses?

### Takeaway

Prioritize a hierarchy-aware second retrieval pass over the best candidate acts, followed by local reranking. For genuinely multi-issue questions, pursue needs-first issue decomposition only if query terms are refined into statute-like queries. Avoid generic decomposition, indiscriminate neighbour expansion, and more equal-weight RRF as first moves.

### Cited Findings

- Legal documents are naturally hierarchical: act, part, section, article, and clause. A legal-information-retrieval study models readers as navigating this tree via headers and shows that titles and hierarchy labels guide discovery of information in leaves. [Legal-tree retrieval study](https://arxiv.org/abs/2203.02259)
- In the project's measured dev analysis, many missed gold provisions are in an act already retrieved; re-searching the two best acts at greater depth raised pool recall to about 0.792 with about 55 candidates. This directly fits a coarse-to-fine act then provision strategy. [Project research ledger](../../RAG_RESEARCH.md)
- On the 226-question Korean statute multi-hop benchmark, Decompose-and-Refine combines atomic issue decomposition with statute-aligned provision, sparse-keyword, and candidate-statute queries, followed by RRF and BGE reranking. It reported retrieval F1/EM of 58.63/34.51, compared with 45.44/26.55 for decomposition without query refinement. [DaR results and ablation](https://arxiv.org/abs/2605.24454)
- In that same ablation, removing decomposition from a system with parametric queries reduced retrieval F1/EM from 55.52/30.09 to 46.74/19.03. This supports testing both decomposition and legal-term reformulation together, not either isolated recipe as a general rule. [DaR ablation](https://arxiv.org/abs/2605.24454)
- DaR reports that allowing up to five statutes per atomic issue lowered retrieval F1 from 58.63 to 52.32 and EM from 34.51 to 19.47. Its evidence suggests issue-level selection is preferable to a large undifferentiated context once an issue has been identified. [DaR issue-selection ablation](https://arxiv.org/abs/2605.24454)
- LegalMALR, a Chinese statute-retrieval study, retrieves multiple legally grounded reformulations and reranks the merged candidates. It uses top-60 dense candidates followed by top-10 reranking; its authors frame the gain as addressing the lexical and legal-reasoning gap. [LegalMALR method](https://arxiv.org/abs/2601.17692)
- LegalMALR is not a cheap template: its learned multi-agent reformulation policy was trained with LoRA on eight RTX 4090 GPUs for about 16 hours. Its architectural conclusion is useful, but its trained controller should not be replicated before a simple fixed policy is proven on the project's dev split. [LegalMALR implementation](https://arxiv.org/abs/2601.17692)

### Inferences

- The highest-value retrieval experiment is a deterministic coarse-to-fine pipeline: hybrid retrieve a broad pool, aggregate evidence by act, choose the best two acts using a fixed aggregate score, retrieve 20 to 50 provision windows within each selected act, deduplicate to parent provision, then cross-encode the merged pool. It targets the observed right-act/wrong-provision failure directly and requires no API calls if query embeddings are cached and a local reranker is installed.
- Make act selection a measured candidate generator, not a hard filter. Preserve a small global backstop, for example the global top 20, because cross-act questions and regulation-to-annex dependencies are real. Compare `act-first`, `global-only`, and `act-first + global backstop` under the same total provision budget.
- A later needs-first experiment should use predeclared eligibility: questions with at least two gold provisions, conjunctions/alternatives, or known multi-issue metadata. For each issue, generate three structured query forms: a Russian provision-style rule, sparse legal terms, and act/topic terms. Merge per-issue candidates and force one primary provision per issue only for retrieval evaluation, not generation. This reproduces the useful DaR distinction while avoiding an unmeasured always-on agent loop.
- Query reformulation is paid or local-model work. First audit whether the current rule-based split supplies separate recall gains. If it does not, do not pay for a rewrite model. If it does, run a small approved comparison of fixed legal-term rewriting against the unsplit query, with retrieval-only metrics before any end-to-end generation.

### Gaps

- DaR is Korean and uses a 226-item benchmark. Its reported gains do not prove the same magnitudes for Russian, Uzbek legal entities, or this corpus.
- The act metadata and cross-reference graph coverage in this corpus have not been quantified. Citation-graph propagation should wait until a parser can measure how many explicit references resolve exactly and whether they recover actual dev misses.

## What offline-first research plan is justified, and what should be deferred?

### Takeaway

Use stage-level provision recall and rank metrics as the gate for retrieval changes, retaining the project rule that only a result exceeding grouped paired uncertainty merits a paid answer-generation run. The first two experiments should be local cross-encoder reranking and coarse-to-fine act retrieval. Do not spend effort on methods already contradicted by the project's evidence or methods whose necessary data and cost are not yet justified.

### Cited Findings

- Qwen's reranker results are measured after a fixed top-100 candidate retrieval, which reinforces separating candidate-pool recall from reranking quality. [Qwen evaluation protocol](https://github.com/QwenLM/Qwen3-Embedding/blob/main/README.md)
- DaR evaluates provision-level set F1 and exact match, alongside answer metrics. Its benchmark contains gold statutory provision contexts, which is the same evaluation granularity needed here rather than document-only hit rate. [DaR evaluation design](https://arxiv.org/abs/2605.24454)
- LegalMALR reports Recall@K, MRR@K, nDCG@K, and HitRate@K, with the final cutoff fixed at 10. Those metrics distinguish a candidate-generation loss from a rank-order loss. [LegalMALR metrics](https://arxiv.org/abs/2601.17692)
- The project's existing analysis shows that the candidate pool is a more binding ceiling than the current LLM reranker at the current shallow pool, while deeper in-act retrieval is promising. [Project research ledger](../../RAG_RESEARCH.md)
- The project has already measured failures or weak returns from neighbour expansion in the pool, present BM25/RRF variants, citation caps, post-hoc citation filtering, strict quote verification, and focused citing. Repeating those as broad improvements is not justified. [Project research ledger](../../RAG_RESEARCH.md)

### Inferences

- Offline experiment 1, local reranker: freeze the current hybrid pool per query. Score BGE window-max, Qwen 0.6B full-provision, and Qwen 0.6B window-max. Compare all at top 8, 12, and 30 to the current LLM reranker traces. Outcome rule: keep only a configuration whose provision recall and rank movement improve beyond grouped paired uncertainty without unacceptable latency.
- Offline experiment 2, hierarchical pool: using cached query vectors, compare a global pool at the same final candidate budget against: top-1 act plus global backstop, top-2 acts plus backstop, and top-3 acts plus backstop. For every version record `gold absent from global pool`, `gold in selected act but missed by in-act search`, and `gold selected but below cutoff`. This makes the owning failure explicit.
- Offline experiment 3, long-provision representation: compare existing first-window ranking with max-over-structural-windows, and include heading path and Russian act/annex description in each scoring window. The retrieval key remains the parent provision ID, avoiding a false gain from creating multiple citation opportunities for one provision.
- Offline experiment 4, query splitting audit: stratify dev by gold-count and compare unsplit query versus existing rule-based subqueries. Only if the multi-issue stratum gains should a legal-term rewrite trial be proposed, with a cost estimate and approval before any model calls.
- For every experiment, lock dev definitions and exclude the frozen test split; report the paired difference, its clustered standard error by golden `group`, confidence interval, and per-slice counts. Confirm one successful candidate only once on validation before a paid run.
- Defer new embeddings until the reranker and hierarchy tests are complete. Changing embeddings requires re-embedding the corpus, confounds the active pool investigation, and does not directly repair a miss that already sits in the right act.
- Defer agentic retrieval loops, HyDE, synthetic query/document expansion, fine-tuning, citation-graph reranking, and context-generation changes. They either need paid/generative calls, corpus-wide preprocessing, supervised data, or a reliable parsed citation graph. None isolates the observed stage failure as directly as the first two experiments.

### Gaps

- The project needs a predeclared practical latency budget for local inference. Without it, a statistically better 4B reranker cannot be judged deployable.
- Current traces should be checked for stable candidate IDs and exact ranks at each stage. If they lack them, add trace fields before conducting comparisons; otherwise apparent reranker changes may actually be different candidate pools.
