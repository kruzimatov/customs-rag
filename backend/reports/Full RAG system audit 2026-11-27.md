# Full customs-rag system audit

**Date:** 27 November 2026  
**Scope:** Read-only synthesis of the architecture, evaluation, bottleneck, gold-integrity, multi-act, research-log, handoff, and historical-architecture records. No code, configuration, data, tests, servers, jobs, or paid API calls were changed or run.

## Bottom line

**Measured fact.** The deployed code is a citation-restricted FastAPI RAG system over Russian Uzbekistan customs-law text. Its checked-in default is the legacy OpenAI profile: `text-embedding-3-large`, the `embedding_large_v2` column, a BGE cross-encoder, and an OpenAI answer model. It uses hybrid PostgreSQL search, a top-12 context limit, LLM evidence selection called Decide, structured generation, and ID-based citation verification. [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)

**Measured fact.** The best research direction is different: Gemini embedding-2, no cross-encoder, tuned Gemini Flash Decide and answer prompts, hybrid RRF, and a HyDE vector mixture. This direction materially improves retrieval, especially multi-act retrieval, but it has not received a full end-to-end validation run. Its R104 dev end-to-end F1 gain was +0.015, 95% CI -0.018 to +0.049, so it did not pass the project’s prespecified overall keep rule. [Research log, R98-R110](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/docs/RAG_RESEARCH.md>)

**Conclusion.** Gemini should **not** be promoted today. It is the candidate production path because its retrieval evidence is stronger and it removes two unhelpful ranking stages, but it still requires a pre-registered, full end-to-end validation confirmation. The current code should not be described as already running the Gemini design.

This report labels statements as **Measured fact**, **Inference**, or **Proposal**. A measured fact reports recorded code or results. An inference interprets those facts. A proposal recommends future action and is not evidence that it already works.

## 1. What the system is today

### Checked-in production default

**Measured fact.** Today’s runtime path is:

1. Ingest Russian legal markdown into stable, citable point-level chunks.
2. Rewrite a conversational question into a standalone Russian question.
3. Embed that rewrite using OpenAI `text-embedding-3-large`.
4. Search PostgreSQL through Russian full-text search and vector search, then fuse ranks with weighted reciprocal-rank fusion, keyword weight 1, vector weight 3, RRF k 60.
5. Expand vector search inside up to five acts represented near the top of the fused list.
6. Run a local BGE cross-encoder over the candidate windows and keep a ranked pool.
7. Have an LLM select up to 12 provisions from that pool.
8. Run Decide on the shown provisions to choose evidence and a route.
9. Generate a structured answer only from Decide-selected evidence.
10. Verify that every final answer sentence has at least one citation ID and that every cited ID was available to generation.

The public API returns `answered`, `not_found`, or `clarification_needed`, plus cited sources. [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)

**Measured fact.** The checked-in application does not contain a HyDE runtime node or configuration option. Gap search and shown-neighbour logic remain disabled branches. The API accepts `as_of_date`, but does not apply it, and retrieval does not filter documents by legal status or effective date. Therefore, the product must not imply that an answer is historically qualified by the supplied date. [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)

### Measured Gemini research path

**Measured fact.** The Gemini track found the following:

| Component | Evidence | Result |
| --- | --- | --- |
| Embeddings | R80, pooled dev and val search-only | embedding-2 gold@12 0.763, versus Gemini 001 0.727 and OpenAI without reranking 0.574 |
| Cross-encoder | R80 | Adding it to embedding-2 changed gold@12 by -0.004, 95% CI -0.039 to +0.031 |
| LLM reranker | R81 | No measurable top-12 gain |
| Hybrid RRF | R84 and R100 | Keep the existing 1:3, k60 hybrid scheme; vector-only and alternatives did not win |
| Tuned Flash on fixed context | R79 | Val F1 0.737 versus gpt-4.1 0.714, difference +0.023, CI -0.036 to +0.083 |
| HyDE vector mixture | R98 | Top-12 recall +0.029 on dev and +0.042 on val, both CIs above zero |
| HyDE end to end | R104 | Dev strict F1 0.685 to 0.701, +0.015, CI -0.018 to +0.049 |

The underlying round-by-round record is [RAG_RESEARCH.md](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/docs/RAG_RESEARCH.md>) and the contemporaneous [Gemini handoff](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/HANDOFF-2026-11-25-gemini.md>).

