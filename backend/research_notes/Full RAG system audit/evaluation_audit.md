# Evaluation and metric audit

Date: 27 November 2026

Scope: read-only audit of `eval/`, `docs/RAG_RESEARCH.md`, saved dev and val run metadata, and current reports. No test JSONL was opened or run. No API calls were made.

## Executive conclusion

The project has a credible deterministic core: provision-ID set scoring, typed saved traces, group-aware pairing, and a useful stage-loss decomposition. This is a strong basis for research reporting. It does not yet support a broad claim that the system gives legally correct, complete, or well-calibrated answers. It measures whether the final response selected the annotated provisions and selected the expected route.

The present headline, `strict F1`, combines two distinct questions:

1. Did the system choose the expected status?
2. If so, did its set of cited provisions overlap the annotated set?

That combined outcome is useful as a product-level utility, but it must be reported next to, never instead of, status quality and answerable-only citation quality. The current R104 result illustrates why: HyDE improves retrieval and multi-act performance, but the all-item paired F1 interval crosses zero. It is therefore correctly not a keep under the stated primary rule. See R104, `docs/RAG_RESEARCH.md:2122-2129`.

## What deterministic citation precision, recall, and F1 mean

For one item, let `G` be the unique annotated citation IDs and `C` be the unique final cited IDs. Piece suffixes such as `#3` are removed first. The code is in `eval/score.py:197-204`; run construction deduplicates citations in `eval/score.py:101-118`.

- Precision is `|C intersect G| / |C|`. It asks: of the provisions cited, how many are in the annotated support set?
- Recall is `|C intersect G| / |G|`. It asks: of the annotated support provisions, how many were cited?
- F1 is the harmonic mean of those two per-item values. The report macro-averages those item-level values, rather than pooling all citations across the corpus, in `eval/score.py:224-246`.

The special cases are material:

- No expected citations and no output citations receives precision, recall, and F1 of 1.0.
- No expected citations with an output citation receives 0.0 because precision is zero.
- Any status mismatch forces citation precision, recall, and F1 to 0.0, even if the cited set overlaps the gold. See `eval/score.py:216-221`.
- Retrieval recall is separate: `|G intersect retrieved| / |G|` for items with citation gold. It is not rank-sensitive, and the report calls it `retr@8` even though saved runs may have different trace conditions.

This is a deterministic measure of annotation-set recovery and citation-set restraint. It does **not** determine whether:

- the prose is legally correct, materially complete, internally consistent, current as of a particular date, or useful;
- each citation actually entails the sentence next to it;
- a correct alternative legal provision omitted from the gold should receive credit;
- all needed acts are represented, rather than several provisions from one act;
- citation placement is right, or a citation supports the particular claim it follows;
- a well-founded clarification question is better than the gold status;
- a status probability is calibrated; or
- latency, token use, and cost are acceptable in deployment.

The score is therefore best named **strict gold-provision citation F1 with status gating**, not legal-answer F1.

## Scoring implementation audit

### Strengths

- Every run row has a typed schema with status, cited IDs, retrieved IDs, route, candidate pool, selected provisions, and elapsed seconds: `eval/models.py:118-134`.
- The scorer normalizes long-provision piece IDs, operates on sets, avoids duplicate-credit inflation, and has offline assertions for core edge cases: `eval/score.py:197-204`, `249-269`.
- Re-scoring a saved run against current gold is supported deliberately through `--golden`, avoiding stale embedded labels: `eval/score.py:231-237`.
- Stage traces distinguish pool, shown top context, Decide-selected, and final-cited recall, with non-gold context load and multi-act breakdown: `eval/stages.py:16-83`. This directly supports R110's useful causal diagnosis rather than guessing from end-to-end F1 alone. See `docs/RAG_RESEARCH.md:2158-2162`.
- The gold item model enforces the expected status by item type and requires citations for answerable types: `eval/models.py:20-50`. The golden workflow has an LLM judge plus recorded human reviewer decisions and provenance: `eval/models.py:55-89`, `eval/golden_tools.py:260-272`.

