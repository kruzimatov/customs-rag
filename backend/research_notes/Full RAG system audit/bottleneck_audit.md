# Full RAG system bottleneck audit

**Scope and cutoff.** Read-only reconstruction, 27 Nov 2026. This audit uses the experiment log through R110, the Gemini handoff, the multi-act report, the 26 Nov architecture report, and the saved-run stage trace. It does not read the frozen test split or make model calls. A number is tied to its source round or saved artifact.

## Executive diagnosis

The active causal bottleneck is incomplete evidence coverage at the **top-12 allocation** boundary, concentrated in multi-act questions. The second active bottleneck is **Decide selection** among evidence already shown. Generation loses less evidence than either, but is not lossless. The current evidence does not support treating reranking, generic cross-act expansion, larger fixed context, or not-found detection as the next default fix.

On the current best end-to-end dev comparison, R104 HyDE plus Gemini embedding-2 and tuned Flash, 125 gold provisions were not shown, 55 were shown but not selected, and 22 were selected but not cited. Of the same counts, multi-act items contributed 106, 33, and 17; single-act items contributed 19, 22, and 5. These are sequential stage-loss counts, not mutually exclusive root causes. Source: R110 and `reports/bottleneck-stage-diagnostic-2026-11-27.csv`.

The causal chain is therefore:

```text
question and rewrite
  -> hybrid search and top-12 evidence allocation: largest active loss
  -> Decide selection: second active loss
  -> answer citation use: smaller active loss
  -> status policy: F mostly fixed on dev and val; G remains unresolved
  -> measured score: conditional on uncertain gold labels
```

## What changed the diagnosis

| Historical statement | Current reconciliation | Evidence |
|---|---|---|
| Retrieval was broadly weak, with OpenAI vectors and a cross-encoder doing the important work. | Outdated. Gemini embedding-2 without the cross-encoder had pooled dev and val search-only gold@12 of 0.763, versus 0.574 for OpenAI without reranking and 0.726 for the prior OpenAI plus cross-encoder setup. Adding the cross-encoder to embedding-2 changed gold@12 by -0.004, 95% CI -0.039 to +0.031. | R80, handoff table; architecture report, “Gemini experiments”. |
| The missing multi-act provision is usually absent from the ranked list, so only another query can find it. | Corrected. On the 74 multi-act dev rewrite-search cases, 39 of 40 missing gold acts had a provision in the ranked list: 21 first appeared at ranks 13 to 30, 18 at ranks 31 to 250, and one was absent. The live loss is often allocation below top 12, not act recognition failure. | R86. |
| Search is the only important loss because it shows 75.5% of val gold and Flash cites 90.6% of what it sees. | Directionally true but incomplete and cohort-specific. This fixed-context val measure shows search loses about 2.5 times the answer step. The more granular current end-to-end dev trace also identifies substantial Decide loss, 55 shown-but-not-selected, before the 22 selected-but-not-cited. | Handoff section 3; R110. |
| Decide is the ceiling because gpt-4.1 selected only 42% of added companion provisions in the old stacked-context screen. | No longer a general conclusion. That result was for gpt-4.1 and an older context distribution. Tuned Flash selected 11 of 16 added rank-13-to-15 gold provisions, 69%, in R92. However, it displaced 3 of 39 prior gold selections, a real distraction effect on rerun. Decide remains live, but not proven to be the global ceiling. | Architecture report, R71 discussion; R92. |
| Increasing context is the next answer. | Disproved as a default. The 15-provision Flash screen had a net +8 picked gold across 36 screened items, but failed its pre-set retention rule because 3 of 39 gold picks disappeared. Top-12 stays the default until an end-to-end F1 result says otherwise. | R92. |
| Status error is a major production loss. | Historically true for gpt-4.1 and untuned Flash, not for F. Tuned Flash got not-found correct on 23/23 dev and 10/10 val examples; R108 found it answered zero not-found items in either R104 dev arm. Clarification, G, remains weak: 11/18 dev in the handoff. | Handoff sections 5 and book update; R108. |

## Causal loss map

### 1. Search and top-12 allocation: largest active bottleneck

Embedding-2 materially moved search quality. On pooled dev and val, search-only gold@12 was 0.763 for embedding-2, 0.727 for Gemini embedding-001, and 0.574 for OpenAI without reranking. Source: R80.

