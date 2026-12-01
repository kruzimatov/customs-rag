# Citation-grounded answer generation and evidence selection for legal RAG

## What generation-time methods have credible evidence for improving attribution, rather than filtering citations after the answer is written?

### Takeaway
The strongest directly relevant methods change the generation trajectory: create an evidence or question plan before prose, select evidence before writing each sentence, or alternate an evidence reference with its claim. They are more appropriate hypotheses than another global citation cap or a post-hoc rank filter, both of which have already failed in this project. Their published gains are task-dependent, so they justify controlled experiments, not an expectation of a particular F1 lift.

### Cited Findings
- ALCE defines the end-to-end task as generating answers with citations and evaluates fluency, correctness, and citation quality separately; its automatic metrics were reported to correlate with human judgments. It also found that the best tested ELI5 systems still lacked complete citation support in 50% of cases. [Gao et al., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/)
- `Attribute First, then Generate` separates content selection, sentence planning, and sequential sentence generation. Selected source spans become the attribution and the generation conditioning context; the authors report maintained or sometimes improved generation quality and attribution accuracy on multi-document summarization and long-form QA. [Slobodkin et al., ACL 2024](https://aclanthology.org/2024.acl-long.182/)
- Blueprint planning treats a plan as a sequence of questions that organize the response. On long-form QA, the authors report that planning consistently improved attribution quality and produced more accurate citations than LLM pipelines without a planning component. [Fierro et al., ACL 2024](https://aclanthology.org/2024.acl-long.615/)
- ReClaim alternates reference generation and claim generation, at sentence granularity. Its reported 90% citation-accuracy result comes from its own long-form QA evaluation and a trained system, so it is evidence for the generation order, not a directly transferable expected score for the Russian legal setting. [Xia et al., Findings of NAACL 2025](https://aclanthology.org/2025.findings-naacl.55/)
- In a long-document benchmark across five LLMs, response generation plus evidence extraction in one step worked best for large and fine-tuned models, while extra retrieval helped smaller prompted models. The authors also found models struggled to provide evidence for complex claims. [Buchmann et al., EMNLP 2024](https://aclanthology.org/2024.emnlp-main.463/)
- Existing automatic attribution work frames the central check as whether a generated statement is fully supported by its cited reference, and investigates LLM prompting and smaller-model fine-tuning using data from QA, fact checking, NLI, and summarization. [Yue et al., Findings of EMNLP 2023](https://aclanthology.org/2023.findings-emnlp.307/)

### Inferences
- With a fixed pool of 12 already retrieved legal provisions and a measured citing gap of 0.198 F1, the lowest-scope new hypothesis is not a new verifier. It is an explicit per-sentence evidence plan: choose candidate provision IDs for each intended factual sentence before that sentence is written, then expose only that sentence's selected excerpts while drafting it. This operationalizes the evidence-first and plan-first papers without changing retrieval.
- A second, distinct hypothesis is citation-first interleaving: for each response sentence, emit an allowed provision ID, then write the sentence using only that provision's best window, repeating until complete. This tests the order proposed by ReClaim without its fine-tuning or prefix-tree implementation.
- Both designs should permit multiple provision IDs for a sentence. The project has evidence that genuine multi-act answers exist, so a single-main-act prior or a one-citation cap should not be embedded as a constraint.
- Hard constraints are useful only for validity here: citation IDs must be from the supplied candidate set and must parse unambiguously. They cannot establish that an allowed provision entails the claim. Entailment should remain a diagnostic measurement unless an offline experiment demonstrates that it improves the project’s gold citation F1.

### Gaps
- The cited systems use other datasets, languages, source granularities, model sizes, and often training. None supplies an estimate of F1 improvement on Russian Uzbekistan customs law or on this project's provision-level gold labels.
- No primary source found establishes that post-hoc NLI filtering improves citation F1 in this exact fixed-12-provision setting. The project’s own negative post-hoc cross-encoder and quote-verification results are stronger local evidence against prioritizing it.

## How should atomic claims, planning, selection, and constrained output be turned into small controlled experiments for this project?

### Takeaway
Use three mutually interpretable dev experiments, all with identical retrieved 12-provision contexts and the existing answer model: (A) a sentence-to-provision plan, (B) citation-first interleaved writing, and only then (C) atomic claim decomposition. Start with A because it alters the least and directly targets evidence selection; treat C as a higher-cost diagnosis, since claim decomposition itself can introduce errors.

### Cited Findings
- The evidence-first method explicitly selects source segments before planning and sentence generation, using the selected segments as focused grounding and as attributions. [Slobodkin et al., ACL 2024](https://aclanthology.org/2024.acl-long.182/)
- The planning paper evaluates both generated and extractive question blueprints, giving two ways to construct an intermediate plan rather than assuming free-form chain-of-thought is necessary. [Fierro et al., ACL 2024](https://aclanthology.org/2024.acl-long.615/)
- ReClaim's paper describes an alternating reference-then-answer strategy and uses constrained decoding over retrieved reference passages; its model and training setup are materially more complex than a prompt-only prototype. [Xia et al., Findings of NAACL 2025](https://aclanthology.org/2025.findings-naacl.55/)
- Claim-decomposition research finds that support evaluations are sensitive to the decomposition method. It identifies coverage, coherence, and atomicity as distinct qualities, warning that a decomposition stage can itself distort downstream conclusions. [Wanner et al., *SEM 2024*](https://aclanthology.org/2024.starsem-1.13/)
- The long-document attribution study does not find one pipeline universally best: direct citation works best for its larger or fine-tuned models, while extra retrieval benefits smaller prompted models. [Buchmann et al., EMNLP 2024](https://aclanthology.org/2024.emnlp-main.463/)

### Inferences
- Experiment A, planned allocation: use the current 12 provision IDs and best windows unchanged. Ask for a compact structured plan consisting of response-sentence intents and one or more supporting candidate IDs per intent. Generate each sentence conditioned on only its allocated window or windows, then render exactly those IDs as citations. Do not ask the plan to invent legal facts. This is the closest prompt-only analogue of select-first, then generate.
- Experiment B, interleaved allocation: instead of a complete plan, produce repeated `{citation_ids, sentence}` units. Validate IDs against the 12 candidates before rendering. The comparison against A isolates whether local reference-before-claim ordering is better than a global plan.
- Experiment C, atomic legal propositions: first decompose the question into a short list of answerable legal propositions, allocate provision IDs to each, then generate a response only from allocated propositions. Keep the output prose style and maximum candidate count identical to A. This is warranted only after A and B because it adds a fallible stage and the existing focused-citing experiment already showed that forcing one provision per fact lost recall.
- For all three, leave zero-citation or abstention available when the candidate pool does not support a proposition. Do not convert abstention into an automatic failure: it may improve precision while harming gold-set recall, which the existing F1 captures.
- An offline gate before any paid model call can verify plan schemas, ID membership, candidate-window isolation, preservation of multi-act allocations, deterministic rendering, and that the scorer sees exactly the produced provision IDs. It cannot establish citation-quality improvement, so any use of model calls still needs a stated cost estimate and approval.

### Gaps
- The supplied report does not state whether the present generator already produces sentence-local citations or whether selected evidence is grouped per intended claim. That needs a code-level prompt and trace audit before defining the exact baseline prompt.
- The gold labels identify provision citations, not atomic claims. Therefore claim-level precision and entailment can be useful diagnostics but cannot replace the existing deterministic provision-level F1 as the promotion metric.

## What evaluation design would distinguish a useful improvement from a precision-only regression?

### Takeaway
Keep retrieval, candidates, model version, prompt temperature, and scoring fixed. Compare each candidate with the saved baseline on the dev split using the project’s paired, gold-group-clustered standard error, report precision and recall beside F1, and confirm one predeclared winner once on validation. A precision gain is not useful if its recall loss yields no F1 improvement beyond noise.

### Cited Findings
- ALCE separates citation correctness and citation completeness, alongside answer correctness and fluency, rather than treating a citation count or formatting compliance as sufficient evidence of quality. [Gao et al., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/)
- Claim-decomposition analysis shows that a support metric can change because of the decomposition step, not merely because the generated text changed. [Wanner et al., *SEM 2024*](https://aclanthology.org/2024.starsem-1.13/)
- Automatic attribution evaluation remains an open problem; the cited work uses manually curated cross-domain cases while studying both prompted LLM and fine-tuned LM evaluators. [Yue et al., Findings of EMNLP 2023](https://aclanthology.org/2023.findings-emnlp.307/)
- The plan-based paper reports improved attribution quality but does not establish a universal optimal plan representation, as it compares separate abstractive and extractive blueprint variants. [Fierro et al., ACL 2024](https://aclanthology.org/2024.acl-long.615/)

### Inferences
- Pre-register one baseline and the three candidate prompt variants before running them. Reuse the saved per-item baseline output where possible, run each candidate once on all 217 dev items after approval, and calculate paired delta F1 with standard errors clustered by golden `group`. Do not choose among many prompt variants by dev F1 and then describe the result as a confirmation.
- For every run, report: overall provision-level precision, recall, F1, paired delta F1 plus clustered SE, answerable-only metrics, multi-act versus single-act strata, mean citation count, percentage with zero citations, percentage of citations outside the question's main act, and parser or schema failures. These strata locate whether a gain is real selectivity rather than shorter answers or suppressed citations.
- Falsify A or B if its F1 delta is not positive beyond the project’s paired-noise criterion, even if precision rises. Diagnose its per-item deltas to see whether failures concentrate in multi-act questions, sparse candidate contexts, or particular provision types; do not tune the frozen test split.
- Promote at most one dev winner, selected by predeclared overall F1, to a single validation confirmation with no prompt changes. Keep the test split unread and unrun unless explicit approval is later given.
- Use an entailment checker only as a shadow diagnostic at first: sample mismatches where it would drop a citation, compare that decision against gold provision labels, and require a dev F1 win before placing it on the answer path. This directly avoids repeating the already negative post-hoc filtering route.

### Gaps
- The correct numeric effect-size threshold depends on the project’s existing paired clustered-SE implementation and its accepted decision rule. This note deliberately does not invent a fixed threshold.
- Published attribution metrics are not interchangeable with this project’s citation F1. No external paper can validate a change without the project’s own dev and validation measurements.