### Important limitations and reporting fixes

1. **The all-item F1 is a joint utility, not a pure citation metric.** F and G items with the correct no-citation status each score 1.0; a wrong status makes an otherwise perfect cited answer score 0.0. Always report it, but label it as joint status-and-citation utility. Alongside it, report citation P/R/F1 only for gold-citation items with the correct `answered` status, plus a separately status-gated version if product utility needs it. R105 already uses the answerable, right-status subset for its Ragas comparison, showing this distinction exists in practice: `eval/ragas_check.py:42-56`.

2. **The headline is macro over items.** That is reasonable because a multi-provision question should not dominate solely by having more IDs. It should be named `macro item F1`. Add a citation-micro P/R/F1 appendix as a descriptive sensitivity analysis, not a replacement, because it answers a different question.

3. **No answer-text correctness measure exists.** Do not fill this gap with an LLM judge as the primary score. Use a blinded human legal review of a stratified sample instead. R110's packet is a sound foundation because it hides gold, expected status, reference answer, and model answer from the reviewer: `eval/gold_audit.py:1-8, 146-160`; `docs/RAG_RESEARCH.md:2158-2162`.

4. **The reported `retr@8` is provision recall, not a retrieval ranking measure.** It misses rank position and does not say whether every required act was reached. Stage recall is more useful than a single retrieval number, but should be labelled `macro gold-provision recall at stage`, not just recall.

5. **Fixed-context end-to-end arms isolate downstream behavior, not full-system deployment behavior.** `FixedContext` intentionally reuses saved provisions and may fall back to live search on a missing question: `eval/score.py:132-148`. This is right for causal A/B isolation, but a paper must separately label fixed-context and live-search results. R104 did this thoughtfully by holding rewrites fixed and counting 27 missing saved rewrites, but it is still not a complete production-system evaluation: `eval/e2_run.py:1-38`, `docs/RAG_RESEARCH.md:2122-2129`.

## Equivalence handling and citation-validity audit

An `Equivalent` record labels a non-gold cited provision as `same`, `extra-valid`, `partial`, or `no`: `eval/models.py:92-98`.

- `same` is treated as precision-valid and as a substitute for its mapped gold provision in recall.
- `extra-valid` is precision-valid but does not fill a missing gold provision.
- `partial` and `no` receive no credit.

This is conceptually sound. It distinguishes an alternative provision that expresses the same required support from a further valid support provision. The implementation is clear in `eval/score.py:207-213` and the scoring function in `197-204`.

However, the `valid` line is a **post-hoc, reviewed sensitivity score**, not a primary comparable metric:

- Equivalent labels appear to exist for dev and test, but this audit found no `equivalents-val.jsonl`. A dev adjusted score cannot be compared directly to an unadjusted val result.
- Equivalence is only available for observed non-gold citations, so it cannot repair incomplete gold that the model did not cite.
- The report does not give a count, sampling frame, reviewer agreement, or clustered interval for the adjusted line.
- The label `same` is used by `cite_judge.py` as `REDUNDANT` for sentence-level review while the scorer permits it to fulfill a gold citation. This can be consistent, but the report needs to state that it means "legally equivalent support, potentially redundant in the answer", not merely "same".

Required reporting change: publish strict scores as primary; publish equivalence-adjusted P/R/F1 only as a separately named sensitivity analysis, with the number of reviewed citations, label distribution, reviewer protocol, coverage of each split, and a clustered interval. Extend equivalent review to the held-out validation items before using it for a validation comparison, without changing labels after viewing a candidate's outcome.

The project already has a good complementary citation-validity path. `eval/cite_judge.py` can compare sentence-aware judge labels with hand labels and show the effect of filtering citations, but it is an LLM-based diagnostic and must not replace deterministic primary scoring: `eval/cite_judge.py:115-148`. A stronger inexpensive audit is a double-human, blinded sample of citation-to-claim pairs, stratified by gold, `same`, `extra-valid`, `partial`, and `no`, reporting adjudicated validity and inter-reviewer agreement.

