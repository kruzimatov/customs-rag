# Diagnosing changing RAG bottlenecks

## Stage-wise causal diagnosis before interventions

### Takeaway

Treat an end-to-end citation-F1 drop as an outcome, not a diagnosis. Freeze a development-set run and evaluate the same questions under controlled evidence interventions: actual evidence, oracle admissible evidence, and intentionally insufficient evidence. This separates missing candidates, bad evidence selection, status-policy mistakes, generation failures, and label or metric failures without tuning on the test split or placing gold questions in prompts.

### Cited Findings

- RAGChecker evaluates retrieval and generation at claim level, rather than relying only on document-level recall or an answer-level score; its paper reports that the metrics correlated better with human judgements than the compared RAG metrics. [RAGChecker](https://arxiv.org/abs/2408.08067)
- ARES evaluates three distinct dimensions, context relevance, answer faithfulness, and answer relevance, and uses prediction-powered inference to provide confidence intervals for system-level estimates. [ARES](https://aclanthology.org/2024.naacl-long.20/)
- NoMIRACL deliberately separates contexts containing at least one judged relevant passage from contexts judged non-relevant, then measures both hallucination and failure to recognize usable evidence. This is a useful experimental pattern for testing an answer or abstention policy under known evidence sufficiency. [NoMIRACL](https://aclanthology.org/2024.findings-emnlp.730/)
- LegalBench-RAG was built by tracing LegalBench query context to original legal-corpus locations and reports 6,858 expert-annotated query-answer pairs. It therefore supports the legal-RAG principle that retrieval should be evaluated against provision-level evidence, not only text similarity to an answer. [LegalBench-RAG](https://arxiv.org/abs/2408.10343)
- Legal RAG Bench describes a hierarchical error taxonomy that distinguishes grounded correct answers, ungrounded answers, retrieval failures where the needed passage was absent, and reasoning failures where it was present. The paper is useful as an attribution template, though its English criminal-law corpus and disclosed commercial affiliation limit direct transfer to Uzbek customs law. [Legal RAG Bench](https://arxiv.org/abs/2603.01710)

### Inferences

- Use the existing development split only. Freeze, per question, the query rewrite, cached query embedding, wide candidate pool, cross-encoder scores, selected evidence, final status, answer, cited IDs, prompt and model versions. Reuse these artifacts for every offline comparison. Do not inspect or run the frozen test split.
- Create a pre-registered diagnostic matrix, not a new retrieval experiment. Each cell keeps every component fixed except the evidence given to the answer and status steps.

| Cell | Context supplied to status and generation | What a difference identifies |
| --- | --- | --- |
| A: actual | The currently selected 12 provisions | Observed production outcome |
| B: candidate oracle | The same token budget, filled with all gold or adjudicated-acceptable provisions already in the wide candidate pool | Selection or reranking loss if B materially beats A |
| C: collection oracle | The same token budget, filled with all gold or adjudicated-acceptable provisions regardless of whether search found them | Candidate retrieval loss if C materially beats B |
| D: adversarially insufficient | Relevant-looking but human-labelled insufficient provisions, plus no gold provision | Status-policy and unsupported-generation loss when the system answers instead of returning `not_found` or `clarification_needed` |
| E: minimally sufficient | Only the required supporting provisions, at the same citation granularity as production | Whether surplus evidence, not absence of evidence, is hurting selection or generation |

- For answerable questions, measure a paired contrast in deterministic citation F1 and status accuracy for A versus B, B versus C, and C versus E. Cluster bootstrap or permutation resampling by the existing golden `group`, then report the mean paired difference and a 95% interval. The project already uses clustered paired standard errors, and IR research warns that average effectiveness alone hides substantial variation across questions. [Using Replicates in Information Retrieval Evaluation](https://pmc.ncbi.nlm.nih.gov/articles/PMC5997300/)
- Classify a question only after observing the matrix, using a fixed attribution rule. If all required evidence is absent from the wide pool, assign primary loss to retrieval. If it is in the pool but not selected, assign it to evidence selection or reranking. If selected evidence is sufficient but the output is wrong, uncited, incomplete, or has the wrong status, assign it to generation or status policy. If an expert accepts an output citation outside the gold set, assign it to label or metric review, not model error. These are operational attributions, not proof that a component is the sole cause.
- Run status as a separate experiment. Construct answerable, insufficient-evidence, and genuinely ambiguous subsets from existing dev labels, with blind review of a stratified sample. On each subset report the three-by-three confusion matrix for `answered`, `not_found`, and `clarification_needed`, plus answer coverage and unsupported-answer rate. The D versus C contrast is the clean test: a policy that changes its status appropriately under evidence removal is evidence-sensitive; one that answers at the same rate is not.
- For generation, score atomic legal propositions rather than only whole answers. For every proposition, record: supported by selected evidence, cited to the supporting provision, contradicted by selected evidence, absent from selected evidence, or omitted though required. Claim-level decomposition follows the diagnostic idea in RAGChecker, but legal-expert review should validate a sample because automated entailment is itself fallible. [RAGChecker](https://arxiv.org/abs/2408.08067)
- Do the free, cached evidence interventions first. Any end-to-end oracle run that calls an LLM is paid work and should be preceded by a cost estimate and approval, as required by the project rules. Prompts must remain generic and receive only the supplied evidence, never gold questions, gold IDs, or gold answers as instructions.

### Gaps

- The supplied headline results establish a large multi-act recall gap and a near-zero cross-encoder change, but they do not by themselves identify whether the final loss after HyDE is selection, status, or generation. The frozen diagnostic matrix is needed to make that attribution.
- The research found evaluation frameworks and benchmarks, not a published causal proof that an oracle-context delta identifies one unique component in every RAG architecture. In a pipeline with interactions, label the result as the primary observed bottleneck under the stated intervention.

## Re-evaluating reranking and multi-act evidence coverage after an embedding change

### Takeaway

A stronger embedding model changes the candidate distribution, so conclusions about a reranker or HyDE from an older embedding are not portable. Re-measure retrieval coverage, reranker conditional gain, and end-to-end evidence use on the same frozen dev questions, especially by hop and act count. For multi-act customs questions, success means retrieving every required act or provision, not retrieving any one gold provision.

### Cited Findings

- MultiHop-RAG was introduced because ordinary RAG evaluation often focuses on questions answerable from a single context, whereas multi-hop questions require retrieving and reasoning over multiple pieces of evidence. [MultiHop-RAG](https://arxiv.org/abs/2401.15391)
- MuSiQue constructs two-to-four-hop questions and explicitly measures disconnected reasoning, where a system can answer without using an earlier reasoning step. It reports that a single-hop model had a 30-point F1 decline, illustrating why answer accuracy alone can conceal missing-hop behaviour. [MuSiQue](https://aclanthology.org/2022.tacl-1.31/)
- RAGChecker reports a trade-off between retrieval improvement and added noise, so a recall increase does not automatically establish an end-to-end gain. [RAGChecker](https://arxiv.org/abs/2408.08067)
- In Legal RAG Bench, swapping embedding models in a fixed pipeline produced materially different retrieval accuracy and end-to-end legal-answer outcomes, while the model-choice effect was more limited in its reported setting. This supports re-running component ablations after an embedding change, but it is not proof that retrieval dominates every legal RAG system. [Legal RAG Bench](https://arxiv.org/abs/2603.01710)

### Inferences

- The supplied results are a strong reason to re-open, not preserve, the old reranking conclusion: Gemini-embedding-2 search-only gold@12 is 0.763, multi-act is 0.597 versus 0.833 single-act before HyDE, HyDE improves multi-act end-to-end, and the cross-encoder changes gold@12 by -0.004. The last number is evidence of no measurable net gain in that exact arm, not evidence that reranking can never help.
- Measure a three-level decomposition for every embedding and query-expansion arm, always against identical question IDs: (1) `candidate coverage`: required evidence appears anywhere in the wide pool; (2) `selection coverage`: required evidence remains in the selected 12; (3) `use coverage`: the final answer cites every required evidence group and has the right status. Report both absolute rates and paired deltas from the base arm.
- Estimate the reranker’s conditional value, not only its unconditional gold@12 delta. Partition questions before looking at outcomes into: candidate pool already complete, partially complete, and empty. Within the complete stratum, compare the base ordering with cross-encoder ordering at 12. A reranker cannot rescue an empty pool. A strong embedding can shrink the headroom because more evidence is already in the top ranks, while also changing which difficult cases remain. This is the plausible explanation to test for the -0.004 result, not a conclusion to assume.
- Use a factorial dev design for changed embeddings: embedding baseline or Gemini-embedding-2 crossed with raw query or HyDE, with reranker off or on. Cache each candidate list and score the same gold and alternate-acceptance annotations. Analyze the interaction term `embedding × reranker` and `embedding × HyDE` with clustered paired resampling. A positive HyDE effect only for multi-act questions is actionable evidence that the remaining problem is coverage of companions, conditions, exceptions, or a second act.
- Define multi-act labels from evidence requirements, not question wording. A question is multi-act when its minimally sufficient answer needs provisions from two or more canonical acts. Also tag required provision roles: main rule, condition, exception, definition, procedure, cross-reference, and legal consequence. For question q with required evidence groups G(q), use `complete_coverage@k = 1` only when every required group has at least one shown acceptable provision. Report `any_hit@k` separately, but never use it as the multi-act success measure.
- Add controlled counterfactual coverage tests to each multi-act question: remove one required evidence group from a sufficient oracle context, then observe whether the system switches to the correct incomplete status or explicitly states the limitation. Replace one required group with a legally irrelevant but lexically similar provision from the same act, then observe unsupported claims and citation precision. These interventions detect a model that gives a fluent answer after an indispensable hop is missing, analogous to the disconnected-reasoning concern in MuSiQue. [MuSiQue](https://aclanthology.org/2022.tacl-1.31/)
- Test evidence sufficiency with a blinded legal-expert protocol. Give reviewers the question and either E's minimally sufficient set, a one-hop-removed set, or the production set, without system identity. Ask whether a correct answer with the required legal qualifications can be produced, and which provision groups are necessary. Estimate inter-reviewer agreement and adjudicate disagreements. This produces an evidence-sufficiency label independent of the model output.
- Maintain an alternate-citation registry. Represent each required legal proposition as an evidence group containing all reviewed acceptable provision IDs, with a relation type: exact provision, authoritative cross-reference, successor or amended provision where legally applicable, or independently sufficient provision. Require that every multi-act group is covered, but do not award credit merely because two provisions share an act title. Expand the registry by pooling: take uncited top-ranked provisions and output citations from discrepant systems, blind-review them, then add accepted alternatives. Pooling addresses the known problem that relevance judgments in large collections are incomplete. [Evaluation with incomplete relevance data](https://hb.diva-portal.org/smash/get/diva2%3A870478/FULLTEXT01.pdf)

### Gaps

- The literature has strong multi-hop benchmarks but no primary study was found that validates this exact act-level coverage definition for Uzbekistan customs law. Its face validity depends on legal-expert annotation of the required proposition groups.
- The supplied 0.597 and 0.833 are search-only pre-HyDE rates. They should not be compared directly with HyDE end-to-end results to claim causation. Run the factorial design on a single frozen dev cohort before making that claim.

## Metrics that expose hidden failure modes and audit gold quality

### Takeaway

Keep strict citation F1 as the primary deterministic score, but pair it with coverage, selection, status, and accepted-alternative metrics broken out by evidence topology. Aggregate F1 can improve while a multi-act system still fails because it rewards partial credit for the main rule and hides missing conditions, exceptions, and second-act citations.

### Cited Findings

- ARES distinguishes context relevance, faithfulness, and answer relevance, demonstrating the value of reporting separate retrieval and answer dimensions instead of one aggregate number. [ARES](https://aclanthology.org/2024.naacl-long.20/)
- RAGChecker argues that recall@k and MRR depend on annotated chunks and rigid chunking, and uses claim-level entailment to expose retrieval and generation failures more finely. [RAGChecker](https://papers.neurips.cc/paper_files/paper/2024/file/27245589131d17368cccdfa990cbf16e-Paper-Datasets_and_Benchmarks_Track.pdf)
- NoMIRACL's relevant and non-relevant contexts make separate hallucination and error rates observable, rather than collapsing them into answer accuracy. [NoMIRACL](https://aclanthology.org/2024.findings-emnlp.730/)
- Research on incomplete IR judgments shows that unjudged documents can bias standard effectiveness metrics and studies measures designed to be more robust when relevance labels are incomplete. [Inferred Average Precision](https://trec.nist.gov/data/terabyte/06/inferredAP.pdf)

### Inferences

- Report the following dev dashboard for every frozen arm, with macro averages by question and clustered paired intervals by golden group. Do not tune a threshold from these results and then reuse the test split.

| Layer | Metric | Failure it exposes |
| --- | --- | --- |
| Candidate retrieval | all-required-group coverage@12, @30, and wide-pool ceiling | Missing a companion act despite finding the main rule |
| Evidence selection | `selected coverage / candidate coverage`, plus rank of first acceptable provision per group | Gold was found but was removed by reranking, truncation, or evidence selection |
| Generation | proposition precision, proposition recall, support rate, citation precision, citation coverage | Unsupported legal claims, uncited claims, or omitted conditions despite sufficient evidence |
| Status policy | per-class precision and recall, abstention or clarification coverage, unsupported-answer rate under D | `answered` emitted when the evidence is insufficient, or an avoidable refusal under C or E |
| Gold and metric quality | strict-ID citation F1, accepted-alternative F1, and disagreement rate between them | Exact gold IDs penalize a legally acceptable alternative |

- Stratify every metric at minimum by: single-act versus multi-act, number of required evidence groups (1, 2, 3+), answerable versus insufficient versus ambiguous, evidence role, act family, and whether the main rule was retrieved but another required group was missed. Use macro means across strata plus the counts. Do not let the much larger easy stratum determine the conclusion.
- Add two multi-act summaries that aggregate F1 cannot replace: `all-hops success`, the percentage of questions with every required evidence group both shown and correctly cited, and `partial-hop profile`, the distribution of 0, 1, ..., all groups covered. A system can have a tolerable per-citation F1 while systematically returning only the principal act. These two summaries make that pattern visible.
- Audit gold quality through a blinded disagreement queue, not by loosening labels globally. Queue only cases where: strict F1 is zero or low but an output cites a candidate from the alternate-citation pool; an oracle-evidence answer remains scored wrong; reviewers disagree about sufficiency; or a retrieval result appears legally equivalent to gold. Two qualified reviewers independently mark `acceptable`, `unacceptable`, or `needs jurisdictional review`; an adjudicator resolves differences. Track how often the primary score changes after adjudication.
- Preserve two scores after the audit. `Strict-ID F1` answers whether the system returned the originally specified provision IDs. `Legal-acceptance F1` answers whether it returned an adjudicated acceptable support set. The gap is a measurement-quality signal, not an excuse to select convenient alternatives after seeing system outputs.
- Decide the next intervention only when a stage has both meaningful headroom and a paired interval excluding zero in the pre-registered direction. Examples: C minus B indicates candidate retrieval; B minus A indicates selection; E or C still failing indicates generation; D producing answers indicates status policy; strict-ID versus legal-acceptance disagreement indicates labels or metric design. If none clears its keep rule, report the result and stop instead of carrying an old bottleneck theory forward.

### Gaps

- No external source can determine which Uzbekistan customs provisions are interchangeable or whether an amended, cross-referenced, or parallel provision is legally acceptable. That requires a project-specific annotation guide and qualified legal review.
- Citation F1 measures citation agreement, not all dimensions of legal advice quality. The diagnostic dashboard should therefore be used for attribution alongside the project’s deterministic primary score, rather than replacing it with an LLM judge.