**Inference.** The Gemini path is simpler and better supported than the current default because embedding-2 made both the cross-encoder and LLM reranker unnecessary in the measured retrieval setting. It is not yet a production result because the most relevant result, end-to-end F1 under live retrieval, is incomplete on validation.

## 2. How the stages fit together

```text
Legal markdown
  -> point-level citable chunks, path and source metadata
  -> embeddings and PostgreSQL storage

Question plus short conversation history
  -> Rewrite: standalone Russian question
  -> HyDE mixture: research candidate only, not checked-in runtime
  -> query embedding
  -> hybrid FTS + vector search, weighted RRF
  -> candidate pool and top-12 allocation
  -> Decide: select sufficient shown evidence or stop/clarify
  -> structured answer generation from selected evidence
  -> citation-ID verification
  -> terminal status and API response
  -> deterministic gold-ID scoring in evaluation
```

### Ingestion

**Measured fact.** Ingestion makes a citable unit for each `пункт` where possible. Its ID encodes document, section, article, and point; very long points are split with a `#` suffix. The embedding input is the structural path, including available Russian title and annex name, followed by text. Loading upserts documents and chunks and fills the configured embedding column. [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)

**Inference.** Point-level units are a defensible legal retrieval granularity because citations identify a concrete provision. The important unresolved production risk is provenance: model name, embedding recipe, and vector-column identity are configured independently and are not validated at startup.

### Rewrite and HyDE

**Measured fact.** Rewrite uses recent conversation history to make a standalone Russian search question. The current default uses a rewrite but not HyDE. R98 found that a HyDE vector mixture improved top-12 gold-provision recall on both dev and val. HyDE-only and separately fused HyDE search did not pass. [Research log](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/docs/RAG_RESEARCH.md>)

**Inference.** HyDE is a narrow retrieval candidate, not a general answer-writing stage. The evidence supports only the tested vector mixture, not adding multiple generated queries or a broader query-expansion system.

### Embedding and hybrid search

**Measured fact.** Both the default and candidate paths use keyword plus vector retrieval. The candidate embedding-2 profile retained the current weighted RRF because vector-only retrieval was worse at top 12 and alternate weighting and score fusion did not beat it. This is evidence to preserve the keyword side, not to replace Postgres or add another vector store. [Bottleneck audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/bottleneck_audit.md>)

### Top-12 allocation

**Measured fact.** The answer pipeline ultimately shows 12 provisions to the selection and answer stages. In multi-act dev questions, many required companion provisions are already in the ranked list but below that boundary: among 40 missing gold acts, 21 first appeared at ranks 13 to 30, 18 at ranks 31 to 250, and one was absent. [Bottleneck audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/bottleneck_audit.md>)

**Inference.** The primary live retrieval problem is evidence allocation into a small context, especially for companion acts. It is not simply failure to recognize another act or total inability to retrieve it.

### Decide, generation, verification, and status

**Measured fact.** Decide is an LLM evidence selector. It receives shown context, selects IDs, and classifies the situation. Code then enforces an important rule: a `not_in_context` claim is ignored if Decide named a shown ID, and a `sufficient` claim is ignored if it named none. Generation receives only selected evidence. Verification ensures that each answer sentence has a citation, and each citation is in that generation evidence set. [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)

**Measured fact.** Verification currently validates **allowed citation IDs**, not semantic entailment. It proves that the model did not cite a provision outside the shown and selected evidence. It does not prove that the cited text supports the adjacent sentence, that the answer is legally correct, or that it is complete.

**Measured fact.** The current default also has a 0.45 cosine-similarity `not_found` gate before Decide. On embedding-2, it fired for none of 217 dev rows and similarities overlapped heavily across statuses. It is invalid as an embedding-2 answerability gate. [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)

**Inference.** Decide is not merely a route classifier. It is an evidence-selection loss point. A selected-ID constraint gives it more operational meaning than its raw text verdict.

### Deterministic scoring

**Measured fact.** Evaluation compares canonicalized final citation IDs to canonicalized annotated gold IDs. Per item, it computes citation precision, recall, and F1 from ID sets. Any status mismatch makes the citation score zero. The headline is a macro average over items. [Evaluation audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/evaluation_audit.md>)

## 3. How a missing multi-act provision is known

**Measured fact.** The project does not infer absence from answer prose. For a saved run it compares sets:

