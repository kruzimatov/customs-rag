# RAG Improvement Playbook

A step-by-step method for measuring and improving any retrieval-augmented generation (RAG) system: a company
knowledge-base bot, a legal or regulatory assistant, a support bot over manuals. It is written from two real
projects and every number in it was measured, not estimated:

- **Customs RAG** (this repository): Uzbekistan customs and related law, 301 acts, 17,232 chunks, Russian text,
  hybrid search + LLM rerank + Decide + answer + verify, exact citation scoring. Research log R1–R165 in
  `docs/RAG_RESEARCH.md`.
- **WDE / Nihol bot** (the owner's project): company website, about 700 chunks, Russian and Uzbek, local Qwen
  models, a structured "register" for list questions, sentence-level verification.

The playbook is ordered the way the work should be done. Each step says what to do, how to measure it, what
went right, what went wrong, and why. Section 14 is a checklist you can copy into a new project.

---

## Contents

0. Principles that held in both projects
1. Before you change anything: the evaluation harness
2. The baseline and how to freeze it
3. Diagnosis by stage: find where the answer is lost
4. The single most important diagnostic: the complete-evidence (oracle) test
5. Data layer: collection, cleaning, chunking, labels
6. Tables and structured data
7. Retrieval: what was tried, what worked, what did not
8. Decision and generation steps
9. Models, providers and cost
10. The experiment protocol (how to run one change)
11. Expert review of the gold set
12. Pitfalls we actually hit, and how to avoid them
13. Packaging and handing over a project
14. Copy-paste checklist for a new RAG project
15. Templates
16. Case-study numbers

---

## 0. Principles that held in both projects

1. **Measure before you believe.** Every idea that "obviously" helps was measured. Of 19 ideas tested in
   R147–R164, none passed its keep rule. Several looked good on 10–17 questions and vanished on the full set.
2. **Data and context first, model second.** The same cheap model went from F1 0.63 to 0.82 when given the right
   passages (R158). In WDE the quality jump came from cleaning, labelling and structured lookups, not from a
   bigger model. Do not add an expensive model to an experiment unless the owner asks for it.
3. **No hardcoding.** No word lists, no special cases for one question, no thresholds picked by eye. A threshold
   is allowed only where the measured distribution of a signal has a visible gap (WDE doc 14: 0.6 for loop
   detection, 0.10 for attribution, "3 distinct keys", "3 words per key"). If there is no gap, there is no rule.
4. **Code decides, the model proposes.** Where something can be enforced in code (citation IDs must be shown,
   numbers come from the database, years must appear in the question), enforce it in code.
5. **Fix the measurement and the system separately.** Correcting gold labels changes the score without changing
   the bot. Report the two kinds of change apart.
6. **Never touch production data.** Read-only connections for analysis; back up every row before any write;
   never kill or restart someone else's running service.
7. **Write everything down, including failures.** A failed idea with its numbers saves the next person a week.
   The research log is the most valuable file in the project.
8. **One change at a time.** The WDE review by colleagues (Ответ.pdf) said it best: strip to a baseline, add
   one component back, A/B test, repeat. The customs project followed the same rule.

---

## 1. Before you change anything: the evaluation harness

### 1.1 The gold set

Build a question set with expected answers and the passages that support them.

| Field | Why |
|---|---|
| `id`, `group` | Questions generated from the same source share a group; errors are clustered by group (1.4) |
| `type` | Question families (single fact, multi-source, number, procedure, vague, not-in-documents…) so you can see where the system loses |
| `turns` | All user turns for follow-ups; the last turn is the one scored |
| `expected_status` | `answered`, `not_found` (not in the documents), `clarification_needed` (the answer depends on an unstated case) |
| `reference_answer` | What a correct answer says; used for review and for row-level expectations (6.4) |
| `citations` | IDs of the passages that support the answer |

Include negative questions: things not in the documents, and vague questions that require a clarifying question.
A bot that never refuses looks good on answerable questions and is dangerous in production.

Split the set into **dev** (all development), **val** (confirm only what passed on dev) and **test** (run once,
at the end). Keep a hash of the test file and check it before and after every session.

### 1.2 The metrics

- **Status accuracy**: share of questions with the right status (answered / not found / clarify).
- **Citation precision**: of the passages cited, how many are in the gold.
- **Citation recall**: of the gold passages, how many were cited.
- **Citation F1** = 2PR / (P + R), per question, then averaged.
- **Scoring rule**: if the status is wrong, the question scores F1 = 0. This makes status errors expensive and
  is right for a legal bot: an answer where a refusal was due, or a refusal where an answer was due, is wrong
  whatever it cites.
- **Retrieval recall at k (gold@k)**: share of gold passages in the first k of the ranking. Measure at the sizes
  your pipeline actually uses (12 shown, 30 in the rerank pool).
- **Complete-evidence coverage at k**: share of questions with **all** gold passages in the first k. For
  multi-source questions this is the number that matters.
- **Cost per question** and **seconds per question**, every run.

Loss attribution, used in the customs project (R156 baseline, F1 0.644):

```
1 - F1 = (wrong-status questions / N) + (citation loss on right-status questions / N)
0.356  =            0.180              +                 0.176
```

So with 18% wrong statuses, F1 cannot pass 0.82 even with perfect citations. Know this number before you start.

### 1.3 Replay, caching and fixed context

- **Cache every LLM call** by (model, parameters, messages). Re-running unchanged steps then costs nothing.
  Warning: changing any parameter (temperature, max tokens, reasoning effort) changes the cache key and makes
  every call paid again (12.6).
- **Save every run** as one JSON line per question: status, cited IDs, shown IDs (`retrieved`), rerank pool
  (`candidates`), Decide's selection, which piece of a split passage was shown (`pieces`), the rewritten
  question, the answer, seconds.
- **Fixed-context replay**: re-run the answer side with exactly the passages a saved run showed. This isolates
  prompt and model changes from search noise.

### 1.4 Statistics

Questions from the same source document are not independent. Compute the standard error over **group sums**
and compare two runs **paired** on the same questions:

```
diff_i = score_after_i - score_before_i
mean   = sum(diff_i) / n
se     = sqrt(sum over groups g of (sum of (diff_i - mean) for i in g)^2) / n
95% CI = mean ± 1.96 * se
```

A change is real only if the 95% interval excludes zero. With 70–100 questions, effects below about ±0.03 F1
cannot be confirmed. Plan for that.

---

## 2. The baseline and how to freeze it

Before any experiment, write down and freeze:

- corpus version (file hashes or a dump), parser version, chunk count;
- embedding model, dimensions, vector column, index type and its search parameters;
- search settings: keyword/vector weights, fusion constant, depths, pool sizes, number shown;
- every model and its parameters (temperature, reasoning effort, max output tokens);
- prompts (exact text);
- which switches are on (reranker, gap search, …).

Then run dev once and keep that run as the baseline. Every later comparison is paired against a baseline with
identical settings except the one change. If you cannot reproduce the baseline (12.1), build a new one and say so.

---

## 3. Diagnosis by stage: find where the answer is lost

Follow each gold passage through the pipeline and measure recall at every stage, on the answerable questions:

| Stage (customs, R156 baseline) | Gold recall | Lost here |
|---|---|---|
| Search pool (30) | 87.5% | |
| Shown to Decide (12) | 79.6% | −7.9 |
| Selected by Decide | 63.9% | −15.7 |
| Finally cited | 59.9% | −4.0 |

Then split the wrong-status questions by route (Decide → not found, clarify, generate → verify → not found)
and check whether the gold was shown. In the customs dev set, 11 of 15 refused answerable questions stopped at
Decide, and 13 of 15 had gold in front of the model.

Also split by question family (single-act vs multi-act, numeric, procedure). In customs, multi-act questions
had gold@12 0.588 vs 0.836 for single-act, and complete@12 only 0.257.

Do not guess the bottleneck. This table tells you which experiments are worth paying for.

---

## 4. The single most important diagnostic: the complete-evidence (oracle) test

**Question it answers:** if the model is given exactly the right passages, does it answer correctly?

**How:** for each answerable dev question, replace search with the gold passages only, full text (all pieces of
a split passage joined, repeated header lines kept once), labelled exactly as the app labels them. Do not show
the reference answer. For follow-up questions, use real search for earlier turns and the gold only on the last
turn (bind the gold to the item, not to the rewritten question text, because rewrites differ by model).

**Customs result (R158, 82 answerable questions, same cheap model):**

| | Real search | Gold passages only |
|---|---|---|
| F1 | 0.63 | 0.82 (+0.19, CI +0.10 to +0.28) |
| F1 multi-act | 0.53 | 0.78 |
| Precision / recall | 0.71 / 0.60 | 0.90 / 0.77 |
| Wrong statuses | 13 | 8 |

**How to read it, and its limits:**

- A big gain means context construction (finding the needed passages, the right table rows, and not adding
  misleading ones) is the main limit.
- The oracle also removes every distractor, so the gain mixes "more evidence" and "less noise". It does not
  prove the current model would reach the oracle score with better search, and it does not prove a bigger
  model is unnecessary.
- Precision in the oracle is partly guaranteed: only gold passages can be cited.
- Recall under the oracle counts wrong-status questions as zero. On the 74 correctly classified questions the
  answer step cited about 86% of the gold (0.78 ÷ 74/82).

**Follow-up test (R163):** same oracle context, but let the answer step read every supplied passage instead of
Decide's selection, keeping Decide's status. Result: F1 +0.007 (noise). So under complete evidence the selection
filter loses almost nothing; the remaining loss is the answer citing too little and the wrong statuses.

Run these two tests early in any RAG project. They decide whether to invest in data, search, prompts or models.

---

## 5. Data layer: collection, cleaning, chunking, labels

### 5.1 Collection (WDE)

- One configured content selector per site section. A bug where the API silently dropped the content selector
  made 29 pages fall back to automatic extraction and lose their bullet lists; the fix was in the save path,
  then repair through the update path and re-scrape.
- Collect every section that answers real questions; record why a section is left out (empty, not wanted,
  private data).

### 5.2 Cleaning

- Normalise characters (soft hyphens, non-breaking spaces, special dashes, bullets).
- Remove boilerplate (navigation, "made with AI" lines, figure captions, contact blocks) before chunking.
- Never store junk you will then have to out-rank at search time.

### 5.3 Chunk by the document's own units

- Legal text: one chunk per пункт (article, item); company pages: by paragraph with overlap.
- Studies cited in the customs log (German civil code, LegalBench-RAG) and its own measurements agree:
  structure-aligned units beat fixed-size windows.
- Split only what is too long, and keep the citation unit: pieces `id#1`, `id#2` share one citation `id`.

### 5.4 Put the context into every chunk

- Prepend a label path to every chunk before embedding: document title, translated title, annex name, section,
  article, item number (customs) or rubric + page name + meta description (WDE).
- Measured in customs (R19-5): adding the Russian title and annex name to the path gave +0.039 gold@30.
- In the prompt, label every passage the same way (`[id] path` + text; WDE: `[n] Раздел · Страница · URL`).

### 5.5 Audit the parser against the source (R159)

Run an exact check over the whole corpus, not a sample:

1. For every heading in every source file: does its full text appear in some chunk body, some full path or the
   title? Anything that appears nowhere is lost text.
2. For every chunk: is it within the size limit after all repeated prefixes are added?
3. For every numbered rule written in the wrong Markdown form: is it a citable chunk?

Customs findings:

| Defect | Count | Fix |
|---|---|---|
| Numbered rule written as a heading, stored only as a path label | 2 | Structural rule: a numbered heading is a rule when the next numbered line continues its number (8 then 9). It fired on exactly those 2 of 301 files |
| Pieces over the size limit because the repeated header was added after the size check | 30 (max 6,657 of 6,000) | Cut the line that does not fit after the repeated lines, at a sentence end |
| Long section labels cut at 120 characters | many | Reported, not fixed: changes the embedding input of thousands of chunks; needs its own measured test |
| Only one section level kept (chapter names replaced by paragraph headings) | many | Same |

How to apply a parser repair safely:

1. Snapshot the old output: every chunk ID, path, text and exact embedding input.
2. Write the tests first (the defect reproduced, the neighbouring correct case kept, size limit, every word kept
   in order).
3. Diff old vs new: new IDs, removed IDs, same ID with a changed embedding input.
4. Check gold labels against removed IDs in dev, val and test (for test, count only). Build an explicit
   old → new ID map by identical text where IDs shift.
5. Back up every database row of the changed documents (all vector columns too).
6. Re-embed exactly the changed inputs (customs: 151 inputs, a few cents) and verify database = new output,
   zero rows without a vector.
7. Re-measure retrieval paired (customs: gold@12 0.732 → 0.729, within noise; the one changed question lost a
   rank because its path had carried misplaced rule text). A correct repair can cost a little retrieval; keep it
   when it fixes real text loss.

### 5.6 Know your text analyzer (R160, R164)

Postgres 'russian' stems «Автоклав» → `автокла` but «автоклава» → `автоклав`, «Чашки» → `чашк` but «чашек» →
`чашек`. Nominative text in tables and other cases in questions miss each other in keyword search. Check this
for your language before trusting keyword recall. A prefix-matching fix recovered word forms but reshuffled
the top 12 in 81 of 176 questions with mostly non-gold passages, and failed its keep rule (+0.007, CI −0.001 to
+0.015). An analyzer problem is a retrieval experiment, not a data repair.

---

## 6. Tables and structured data

### 6.1 The demonstrated failure

A 159,594-character annex (27 pieces) is shown to the model as one piece. The question asks for one row
(autoclave → its customs code). The row sits in piece #19; search showed piece #22; the bot answered "not
found". Citation-level retrieval metrics counted this as success, because the right citation was shown.
Measure the text that reached the model, not only the citation ID.

### 6.2 What worked: structured lookup where the model writes nothing (WDE register)

For list questions ("all projects for customer X from 2016 to 2026") the WDE bot:

1. extracts «Поле: значение» lines into a table (rules measured over all 1,131 field lines: a page is a card
   only with 3+ distinct keys; a key has at most 3 words; a value is a date only with at most 3 non-year words);
2. lets the model call one tool with arguments, and accepts years only if they appear literally in the question;
3. answers with rows from SQL; the model writes no text. 8–24 s → 0.5–3 s, no invented entries;
4. its own benchmark is honest about limits: 22 of 34 exact (two-criteria questions and word forms fail).

Rule: numbers and lists that exist as data should come from the data. "Numbers never pass through the model"
(WDE doc 13).

### 6.3 Source-exact table rows (R160)

Cut every table into rows that keep their context:

- the exact source line and its cells;
- the header of **its own** table (one section can hold several tables: a new table starts at a `| --- |` rule
  or where row numbers restart at 1 after an un-numbered row with 2+ filled cells);
- the title text before the table and the notes after it;
- the section (a one-cell row followed by a row numbered 1 opens a section) and the item (the numbered row an
  un-numbered sub-row belongs to: «3. За оформление вне установленных мест» → «в выходные дни … 2-кратный БРВ»);
- document status, entry into force, source URL, citation, stable ID `<citation>/t<n>/r<n>`.

Call them source-exact rows, not legally verified rows. Code keeps the text and its context; applicability is
judged by the decision step and the user.

### 6.4 How to evaluate a row lookup

1. Write row-level expectations **before** writing the lookup: for each table question, the expected row(s),
   taken from the reference answer, and the near-names labelled (similar item, accessory, packaging, excluded
   category, same value of another fee).
2. Measure expected-row recall (all rows needed, not "at least one"), rank-1 accuracy, near-names and unrelated
   rows returned, and context kept.
3. Then repeat under real retrieval: run on every table actually shown, including wrong tables, and on all
   question types (answerable, not-found, clarification).

Customs results:

| Rule (each registered before its run) | Questions with an expected row | Expected rows | Rank 1 |
|---|---|---|---|
| Postgres ts_rank, any word | 12/16 | 12/22 | 3/16 |
| BM25 within the table | 12/16 | 13/22 | 7/16 |
| + prefix word forms | 13/16 | 14/22 | 6/16 |
| + ignore question words that occur in the table's own title/header/notes ("scope words") | 15/16 | 16/22 | 7/16 |

Under real retrieval (R161) the best rule found all required rows for 7 of 9 row questions, but adding rows to
every shown table added 425 misleading rows (35 to not-found questions); the rarity signal for a gate showed no
gap. Choosing the shown piece by the top row (R162) fixed 1 question and broke 2 (the top row was a near-name
such as «Чашки Петри» or matched a stray word). Lessons:

- A lookup that finds the right row in the top 5 is not precise enough to act on its own at rank 1.
- Adding text, or swapping in text of the same size, can both mislead the decision step.
- Keep the row records as a data layer; wire them in only for a narrow, measured question family.

---

## 7. Retrieval: what was tried, what worked, what did not

| Idea | Result | Lesson |
|---|---|---|
| Hybrid search: keyword + vector with weighted reciprocal rank fusion | Kept (customs weights 1:3, k 60). WDE: +10 points on proper names, codes, years | Always combine; tune weights once per embedding model |
| Better embedding model | Customs: embedding-2 alone ≈ old embedding + cross-encoder. WDE: swapping embeddings gave the largest single jump (47% → 75%) | Measure search-only recall per embedding model, free, with cached vectors |
| Cross-encoder reranker | Big gain with weak embeddings (R19: gold@30 0.636 → 0.772); with strong embeddings +0.017 gold@12, noise (R154) | Re-measure the reranker when the embedding changes |
| LLM reranker picking 12 of 30 | Kept in customs | The 12 shown are what matters; the reranker only changes who reaches the pool |
| Second-stage search inside the best documents | Appended after a 250-item pool, it never reached the top 30 when the reranker was off (R84, R152) | Check that extra results can actually reach the selection stage |
| Fusing those results with the first list | −0.288 gold@12 (R152) | The second list held only new rows, so it gave no support to found ones; recovery ceiling was 2% of gold (R153) |
| Showing 30 instead of 12 | F1 +0.011, noise; multi-act and numeric types +0.09, simple and vague types down; +40% cost (R156) | More context raises recall a little and misleads elsewhere |
| Routing hard questions to more context | No label-free signal with a gap (R157) | Do not route by benchmark categories |
| Following explicit cross-references ("пунктом 26") | Reached 2 of 33 missing gold (R151 diagnostic) | Companion provisions are usually linked by legal meaning, not by text |
| Neighbours of shown passages | Recall up, F1 not (R18-3, R54) | The answer step cites the noise |
| Gap search (a judge names what is missing, each gap is searched) | Noise (R99, R149) | |
| Prefix word forms in keyword search | +0.007 (R164), half of rankings reshuffled | Analyzer fixes reshuffle a lot for little |
| Query rewrite for follow-ups | Kept; needed so "а какие из них после 2020?" carries its subject | WDE review: history-aware rewriting, not history in the answer prompt |

The general lesson: in a mature pipeline most search tricks move results within noise. The oracle test (4) tells
you how much room there is before you start.

---

## 8. Decision and generation steps

### 8.1 Decide, then write

Customs R52: a Decide step names the asked items and the shown passages stating each; code turns its output into
the route (answer / not found / clarify); the answer step reads and cites only the selected passages.
Precision +0.068, F1 +0.041 (CI 0.004 to 0.078). Reading every shown passage instead lowers precision.

### 8.2 Status errors

Wrong statuses were half the F1 loss. What was tried:

| Change | Result |
|---|---|
| Softer Decide | No effect (R147) |
| Conditional-answer Decide | Failed its rule; stopped asking back (R148) |
| Forcing an answer whenever Decide picked passages | Rejected: in 3 of 7 audited cases Decide had picked wrong passages |
| Decide with thinking "medium" (answer step minimal) | Dev +0.033, val −0.002 (R155) |

Check what a reasoning setting actually does before paying: on real Decide calls "low" gave 0 reasoning tokens,
the same as "minimal"; only "medium" reasoned (803 tokens).

### 8.3 Verification

- Customs `verify` checks that every sentence cites a shown ID. That proves the citation exists, not that the
  cited text supports the sentence.
- WDE verifies each sentence against the pages with a second call and keeps only supported sentences (6 of 120
  removed, including an invented abbreviation and a false "no vacancies"). Sentence-level support checking is
  the stronger design; measure it like any other change.
- A failed verification call must not break the chat: WDE keeps the draft and marks the status failed.

### 8.4 Prompt hygiene

- The user's message is a question, not an instruction: put the rule in the answer prompt (both projects).
- Separate roles: system turn = instruction + passages, user turn = the question (WDE A).
- Language by script: Uzbek Cyrillic letters → UZ, other Cyrillic → RU, else answer in the question's language
  (WDE B).
- Loop guard by measured n-gram diversity (WDE C: threshold 0.6 from 368 logged answers).
- Do not put earlier assistant answers into the answer prompt; use history only to rewrite the question (WDE
  review A/B).
- For small models, a short prompt with 3–5 rules beat 11 rules (WDE review E).

### 8.5 Refine mode for small context windows (WDE)

Read one chunk at a time ("extract what answers the question, or НЕТ"), then synthesise. With an 8B model this
took 6 test questions from 0/6 to 6/6. In customs, a similar per-piece reader for long tables found the right
rows but added noise elsewhere (R151): use it only where a large unit must be read in parts.

---

## 9. Models, providers and cost

- **One key for everything**: OpenRouter served the chat models and the embedding model; its embeddings matched
  the provider's own vectors (cosine 1.0 on saved query vectors).
- **Thinking counts as output.** Gemini 3.8 Flash cannot switch thinking off; at default effort 92% of output
  tokens were thinking. `reasoning_effort=minimal` gave the same quality within noise, 3.6× faster, about 10×
  cheaper (R146). Keep a generous output cap (8,000): a small cap plus thinking returned empty answers.
- **Check what a parameter does**: LangChain sends `max_completion_tokens`, which a local Ollama ignored;
  `extra_body={"max_tokens": …}` worked there. Gemini rejected an unknown `reasoning` field on its own endpoint.
- **Local small models**: in both projects the 8B local model retrieved well with a good embedding model but
  generated worse (hallucinations, ignored rules). Before blaming the model, strip the pipeline to a baseline
  (WDE review).
- **Cost per question** (customs, cheap settings): about $0.007–0.010; oracle runs about $0.002.
- **Budget discipline**: read the account balance directly before every paid run; balances update late and run
  logs may not count every model (12.5).
- **Do not use expensive models in experiments without the owner's approval.** The customs oracle test was
  started with a Claude arm and stopped by the owner; the cheap-model arm answered the question.
- **GPU**: ask before loading a model on a shared GPU. A cross-encoder can be scored in a separate environment
  and fed back into the app's own ranking function (R154).

---

## 10. The experiment protocol (how to run one change)

1. **State the hypothesis and the target loss** from the stage table (3) or the oracle (4).
2. **Count the opportunity for free first.** Example: before a paid table test, count questions where a passage
   was selected, its required row was missing, and the lookup's candidates contained that row.
3. **Register the rule and the keep rule before running**, in the script's docstring and the log. Example keep
   rule: "dev F1 grouped paired 95% CI wholly above 0, wrong statuses not up, not-found accuracy not lower; then
   val once."
4. **Change one thing.** Everything else frozen (2).
5. **Smoke test on 3 questions**: it runs, it costs what you expected, it calls the intended model and endpoint,
   the setting really changes the request (inspect the payload or the reasoning token count).
6. **Run dev.** Paired comparison against a baseline with identical settings. If the answer cache missed (the
   number of changed answers is much larger than expected), build a fresh baseline with the same settings and
   compare against that.
7. **Report precision, recall, F1, status, wrong statuses, per family, better/worse lists**, and cost.
8. **Apply the keep rule as written.** Do not tune after seeing the result; if you change the rule, it is a new
   experiment registered before its run.
9. **Confirm on val** only what passed dev. Several ideas passed dev and failed val (R145, R155).
10. **Write the log entry** (15.1), including the failure and why.
11. **Ship behind a switch, off by default**, until confirmed; with tests.

---

## 11. Expert review of the gold set

When automated tweaks stop moving the score, ask a domain expert which passages are actually necessary. Gold
labels written by a generator, or reviewed by a model, can be too narrow (a valid alternative citation scored as
wrong) or too wide.

**Blinded packet (R165):**

1. Select representative failures by rule, stratified by failure category (answerable but stopped; should have
   refused but answered; partial multi-source; extra citations), ordered by a hash of the question ID.
2. For each question: the user turns, then passages P1…Pn in shuffled order (gold, bot-cited, 1–2 shown but not
   cited), with source links. No roles, no category, no reference answer.
3. Questions for the expert: the answer justified by these texts; necessary passages; valid alternatives;
   conditions or exceptions needed from another provision; answerable without clarification.
4. Then, and only after saving answers 1–5, the bot's answer: failure type (missed evidence / misinterpreted /
   cited another valid source / correct / other).