The remaining loss is not uniform. Before HyDE, on the rewrite-search dev cohort, gold share was 0.639 for multi-act versus 0.906 for single-act at 12; at 30 it was 0.778 versus 0.949. Source: R86. This is direct evidence that companion evidence frequently exists beyond the evidence budget.

HyDE mixture is the one replicated retrieval change that earns a place in the current diagnosis. It improved dev gold@12 from 0.794 to 0.823, +0.029 with 95% CI +0.003 to +0.055, and val from 0.714 to 0.756, +0.042 with 95% CI +0.014 to +0.071. Multi-act gain was +0.048 on dev and +0.085 on val. HyDE alone failed. Source: R98. In R104, its end-to-end effect was inconclusive overall, 0.685 to 0.701, +0.015 with 95% CI -0.018 to +0.049, but positive for the 74 multi-act items, 0.516 to 0.567, +0.051 with 95% CI +0.004 to +0.099. Source: R104.

This makes the active search hypothesis narrow: improve the chance that a missing companion provision crosses the top-12 boundary without displacing a more useful provision. It does not justify generic retrieval redesign.

### 2. Decide selection: active, provisionally improvable

R110 counted 55 shown gold provisions that Decide did not select in the R104 HyDE run. This is smaller than the 125 not shown, but substantial and causal because selection precedes citation. Source: R110.

The exclude-mode Decide screen is promising but not yet a system improvement. On the same 217-item fixed context, it changed gold picked from 283 to 293, +0.046 per item, 95% CI +0.00003 to +0.092; non-gold picks rose by 0.36 per item, within the pre-set +0.5 limit, and wrong statuses fell from 31 to 27. Source: R109. It passed a screen only. No end-to-end citation F1 run has tested whether extra retained non-gold evidence harms final precision.

### 3. Generation citation behaviour: real but smaller

R110 counted 22 gold provisions selected by Decide but not cited by the final answer in the R104 HyDE run. The fixed-context val result gives the complementary aggregate: tuned Flash cited 90.6% of shown gold and 13.2% of citations were non-gold, across 52 answerable items. Source: handoff section 3. These measures differ in denominator and cohort, so they must not be combined into one rate.

The evidence rejects the simple explanation that citations are mainly off-by-one neighbours: only 2 of 100 dev and 1 of 20 val wrong extra citations were a same-part ±1 provision paired with a missed gold, and none had that gold shown. Source: R94. Generation should be investigated only after the larger upstream loss is partitioned on audited gold.

### 4. Status policy: F is not the present performance target; G is

The old gpt-4.1 loss ladder, including val wrong-status loss of 0.058 and dev loss of 0.161, describes an earlier production setup, not the embedding-2 plus tuned-Flash system. Source: architecture report section 1.2.

For the current tuned-Flash track, not-found appears contained on available dev and val: 23/23 dev and 10/10 val correct, and the literal-stem gate would have rejected 63/150 correct answered rows while fixing no R104 not-found answers. Source: handoff and R108. The 0.45 similarity gate likewise fires on none of 217 embedding-2 dev cases and does not separate statuses. Source: R107. Both are closed as next-step candidates.

Clarification remains an independent policy problem. The handoff records 11/18 correct on dev and warns that any ask-back change must measure over-asking on answerable questions. Source: handoff section 5. Do not use its unresolved status to explain top-12 citation loss.

### 5. Gold uncertainty: a validity limit, not a pipeline stage

The 400-question gold set was model-written and model-reviewed, not customs-expert validated. R105’s zero mismatches between `eval.score` and Ragas verify the scoring arithmetic only because both read the same labels. Source: R105; architecture report, “Gold set risk”. This uncertainty affects absolute F1 and any diagnosis that calls a provision “missing”, while within-run comparisons remain more robust because arms share the labels.

R110 produced a blinded expert packet of 30 cases, 15 dev and 15 val. It hides original gold IDs, expected status, reference answer, and model answer. No gold change is valid until an expert records a decision before outcomes are viewed. Source: R110 and `eval/gold_audit.py`.

## How the project knows that a multi-act gold provision was not shown

For a saved run, it does not infer absence from prose. It performs an ID-level comparison:

1. The golden item contains its provision IDs in `item.gold`.
2. The run contains the actual evidence provision IDs passed to the model in `item.retrieved`.
3. `eval/gold_audit.py` removes any `#` suffix from retrieved, selected, and cited IDs, then computes `gold - shown`, where `shown = set(canonical retrieved IDs)`.
4. A provision in that difference is counted as `gold_not_shown`; a gold ID in shown but not in `selected` is `shown_not_selected`; a gold ID in selected but not in final citations is `selected_not_cited`.