1. `gold` is the item’s annotated canonical provision-ID set.
2. `retrieved` is the recorded top-12 provision-ID set actually shown to the model.
3. IDs are canonicalized by stripping long-point `#` suffixes.
4. `gold_not_shown = gold - retrieved`.
5. `shown_not_selected = (gold intersect retrieved) - selected`.
6. `selected_not_cited = (gold intersect selected) - cited`.

For an item whose gold IDs span more than one act prefix, the same comparison identifies whether a required act never entered shown context. This is an evidence trace, not a prose interpretation. [Bottleneck audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/bottleneck_audit.md>)

**Measured fact.** In the R104 HyDE dev trace, 125 gold provisions were not shown, 55 were shown but not selected, and 22 were selected but not cited. Multi-act items contributed 106, 33, and 17 respectively. These are sequential stage losses, not competing counts of a single root cause. [Stage diagnostic CSV](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/reports/bottleneck-stage-diagnostic-2026-11-27.csv>)

**Limitations.** “Not shown” means only that the item was absent from that saved run’s recorded top 12. It does not mean it is absent from the corpus, from the top 30, or from all possible retrievals. It assumes the gold ID is necessary and does not apply the separate alternative-citation mapping. It also inherits every legal-quality limitation in the gold labels. A trace proves what the model saw, not what a legal expert would accept.

## 4. Causal bottlenecks

### Ordered active losses

| Order | Measured loss in R104 HyDE dev | Meaning | Evidence-backed conclusion |
| --- | ---: | --- | --- |
| 1 | 125 gold provisions not shown | Retrieval and top-12 allocation | Largest active loss, overwhelmingly multi-act: 106 of 125 |
| 2 | 55 shown gold provisions not selected | Decide evidence selection | Substantial, causal downstream loss |
| 3 | 22 selected gold provisions not cited | Generation citation use | Real but smaller loss |
| 4 | Clarification status | 11/18 correct on dev in the earlier handoff | A separate unresolved policy problem |

**Measured fact.** Not-found handling is not the current measured bottleneck in the tuned Flash track: it got not-found correct on 23/23 dev and 10/10 val examples cited in the handoff, and R108 found no false answers on not-found items in either R104 dev arm. The 0.45 gate is not useful on embedding-2. [Bottleneck audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/bottleneck_audit.md>)

**Inference.** The next retrieval question is narrow: can a needed companion provision enter the top 12 without evicting a more useful provision? The next selection question is also narrow: can Decide retain additional necessary evidence without degrading citation precision or routing? Neither question justifies a wholesale retrieval rebuild.

### Bottlenecks removed by model changes or measured negative results

**Measured fact.** The following are not current default candidates on the embedding-2 setting:

- Cross-encoder reranking: no gain after embedding-2.
- LLM reranking: no measurable gain.
- Generic larger fixed context, 12 to 15: failed because it also displaced prior gold selections.
- Act quotas, question splitting, title search, code slots, generic cross-act links, neighbours, sibling merging, section vectors, and act-graph expansion: failed local keep rules or did not outperform the next-ranked provisions.
- Hybrid weight retuning, equal keyword weighting, BM25 substitution, and relative-score fusion: no top-12 improvement.
- Old gap queries and fresh gap search: not confirmed.
- Literal and cosine not-found gates: high false-refusal risk or no measurable target loss.
- HyDE alone and separately fused HyDE: failed. Only the tested vector mixture is supported.

[Bottleneck audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/bottleneck_audit.md>)

## 5. Gold integrity and legal-review queue

### What passed automatically

**Measured fact.** The 400-item data set has 217 dev, 69 val, and 114 frozen test items. All 400 final rows pass Pydantic validation and type-to-status rules. All 852 unique seed or citation IDs resolve to non-empty local source text. There are no duplicate IDs, exact or measured near-duplicate questions, or group leaks across splits. The test checksum matches its recorded SHA-256. [Gold-integrity audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/gold_integrity_audit.md>)

**Measured fact.** Finalization can be reconstructed from stored raw, judge, and review artifacts for 398 of 400 rows. Two test rows, `s4-c11` and `s4-c12`, have final citations, group, or provenance that do not reproduce from the stored chain.

### Why this is not legal correctness

**Measured fact.** All three data-set roles were Claude sub-agents, including the attorney-role sub-agent. There has been no human attorney review. The stored artifacts establish model-based generation and model-based filtering, not human legal certification.