5. Allow "insufficient evidence in these texts", "more text needed: …", "uncertain or disputed". Leave those
   open until adjudicated.
6. Keep the key (which passage is gold, cited, distractor; category; expected status) outside the repository.
7. Check the packet for leaks: category text and expected status leaked in the first draft and were removed.
8. Score the answers with a script that separates bot errors, valid alternatives, gold too narrow, gold too wide,
   open and unanswered (`eval/expert_review.py`). The script organises the expert's judgments; it does not
   verify legal correctness.
9. A failure-selected packet shows which mechanisms to fix, not overall accuracy or how often each failure
   occurs. Version any gold correction and report its effect apart from software changes.

Then build only the data structure the findings repeatedly require (table records, rule → exception links,
corrected scope, applicability metadata), not a full graph of every document.

---

## 12. Pitfalls we actually hit, and how to avoid them

| # | Pitfall | What happened | Avoid it |
|---|---|---|---|
| 12.1 | Rebuilding an approximate vector index | `VACUUM FULL` rebuilt the HNSW index; approximate search then returned different neighbours, and a saved baseline could not be reproduced exactly (index and exact search differed on 25 of 25 checked questions) | Never rebuild indexes in the middle of an evaluation series; if you do, build a new baseline and say so |
| 12.2 | Extra results that can never be selected | Second-stage results appended after a 250-item pool never reached the top 30 | Trace the full path to the stage that selects |
| 12.3 | Citation metric hides wrong text | The right citation was shown, but the wrong piece of it | Measure text coverage for split passages |
| 12.4 | Dev overfitting | 4 matching rules tried on 16 questions | Stop, record, confirm elsewhere |
| 12.5 | Budget surprises | The account went negative while the run log showed money left: balance updates late and the log did not count a secondary model | Read the provider balance before each run; count every model's tokens |
| 12.6 | Cache misses after a parameter change | Adding a reasoning parameter changed every cache key; the "baseline" re-ran 70 answers | Rebuild the baseline with identical settings when the change count looks wrong |
| 12.7 | Wrong endpoint by default | `.env` still pointed the answer model at a provider with no credit (402) | Smoke-test 1–3 questions and inspect where the request went |
| 12.8 | Transient provider errors crash a run | One 502 from a helper model crashed a question | A helper call that fails returns "nothing found"; the main path continues |
| 12.9 | Two sessions on one repository | Both wrote the same cache file and spent from the same account | One runner at a time; copy finished rows before resuming elsewhere |
| 12.10 | Blank answers counted as judgments | A blank expert sheet looked like "every gold passage is wrong" | Treat empty rows as unanswered; dry-run every report on blank input |
| 12.11 | Prompt change that does nothing | "low" reasoning produced 0 reasoning tokens, same as "minimal" | Inspect token usage on one real call before a paid run |
| 12.12 | Replacing evidence | A per-piece reader that replaced the shown piece lost an answer the piece already had | Add, never replace; and adding can mislead too, so measure |
| 12.13 | Follow-up questions in replays | Rewrites differ by model, so matching the oracle context by question text failed | Bind replay context to the item and its last turn |
| 12.14 | Secrets | Live keys were pasted in chat and kept in `.env` | Never print or commit keys; scan files and git history before sharing; rotate keys that were exposed |