Source: `eval/gold_audit.py`, `diagnostic_rows`, lines 68-80; R110. The R104 HyDE trace has 217 rows, including 176 with citation gold. It records 125 top-12 gold provisions not shown; 106 belong to the 74 multi-act items. Source: R110 and `reports/bottleneck-stage-diagnostic-2026-11-27.csv`.

Limitations are important:

- “Not shown” means not in the recorded top 12 for that particular saved pipeline and rewrite. It does not mean absent from the corpus, top 30, or all retrievable results.
- It assumes the gold ID is legally necessary and the exact ID is the only acceptable support. The diagnostic does not apply the separate acceptable-alternative mapping when it counts stage loss.
- Multi-act is inferred from more than one act prefix in the gold IDs. A wrong or incomplete gold set can misclassify a case and inflate or reduce stage losses.
- The trace proves what the system gave the model, not whether an expert would accept an alternative cited provision or answer.
- Saved multi-turn handling is a special limitation: R104 used the last-turn search context, while 27 last turns without a saved rewrite ran on their own text in both arms. Source: R104.

## Disproved or superseded re-runs to exclude

Do not repeat these as standalone next steps on the same embedding-2, rewritten-question, top-12 setting unless the intervention changes materially:

- Cross-encoder reranking or LLM reranking: no measurable gain after embedding-2, R80 and R81.
- Hybrid weight retuning, equal keyword weighting, BM25 substitution, or relative-score fusion: none improved top 12; equal weights were significantly worse, R84, R88, R100.
- Act quotas, additive question splitting, max fusion of saved sub-questions, code slots, Uzbek-title remediation: failed keep rules or did not address multi-act loss, R83 to R86, R91, R94.
- Neighbour expansion, sibling merge, section mean vectors, and generic act-graph expansion: no advantage over the same number of next-ranked provisions, R89, R95 to R97.
- Old saved gap queries: their apparent benefit came largely from the weaker OpenAI setup, R93. The fresh gap judge remains only a weak candidate, not a confirmed fix, because its CI crosses zero, R99.
- A fixed move from 12 to 15 displayed provisions: failed the retention rule, R92.
- Similarity and literal not-found gates: no current F loss to fix and high false-refusal risk, R107 and R108.
- HyDE-only and separate-search RRF HyDE: failed. Keep only the validated vector mixture, R98 and R106.

## Ranked next-step plan

1. **Complete the existing blinded expert audit before changing the pipeline.** This is the highest-value and lowest-cost action. Have a customs-law expert fill `reports/golden-audit-packet-2026-11-27.csv` without seeing outcomes, then compare decisions with the hidden labels. It directly bounds the largest uncertainty in every loss count. No API calls, no prompt changes, no test data. Source: R110.

2. **Run a free, pre-registered analysis of saved artifacts after the audit.** Partition each audited multi-act loss into: gold absent from top 30, first available at ranks 13 to 30, shown but rejected by Decide, selected but uncited, and label disagreement. Report counts and clustered intervals by gold `group`. This turns the current descriptive loss map into a causal choice between allocation and selection. The necessary saved runs and rank evidence already exist. Source baseline: R86, R104, R110.

3. **Only if step 2 confirms a meaningful shown-but-not-selected bucket on accepted gold, run the already-screened Decide exclude mode end-to-end on dev.** It is the narrowest paid test of a live causal hypothesis. Budget estimate is about $1.34 Google, requires explicit approval, and must compare against saved R104 arm B on citation F1, precision, status, and non-gold citations. Do not promote it from the fixed-context screen alone. Source: R109.

4. **Only if top-12 allocation remains dominant after the audit, confirm HyDE mixture end-to-end on val before any app change.** Search benefit is already replicated on val; overall end-to-end F1 is not. The logged estimate is about $0.50 and needs approval. Keep the comparison limited to HyDE mixture versus baseline, not a new stack of retrieval changes. Source: R98 and R104.

5. **Treat clarification as a separate later workstream.** Its likely solution is a trained ask-back classifier with hard negatives, not another retrieval or not-found heuristic. First define a status metric that penalises over-asking on answerable cases. Source: R90 and handoff section 5.

The plan intentionally excludes the disproved re-runs above. It first resolves whether the measured loss is real legal loss, then uses the smallest experiment that can distinguish evidence allocation from evidence selection.