**Measured fact.** Among the 852 sources, 759 are marked `in_force`, 92 `unknown`, and one is `repealed`. Seventy items depend on at least one `unknown` source. A lexical-overlap smoke test found no cited-answer pair with zero normalized word overlap, but that does not establish entailment, currency, applicability, or controlling authority.

### Exact attorney and data-steward queue

**P0, legal currency.** `test:s3-i14` cites `lex-5788310`, marked repealed. A human customs-law attorney must decide whether the question is intentionally historical; otherwise identify current controlling authority and approve a corrected citation and status.

**P1, legal currency.** The following exact source-to-item mappings need a human decision about force, controlling authority, supersession, replacement, or exclusion. `unknown` is a warning, not a finding that the item is wrong.

| Unknown source | Affected item IDs |
| --- | --- |
| lex-13906 | dev:s3-a04 |
| lex-210545 | val:s4-a13 |
| lex-2135967 | val:s4-b02 |
| lex-2166788 | dev:s2-b04, dev:s3-a11, dev:s2-b14, dev:s2-b08, test:s4-b13 |
| lex-2431706 | dev:s3-a17 |
| lex-2459163 | dev:s3-a20 |
| lex-246698 | dev:s3-a21 |
| lex-2619560 | test:s4-b13, test:s4-b12 |
| lex-279301 | dev:s3-a04, dev:s3-b03 |
| lex-2920911 | dev:s3-b04, dev:s3-g06 |
| lex-297255 | dev:s3-b07 |
| lex-3326423 | dev:s3-a09, dev:s4-c07, test:s3-o08 |
| lex-3403514 | test:s4-c09 |
| lex-451458 | dev:s0-06 |
| lex-462045 | val:s3-e05 |
| lex-4733026 | val:s3-e17, val:s4-h04 |
| lex-4806558 | test:s3-f08 |
| lex-4908422 | val:s3-f11 |
| lex-4911947 | test:s3-f12 |
| lex-4912190 | test:s3-f13 |
| lex-4912261 | test:s3-g01 |
| lex-5131865 | dev:s2-a17, val:s3-g05 |
| lex-5179158 | val:s3-g08, test:s3-g07, test:s4-h06 |
| lex-5308718 | dev:s3-h01 |
| lex-5450866 | test:s3-h12 |
| lex-5485658 | dev:s3-h13 |
| lex-5592820 | dev:s3-c05, test:s4-h11 |
| lex-5670118 | test:s3-i09 |
| lex-5740092 | val:s3-i10 |
| lex-5796669 | dev:s3-j01 |
| lex-5801144 | val:s3-j04 |
| lex-5877863 | test:s3-i01, test:s3-j09, test:s3-j08, test:s4-i03 |
| lex-5936145 | val:s3-j10 |
| lex-6524632 | dev:s0-06, dev:s0-01, dev:s0-04, dev:s0-08, dev:s0-09, dev:s0-15, val:s3-l01 |
| lex-6832899 | test:s3-l08, test:s4-f11 |
| lex-7180916 | test:s3-m02, test:s4-i10, test:s3-m03 |
| lex-7357270 | dev:s2-d14, dev:s2-a16, dev:s2-c08, dev:s2-c09, dev:s2-c23, dev:s1-b03, dev:s1-b06, val:s3-o09, test:s3-m09 |
| lex-818472 | test:s4-f16 |

This is 70 distinct items and 73 item-to-unknown-source links.

**P1, provenance.** A data steward must repair the provenance chain for `test:s4-c11` and `test:s4-c12`, recording the citation-changing decision. A human attorney must then confirm the retained citations and answer.

**P2, source boundaries.** `dev:s1-b12` and `val:s3-k02` use inferred chunk `lex-6201435/main/p-1`. An attorney must confirm the boundary, citable text, and support.

**P2, seed-to-citation handoffs.** A human attorney must confirm whether the final authority is controlling and whether the seed authority must remain cited for these seven items:

| Item | Seed act | Final cited act or acts |
| --- | --- | --- |
| dev:s2-a16 | lex-2989936 | lex-2876352, lex-6334883, lex-7357270 |
| dev:s2-a17 | lex-3765553 | lex-5131865 |
| dev:s1-b12 | lex-4649357 | lex-6201435 |
| dev:s3-b11 | lex-3160012 | lex-4737514 |
| dev:s2-b18 | lex-6266709 | lex-5205248 |
| dev:s2-d19 | lex-3802366 | lex-7432084 |
| test:s3-h14 | lex-5500359 | lex-4812424, lex-7387486 |