---

## 13. Packaging and handing over a project

1. Delete only regenerable junk (`__pycache__`, `.pytest_cache`). Do not delete paid caches; leave them out of
   the package instead.
2. Leave out: `.env` (keys), the virtual environment, large experiment caches.
3. Include: code, tests, docs and the research log, corpus files, gold sets, review packets, git history (so the
   owner can see the diff), `.env.example`, a fresh database dump (`pg_dump -Fc`, the server's major version),
   a restore guide, any ID remap the gold needs.
4. Keep review keys and backups outside the package.
5. Verify: archive integrity, excluded files absent, no key pattern in any text file or in git history
   (`git log --all -G'<pattern>'`), the dump lists its tables (`pg_restore --list`), and the test suite passes
   from the unpacked copy.
6. Do not commit on the owner's behalf; they review the diff and commit.

---

## 14. Copy-paste checklist for a new RAG project

```
[ ] Gold set: id, group, type, turns, expected_status (answered / not_found / clarify), reference_answer, citations
[ ] Splits: dev / val / test; test hashed and run once
[ ] Scorer: status, precision, recall, F1 (status wrong => 0), gold@k, complete@k, cost, seconds
[ ] Grouped paired CI script
[ ] LLM call cache; every run saved per question (shown, pool, selected, pieces, rewrite, answer)
[ ] Fixed-context replay
[ ] Baseline frozen (corpus, parser, embeddings, index, search, models, prompts, switches)
[ ] Stage table: pool -> shown -> selected -> cited; wrong-status routes; by question family
[ ] Oracle test (gold passages only), then oracle with full reading (filter test)
[ ] Parser audit over the whole corpus: lost headings, size limits, rules in the wrong form
[ ] Labels/path on every chunk; same labels in the prompt
[ ] Tables: source-exact rows with header, title, notes, section, item, status, citation
[ ] Data that is a list or a number: structured lookup, model writes nothing
[ ] Hybrid search; embedding measured search-only; reranker re-measured per embedding
[ ] Every extra retrieval stage traced to the selection stage
[ ] Decide-then-write; code owns the route; injection rule; history only for rewrite
[ ] Verification: sentence support, failure keeps the chat working
[ ] Reasoning effort / output cap checked on real calls; cost per question logged
[ ] Experiment protocol (section 10) for every change; keep rule written before the run
[ ] Research log entry for every experiment, including failures
[ ] Expert review packet when tweaks stop helping
[ ] Handover package verified (section 13)
```

---

## 15. Templates

### 15.1 Research log entry

```
## R<n>. <What changed> (<date>, <split and size>, <cost>)

Why: <the measured loss this targets, with the number>.
Registered before the run: <the exact rule>. Keep rule: <condition>.
Setup: <what is frozen; tool or script>.

| Metric | before → after | diff (95% CI) |
| --- | --- | --- |
| F1 | | |
| precision / recall | | |
| status / wrong statuses | | |
| per family | | |

Changed questions: <ids up / down and why>.
Verdict: KEPT / FAIL / DIAGNOSIS. <One paragraph on what it means and what it does not show.>
```

### 15.2 Keep rule

```
Keep if: dev <metric> grouped paired 95% CI wholly above 0
     and wrong statuses not higher
     and not-found accuracy not lower;
then confirm once on val with the same rule; then ship behind a switch, off by default, with tests.
```

### 15.3 Smoke test

```
3 questions; check: runs end to end, cost as expected, the request goes to the intended model and endpoint,
the changed setting is visible in the payload or token usage, the context is the intended one.
```

---

## 16. Case-study numbers

### 16.1 Customs RAG, 1 Dec 2026

| | Start | End |
|---|---|---|
| Val status / F1 | — | 0.80 / 0.64 |
| Dev F1 (varies by run) | 0.70 | 0.64–0.68 |
| Seconds per question | 25 | 7 |
| Cost per question | ~$0.08 | ~$0.008 |
| Provider keys | 2 (both out of credit) | 1 |
| Tests | 61 | 88 |

Kept: reasoning effort minimal and output cap (R146), one provider key, injection rule, chunker repair (R159),
source-exact table rows as a data layer (R160), expert-review packet and scorer (R165).
Measured and not kept: R147 softer Decide, R148 conditional Decide, R149 gap search, R151 table reader,
R152 second-stage fusion, R154 cross-encoder, R155 Decide reasoning medium, R156 30 passages shown, R157 routing,
R161 row addition, R162 piece selection, R164 prefix word forms.
Diagnoses: R153 second-stage recovery ceiling 2% of gold; R158 oracle 0.63 → 0.82; R163 selection filter ~0.

### 16.2 WDE / Nihol bot (from its own reports)

| Step | Score |
|---|---|
| Start: local Qwen, vector search only | 47% |
| Parameters | 58% |
| Cloud model | 75% |
| Query expansion | 77% |
| Reranker | 80% |
| Scoring fix | 86% |
| Better embeddings | 96% (20 questions) |
| Query reformulation, 30 questions incl. informal | 92% |

Later local version: register for list questions (22/34 exact), labelled pages, language by script, loop guard,
sentence-level verification, attribution threshold 0.10 from measured data.

---

*Written 1 Dec 2026 from the customs RAG research log (R1–R165) and the WDE documentation. Every number has a
source entry in the log or the WDE docs; where a claim is a reading of the numbers rather than a measurement, it
says so.*