## Ragas cross-check

R105 is correctly modest. `eval/ragas_check.py` uses Ragas private ID-based precision and recall metrics over the same provision IDs, no LLM calls, on answerable rows whose status is already right: `eval/ragas_check.py:1-8, 42-56`. R105 found zero arithmetic mismatches and reported 0.771 versus 0.776 citation F1 for the two R104 arms, with shown-context recall 0.835 versus 0.860: `docs/RAG_RESEARCH.md:2131-2132`.

What it adds:

- an independent implementation of the set-overlap arithmetic;
- a useful guard against normalization, duplicate, or harmonic-mean errors; and
- an independent shown-context P/R calculation.

What it does not add:

- independent gold labels;
- answer faithfulness, legal validity, relevance, completeness, or status correctness;
- validation of the bespoke status gating or equivalence mapping; and
- a reason to report two nearly identical citation-F1 numbers as separate achievements.

Use Ragas once per scorer version as a parity test, archive the zero-mismatch result, and keep it in an appendix or continuous offline check. Do not use LLM-based Ragas metrics as the headline. If an LLM judge is ever used, reserve it for a clearly labelled exploratory diagnostic and compare it to blinded expert decisions on a pre-specified sample.

## Status scoring audit

Current status reporting is exact accuracy and a directional count of errors. `eval/stages.py:47-60, 81-83` provides useful error direction, and the type-to-status invariant is explicit in `eval/models.py:13-50`. This is good, but accuracy is dominated by `answered` and conceals rare-class failure. The current val saved run, for example, has only three G items, so its G result is descriptive, not stable.

Add, for every run:

- a 3 by 3 confusion matrix for `answered`, `not_found`, and `clarification_needed`;
- per-class precision, recall, and F1;
- unweighted status macro-F1 as the primary status statistic, plus accuracy as a secondary operational statistic;
- the false-answer rate on expected `not_found` or clarification items, and the false-stop rate on expected answerable items;
- paired differences and group-clustered intervals for status macro-F1 and for the two false-route rates when comparing arms.

Do not infer that types themselves are sufficient independent evidence of status quality. Status is deterministically constrained by type in the data model, so the gold construction and blinded legal review matter as much as the classifier score.

## Split discipline and dev-to-val workflow

The split mechanics are thoughtful. Groups, which share a seed, remain together; groups already used for experiments go to dev; and after creation new final items are added only to dev while val and test remain unchanged: `eval/golden_tools.py:335-357`. `split()` hashes the frozen test file before extending dev: `eval/golden_tools.py:360 onward`. This audit did not read or run the test split.

The policy is nonetheless weaker in use than in code:

- R55 calls val confirmation, R78 explicitly calls val a screen, R79 uses the same val set again, and R98 validates again. See `docs/RAG_RESEARCH.md:1537-1550, 1927-1969, 2084-2091`.
- R104 says the next step is another val end-to-end run after the dev result, so val is being repeatedly inspected while design decisions remain open: `docs/RAG_RESEARCH.md:2122-2129`.
- Consequently, val no longer provides a single untouched confirmatory estimate for the whole research program. It remains useful evidence, but claims should call it repeated validation, not final confirmation.

Conservative workflow from now:

1. Dev is the only tuning surface. Pre-register one primary metric, the exact baseline, one candidate, and a keep rule before each paid run.
2. Require a free stage-recall result first. Current `eval/stages.py` and `eval/act_split.py` support this well.
3. Once a candidate is frozen, run it once on the already-reused val set and report the result as repeated validation.
4. For a publication-quality confirmatory claim, create a newly adjudicated, group-disjoint confirmation set or conduct a blinded external expert audit. Do not use or tune the frozen test split for this purpose.
5. Archive every tried arm, rejected arm, run configuration, prompt hash, corpus snapshot, model identifier, cache policy, cost, and exact row IDs. Report the selection history, not only the winner.

## Clustered paired intervals and multiple comparisons