The authoritative source for this queue is the [gold-integrity audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/gold_integrity_audit.md>). No gold label should be changed after viewing a system outcome. The prepared 30-case packet is deliberately blinded to gold, expected status, reference answer, and model answer. [Blinded review packet](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/reports/golden-audit-packet-2026-11-27.csv>)

## 6. What deterministic citation F1 proves, and does not prove

**Measured fact.** Strict gold-provision citation F1 with status gating measures two things together: whether the system selected the expected status, and, if it did, whether its citation-ID set overlaps the annotated citation-ID set. It rewards exact no-citation behavior for annotated stop items and forces score zero on any status mismatch.

It therefore supports claims about deterministic recovery of this annotation set and citation-set restraint. It does **not** establish legal correctness, textual faithfulness, completeness, currency, applicability to facts, correct citation placement, acceptable alternative authority, calibrated status confidence, latency, or cost.

**Measured fact.** Ragas parity is useful but limited. R105 used Ragas ID-based precision and recall over the same IDs and found zero item-level arithmetic mismatches. That validates scorer arithmetic, normalization, and set handling. It does not independently validate the gold labels, legal support, answer text, status gating, or equivalence rules. [Evaluation audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/evaluation_audit.md>)

**Proposal.** Use Ragas once per scorer version as a parity test and publish it as an appendix or continuous offline guard, not as a second headline benchmark.

**Proposal.** Do not use faithfulness, correctness, or an LLM judge as the primary score. A model judge is useful only as a clearly labelled exploratory diagnostic after calibration against blinded human legal decisions. The appropriate primary legal-quality check is a blinded, stratified human customs-law review of citation-to-claim pairs, reporting adjudicated validity and reviewer agreement. This is needed because allowed IDs do not demonstrate entailment.

## 7. Minimal target production design

**Proposal.** After one candidate passes the required confirmation, use the simplest measured design:

1. Preserve the current point-level ingestion and PostgreSQL storage.
2. Use one explicit, validated embedding profile: Gemini embedding-2 and its matching stored column.
3. Rewrite the question, then use the measured HyDE vector mixture.
4. Preserve PostgreSQL hybrid FTS plus vector RRF at the measured 1:3, k60 setting.
5. Allocate the fixed top 12 without cross-encoder, LLM reranker, generic expansion, gap search, act quotas, or wider default context.
6. Use the tuned Flash Decide and generation prompts only if the full confirmation supports them.
7. Keep code-enforced ID restriction and citation-ID verification. Name it accurately: it is an allowed-evidence verifier, not semantic verification.
8. Remove the 0.45 cosine `not_found` gate on the embedding-2 profile. Use empty retrieval as deterministic `not_found`, and use Decide’s constrained selection for the remaining routing decision.
9. Add only safeguards: startup model/column provenance validation, configured timeouts and visible failures, canonical source URLs, and an API contract test.

This avoids higher-cost models, new databases, graph infrastructure, a generic reranker, and components dropped by local experiments. It also avoids claiming `as_of_date` support until legal-effective-date retrieval is genuinely implemented and tested.

## 8. Strict next-step plan

### Free work, no model calls

1. **Complete the blinded human customs-law review before changing gold or optimizing another stage.** Resolve P0, repair the two provenance gaps, and work the P1 and P2 queue. Record decisions before exposing outcomes.
2. **Pre-register and run saved-artifact analysis.** On accepted gold only, partition multi-act losses into absent from top 30, first found at ranks 13 to 30, shown but rejected by Decide, selected but uncited, and label disagreement. Report group-clustered intervals.
3. **Add reporting, not new modeling.** Produce status macro-F1, the 3 by 3 status confusion matrix, false-answer and false-stop rates, all-required-act coverage, macro act recall, and latency percentiles from saved timing data where possible.
4. **Run replay and trace checks after any later simplification.** No test-split access, tuning, or reporting.

### Paid work, only after an announced estimate and explicit approval

1. **Candidate confirmation: HyDE mixture versus baseline end to end on validation.** This is the necessary promotion test for the Gemini path. The measured estimate already recorded is about **$0.50**. It must be one candidate, one baseline, one primary endpoint, with full run configuration archived.

   **Keep rule:** Promote only if the pre-registered overall macro strict gold-provision citation F1 difference has a positive paired group-clustered 95% interval, with no material regression in status quality or citation precision. Report this as repeated validation because val has already been inspected, not as a fresh confirmatory test.

