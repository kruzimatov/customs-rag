# Evidence selection and citation-faithful generation for a multi-act legal RAG

## What can preserve evidence recall without simply passing all retrieved text to the generator?

### Takeaway
The best-supported alternative to a select-only Decide step is recall-first, set-aware evidence allocation: retain candidates unless they are clearly off-topic, then select complementary evidence as a set or allocate it to answer claims. This is a hypothesis for the current fixed-12 setting, not a claim that every extra paragraph will help. The literature also shows that irrelevant context can distract a generator, so recall-first must be paired with a bounded, claim-local generation context.

### Cited Findings
- HotpotQA was designed around multi-document reasoning and provides sentence-level supporting-fact annotations, making it a direct precedent for evaluating evidence recall separately from answer quality. [Yang et al., EMNLP 2018](https://aclanthology.org/D18-1259/)
- QUARK first identifies potentially relevant sentences independently, answers from the selected set, then predicts supporting sentences conditioned on the answer. This is a multi-label selection pipeline rather than a single mutually exclusive evidence choice. [Groeneveld et al., EMNLP 2020](https://aclanthology.org/2020.emnlp-main.711/)
- Joint candidate-evidence retrieval forms and reranks evidence clusters using links and query coverage. On QASC it reported 30.5 Recall@2, and the same evidence fed to an answer selector improved downstream QA on MultiRC and was second best on QASC. [Yadav et al., NAACL 2021](https://aclanthology.org/2021.naacl-main.363/)
- ROCC explicitly scores candidate justification sets for relevance, low overlap, and coverage of the question and answer. It reported higher justification quality than a strong IR baseline and downstream gains over both complete-passage and BM25-selected context on ARC and MultiRC. [Yadav et al., EMNLP-IJCNLP 2019](https://aclanthology.org/D19-1260/)
- A generative context-pair selector that scores how a question could arise from a context pair, rather than independent contexts, was 4.9% better than its baseline on an adversarial HotpotQA held-out set while retaining comparable ordinary answer performance. [Li et al., EMNLP 2021](https://aclanthology.org/2021.emnlp-main.561/)
- ALCE found that adding more passages did not help its ChatGPT setting, though it helped GPT-4, and reported that models can be distracted by irrelevant passages. This supports controlling the generator's local evidence budget rather than treating broad context as automatically beneficial. [Gao et al., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398.pdf)

### Inferences
- For the current 12 shown paragraphs, an exclude or keep-unless-clearly-irrelevant Decide is the lowest-scope recall-first hypothesis. It changes the loss asymmetry, since a false exclusion irreversibly prevents generation from citing a shown gold paragraph, while a false inclusion can still be avoided at claim allocation or citation time.
- The local R109 selector screen is compatible with that hypothesis: on 217 dev questions it raised selected gold paragraphs from 283 to 293, or +0.046 per item with a barely positive clustered 95% interval, while non-gold selections rose by 0.36 per item. This is only a selection-stage result, so it does not establish a final citation-F1 improvement. [Project R109 record](/Users/xayrullorozimatov/Desktop/Projects/customs-rag/docs/RAG_RESEARCH.md)
- Compare four predeclared, fixed-context variants offline first: current select-only; exclude/keep-unless-irrelevant; set-aware selection that asks for the smallest complementary set covering each asked sub-question; and two-stage allocation that first retains a broad set then assigns one or more retained IDs to each intended answer sentence. Keep the same 12 inputs, ID validation, output length, answer model, and citation renderer.
- Do not send every retained paragraph to prose generation. For the two-stage arm, expose only the assigned paragraph windows while writing each sentence, permit multiple IDs for a sentence, and render exactly those IDs. This follows the evidence-set result while limiting the distraction documented in ALCE.

### Gaps
- No peer-reviewed result found proves that an explicit "exclude" wording dominates ordinary multi-label selection for legal paragraphs. It should be treated as a local, falsifiable prompt hypothesis.
- The cited multi-hop datasets use Wikipedia or science facts, not Russian Uzbekistan customs law. Their result supports set-aware evaluation design, not an expected numeric lift here.

## What is known about evidence-selection and citation failures on multi-hop or legal questions?

### Takeaway
Correct-looking answers and valid-looking citations are insufficient evidence of faithful reasoning. Multi-hop systems can exploit shortcut cues, and legal RAG adds authority, version, and conditional-rule application failures. The practical implication is to separate selection coverage, citation attribution, status correctness, and final deterministic citation F1.

### Cited Findings
- Adversarial HotpotQA evaluation showed that strong models could exploit word-matching shortcuts instead of multi-hop reasoning, with large performance drops when distractors made the shortcut misleading. [Jiang and Bansal, ACL 2019](https://aclanthology.org/P19-1262/)
- An analysis of GPT-4 across three multi-hop QA datasets reported that up to 31% of correct answers were spurious: the answer was correct but grounded in incorrect knowledge. [Ishii et al., KaLLM 2024](https://aclanthology.org/2024.kallm-1.3/)
- A sub-question analysis found that state-of-the-art HotpotQA systems could answer the full multi-hop question while failing many corresponding single-hop sub-questions. [Tang et al., EACL 2021](https://aclanthology.org/2021.eacl-main.283/)
- Pseudo-evidentiality training uses counterfactual changes in answer confidence with and without evidence to learn whether an answer is evidence-supported, and its authors report robustness on original and challenge HotpotQA settings. [Lee et al., ACL-IJCNLP 2021](https://aclanthology.org/2021.acl-long.476/)
- In a legal benchmark for versioned regulations, an authority-first retriever greatly improved Recall@1, yet GoldOracle evidence still left substantial generation error. The paper attributes the remaining errors to rule application, including direction-sensitive thresholds and dates. [LawInForce-eCFR, AACL 2026](https://aclanthology.org/2026.aacl-long.42.pdf)
- JustifIT-QA, a statutory legal QA benchmark with expert answers and fine-grained evidence spans, reports that evidence extraction remains challenging even when answer feedback improves quality after relevant context is retrieved. [Noce et al., EMNLP 2026](https://aclanthology.org/2026.emnlp-main.593/)

### Inferences
- Current Decide errors should be analyzed by evidence role, not only by relevance: controlling rule, condition, exception, definition, cross-act companion, and procedural branch. A selector that keeps a general rule but drops its exception can be more harmful than one that keeps an unrelated background paragraph.
- The observed multi-act weakness is consistent with the multi-hop failure literature: independent relevance decisions need not preserve a complementary evidence set. The set-aware arm should therefore require coverage of each distinct asked item and allow a paragraph from a second act to remain even when it is not individually the most salient passage.
- Sentence-level attribution is preferable to answer-level citation lists for faithful generation. Require each factual legal sentence to carry at least one selected shown ID, then validate IDs in code. This makes source membership deterministic while leaving entailment as a diagnostic rather than pretending ID validity proves legal support.
- Post-hoc citation attachment is not the preferred intervention. ALCE found that closed-book answer generation followed by post-hoc citation had substantially worse citation quality, including a 47% lower citation recall than its vanilla approach on ASQA. [Gao et al., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398.pdf)

### Gaps
- The available studies do not establish a reliable automatic entailment checker for Russian legal claims at paragraph granularity. A checker may be useful as a shadow error-analysis label, but it should not remove citations until it wins deterministic citation F1 locally.
- Gold paragraph labels do not fully encode whether a citation is necessary, redundant, or legally sufficient for each individual claim. That limits any claim-level diagnostic unless a small human audit is added.

## How should the project test a selector rather than reward it for selecting more gold paragraphs?

### Takeaway
Promotion must depend on final answer citation F1, not gold-selected recall. Run a fixed-context, paired dev experiment where the answer generator sees exactly each arm's selected or allocated evidence, report the complete stage funnel and harms, then confirm one predeclared winner once on validation. Do not read or run the frozen test split.

### Cited Findings
- ALCE separates citation correctness and completeness from answer correctness and fluency, and reports that its automatic citation metrics correlate with human judgments. [Gao et al., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/)
- The legal versioned-regulation study explicitly distinguishes retrieval from generation using a GoldOracle condition, showing that better evidence can change the error distribution without solving rule application. [LawInForce-eCFR, AACL 2026](https://aclanthology.org/2026.aacl-long.42.pdf)
- Joint-evidence work evaluates both evidence retrieval and downstream answer performance, rather than assuming a retrieval gain transfers to QA. [Yadav et al., NAACL 2021](https://aclanthology.org/2021.naacl-main.363/)
- Research on evidence-based generation identifies fragmented evaluation practices and a lack of unified benchmarks, which is a reason to retain the project's deterministic task-specific citation metric as the promotion criterion. [Schreieder et al., ACL 2026](https://aclanthology.org/2026.acl-long.1430/)

### Inferences
- Dev-first offline preparation: freeze the 12 shown IDs and cached question/rewrite for all 217 dev items; create a manifest with baseline selected IDs, each arm's selected IDs, expected status, gold IDs, and golden `group`. Validate schema, ID membership, no selection outside the 12, deterministic rendering, and no accidental test access. This costs no API calls.
- Pre-register the baseline and at most three alternatives: exclude mode, set-aware coverage mode, and sentence-to-evidence allocation. The primary outcome is paired delta in strict final citation F1, with standard errors clustered by golden `group`. A winning arm requires a positive 95% interval under the existing project rule and no material increase in wrong status. It is not a winner merely because selected-gold recall rises.
- For every arm, report the funnel: gold share shown -> selected -> allocated to sentences -> cited; final precision, recall, F1; non-gold selected and cited per question; mean IDs passed to generation; zero-citation and schema-failure rates; expected-status accuracy; and one-act versus multi-act strata. The essential falsification is: does added non-gold context survive to citations or cause a precision/status regression?
- Use paired per-item deltas for final F1 and for stage recall. Analyze cases where exclude recovers gold but final F1 is unchanged or worse, separating generator non-use, extra citations, and status errors. That directly tests the present +10-gold, +0.36-non-gold tradeoff.
- Only the single best dev arm, selected by the predeclared final-F1 rule without prompt changes, receives one validation confirmation using the same controls and clustered analysis. Keep the frozen test split untouched unless the user explicitly authorizes it.

### Gaps
- An end-to-end comparison needs model calls, so it cannot be run under the current no-spend constraint. The work now is limited to the free manifest, schema checks, scorer rehearsal, and a written pre-registration.
- A CI that barely excludes zero on selection recall does not imply a detectable final-F1 improvement. The project must measure the final outcome before changing the running pipeline.