The central idea is right: items in the same golden group share a seed, so independent-item errors are inappropriate. `eval/stats.py:28-40` computes a group-sum cluster standard error, and paired comparisons take within-item differences before clustering. This is materially better than unpaired item-level intervals. R104 appropriately used a paired group-clustered comparison, and R98 used dev then val search confirmation: `docs/RAG_RESEARCH.md:2084-2091, 2122-2129`.

The implementation needs more conservative inferential language:

- It uses the normal 1.96 multiplier for every stratum (`eval/stats.py:10, 19-35`), including small subgroup analyses. Use a cluster-degree-of-freedom t critical value, at minimum `t_(G-1)`, with a documented finite-cluster correction. For the smallest strata, prefer a cluster bootstrap or a group-level paired permutation/sign-flip interval.
- The estimator is a simple CR0-style group-sum calculation without a stated small-sample correction. State the formula and correction in the report, then verify it against a trusted cluster-robust implementation on synthetic grouped data.
- Numerous grids, thresholds, prompt variants, and subgroup analyses were tried. Pre-specified local keep rules reduce risk, but they do not erase family-wise false-positive risk across the research log. R72, R84, R89, R95, and R100 are examples of multi-arm screens. Treat all dev p-values and intervals as exploratory.
- The practice of reporting "both dev halves positive" is a useful robustness screen, but the halves were repeatedly inspected and are not a replacement for a separate confirmation sample.
- Do not pool dev and val after val has been used for model or prompt selection. R55's pooled result is descriptive, not clean confirmation: `docs/RAG_RESEARCH.md:1537-1549`.

For the main table, report estimate, paired difference, cluster count, interval method, and all-item count. Do not claim a candidate wins solely because one post-hoc subgroup has an interval above zero while the pre-specified overall endpoint does not. R104 was right to reject the overall result despite the multi-act subgroup gain.

## Missing complementary measures, all feasible without expensive LLM judges

| Measure | Why it is needed | Minimal deterministic definition | Current position |
|---|---|---|---|
| Stage provision recall | Localizes loss to retrieval, selection, or generation | Macro `|gold intersect stage IDs| / |gold|` at pool, shown, selected, cited | Implemented well in `eval/stages.py`; make it a standard table. |
| All-required-act coverage | Provision recall can look adequate while a multi-act answer omits a whole governing act | Per item `1` only if every distinct gold act appears in the stage IDs. Also report macro act recall. | Act recall exists in `eval/act_split.py:25-50`; the all-required-act indicator is missing. |
| Status macro-F1 | Accuracy hides rare not-found and clarification failures | Three-class macro-F1 plus matrix and false-stop/false-answer rates | Missing. |
| Citation validity audit | ID overlap does not prove local textual entailment | Blinded human sample: fraction of cited provisions that support the attached claim, with confidence interval and agreement | Infrastructure exists in `eval/cite_judge.py` and R110 packet, but human audit is incomplete. |
| Latency and cost | Utility requires an operational budget | Median, p90, p95 wall time and tokens/cost per request, separated into retrieval, rerank, Decide, answer; include cache-hit rate | `seconds` is saved (`eval/models.py:118-134`) and run cost is printed (`eval/score.py:151-174`), but no percentile report or per-stage timing exists. |
| Calibration | A status score must mean something if it drives an abstain/clarify gate | Reliability table, Brier score and ECE for probability of each route or at least answerable versus stop, plus selective-risk curve | `eval/decide_confidence.py` has AUC and threshold counts, not calibration. It also collapses non-`sufficient` outputs to certainty of doubt: `eval/decide_confidence.py:54-56, 123-135`. |

For calibration, do not call the first-token probability a calibrated probability. It is a token likelihood conditional on the generated JSON prefix, not necessarily a probability of the semantic status. If model logprobs are available, persist the full status distribution and assess it on a locked calibration subset. Otherwise use deterministic risk scores only as rankings, report AUC and coverage-risk curves, and do not make probability claims.