2. **Only if the audited trace still shows Decide loss as meaningful: Decide exclude mode end to end on dev.** Its fixed-context screen selected +0.046 gold provisions per item, with CI +0.00003 to +0.092, but it also added non-gold selections. The already measured estimate is about **$1.34 Google**.

   **Keep rule:** Keep only if overall strict F1 has a positive paired 95% interval, wrong status does not materially increase, citation precision and multi-act results do not regress, and non-gold citations stay within the stated bound.

3. **Do not stack changes.** If the first paid result fails its rule, delete or retain it only in evaluation records and move to the next causal hypothesis. Do not retry dropped components without a materially changed hypothesis.

**Inference.** The order matters. Gold uncertainty could alter the apparent size and location of every loss. Completing legal review first produces more credible evidence than spending on a broader retrieval experiment.

## 9. Publication-quality evidence checklist

Before publishing an article, include all of the following:

- A dated system diagram that distinguishes deployed default from evaluated candidate. Mark the historical diagram as historical: cross-encoder is dropped in the Gemini candidate, the 0.45 gate is invalid on embedding-2, Decide is evidence selection, and verification checks allowed IDs rather than semantic entailment.
- Corpus snapshot, source coverage, chunking rules, embedding-input recipe, model IDs, vector-column provenance, and document-status policy.
- Exact production or experimental configuration, prompts and hashes, retrieval depth, top-12 allocation rule, cache policy, hardware or service dependencies, timeouts, and fallback behavior.
- Dataset provenance that correctly states: generator, judge, and attorney-role reviewer were Claude sub-agents; there was no human attorney review at the time of this audit.
- Dataset integrity table: item and group counts, split discipline, checksum, duplicate checks, source-resolution results, source-status results, provenance exceptions, inferred chunks, and the resolved attorney queue.
- A pre-specified primary endpoint named exactly: macro strict gold-provision citation F1 with status gating. Do not call it legal-answer F1.
- Separate tables for status macro-F1 and confusion matrix; answerable, correct-status citation P/R/F1; stage-level provision and act coverage; all-required-act coverage; non-gold context; latency; tokens; and cost.
- Paired, group-clustered differences with item count, group count, interval method, and all arms considered in each decision round. Describe current dev work as exploratory and val as repeated validation.
- A clear split between fixed-context experiments and live-search end-to-end experiments.
- Ragas only as a deterministic arithmetic-parity check. Do not present it as independent legal validation.
- A blinded, stratified human legal citation-to-claim audit with adjudication protocol, reviewer agreement, and handling of `same`, `extra-valid`, `partial`, and `no` alternative citations.
- Negative results: cross-encoder, LLM reranker, larger context, act quotas, generic expansion, alternate hybrid settings, and failed HyDE forms. These explain why the production design is small.
- A disclosure that `as_of_date` and legal-status filtering are not yet implemented in runtime retrieval, if still true at publication.

## Final assessment

**Measured fact.** The project has a coherent, defensible deterministic retrieval-and-citation evaluation core and a useful causal loss trace. The strongest observed problem is top-12 evidence allocation for multi-act questions, followed by Decide selection, then generation’s citation use. Gemini embedding-2 plus HyDE mixture is the strongest candidate route, and the original cross-encoder-heavy description is now historical rather than a recommendation.

**Inference.** The most serious validity limit is not missing infrastructure. It is the absence of human legal review of model-produced gold and of a completed end-to-end validation confirmation for the candidate production profile.

**Proposal.** Finish the blinded human legal audit, perform the free saved-trace analysis, then run exactly one approved, pre-registered HyDE end-to-end validation comparison. Promote Gemini only if that run passes its hard rule. Until then, describe it accurately as the candidate path.

## Primary evidence

- [Architecture audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/architecture_audit.md>)
- [Evaluation audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/evaluation_audit.md>)
- [Bottleneck audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/bottleneck_audit.md>)
- [Gold-integrity audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full RAG system audit/gold_integrity_audit.md>)
- [Multi-act bottleneck report](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/reports/Multi act RAG bottlenecks.md>)
- [Research record](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/docs/RAG_RESEARCH.md>)
- [Gemini handoff](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/HANDOFF-2026-11-25-gemini.md>)
- [Historical architecture report](</private/tmp/customs-rag-architecture-26-nov.md>)