## Current evidence and reports

The following values were reproduced from saved dev and val records only, using the project scorer and stage reporter. They are audit evidence, not a new experiment.

- R104 baseline, `eval/score-dev-e2-flash.jsonl`: all-item strict F1 0.685, status 0.84, strict P/R 0.73/0.69. With dev equivalence labels, F1 0.70.
- R104 HyDE, `eval/runs/score-dev-e2-hyde-flash.jsonl`: all-item strict F1 0.701, status 0.86, strict P/R 0.74/0.71. With dev equivalence labels, F1 0.72.
- The paired strict-F1 difference is +0.015, 95% CI -0.018 to +0.049, 217 items and 122 groups. HyDE top-context provision recall is 0.823, selected recall 0.718, and cited recall 0.681 on 176 citation-gold dev items. The top-context gain versus baseline is +0.029, CI +0.003 to +0.055. These match R104 and R105: `docs/RAG_RESEARCH.md:2122-2132`.
- The saved current val Flash-tuned fixed-context run, `eval/runs/score-val-fixed12-flash-tuned.jsonl`, has all-item strict F1 0.737, status 0.92, P/R 0.82/0.72, but it is an earlier fixed-context model comparison rather than a direct validation of R104 HyDE. It must not be presented as R104 confirmation.
- The R110 audit artifacts are valuable but not performance scores: `reports/bottleneck-stage-diagnostic-2026-11-27.csv` is a saved-run loss trace and `reports/golden-audit-packet-2026-11-27.csv` is a proposal for blinded expert adjudication. Do not alter gold from it after looking at candidate results. See R110, `docs/RAG_RESEARCH.md:2158-2162`.

## Conservative publication-quality reporting plan

### Primary claim and table

Use one pre-specified primary endpoint:

> Macro strict gold-provision citation F1 with status gating, evaluated on every item.

For each arm report `n items`, `n groups`, estimate, paired difference to the locked baseline, 95% cluster-aware interval, and exact run configuration. State that this is a joint status-and-gold-citation utility, not legal correctness.

### Required companion table

Report these outcomes separately, all with the same group-aware interval method where a comparison is made:

1. Status: 3-class macro-F1, accuracy, confusion matrix, false-answer rate for stop items, false-stop rate for answerable items.
2. Citation on answerable items with correct status: macro provision P/R/F1, plus strict and equivalence-adjusted sensitivity analyses separately.
3. Retrieval and graph stages: provision recall at pool, shown, selected, cited; all-required-act coverage at each stage; macro act recall; non-gold context count.
4. Operations: p50/p90/p95 latency, token input/output, cost per request, and cache policy. Disclose when a fixed-context run is used.
5. Legal validity: blinded, stratified expert citation-to-claim audit with protocol, sample size, agreement, and adjudicated validity rate. Report it as an audit, not a replacement score.

### Interpretation rules

- Pre-specify one candidate and one primary endpoint on dev before a paid run.
- Treat all current dev and repeatedly used-val analyses as exploratory or repeated validation.
- Reserve claims of confirmation for a new group-disjoint, frozen expert-reviewed set. Keep the existing frozen test split entirely untouched and unreported in new tuning work.
- Publish all arms considered in a decision round, including failed variants, to make multiple-comparison exposure visible.
- Keep Ragas as a scorer-parity check, not an additional headline benchmark.
- Never claim answer correctness, legal completeness, or calibration from citation-ID F1 alone.

## Recommended priority order

1. Add status macro-F1 and the status confusion matrix to the offline report.
2. Add all-required-act coverage beside the existing stage recall and act recall.
3. Turn R110's blinded packet into a preregistered expert citation-validity and gold-quality audit before any gold changes.
4. Add a latency/cost summary over the already saved `seconds` and token accounting, then add stage timings prospectively.
5. Only then add calibration reporting, and only if a semantically meaningful route probability can be persisted.

These additions are inexpensive, isolate different failure modes, and make future end-to-end gains interpretable without relying on an expensive LLM judge.
