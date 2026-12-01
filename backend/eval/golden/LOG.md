# Golden dataset log

What was done at each step, with measured numbers. Newest at the bottom.

## Setup (11 Nov 2026)

Decisions
- No golden dataset is provided; it is built with Claude Opus 5.5 on the plan's usage limits. No OpenAI calls until v1.0 is frozen.
- Target 400 questions (about 40 real ones from customs.uz and buxgalter.uz), split 240 train / 160 test by document group.
- Russian questions only; Uzbek questions later.
- Eight types: A one пункт, B several пункты, C several documents, D numbers, E procedure, F not in documents, G ambiguous, H follow-up.
- Grown in stages: 1 document, 5 documents, about 30 by topic, then all 301.

Corpus, measured by running the chunker over `md_files/`
- 301 documents, 16,586 citable пункты, median 23 per document, largest 1,110 (Tax Code).
- Bodies: 296 Russian, 5 Uzbek. 31 chunks have a guessed пункт number and are never used as seeds.
- The database already in use (local Postgres on port 5433) holds all 17,207 chunks, all embedded; Russian full-text search works.

Pipeline per batch
1. Generate (Claude agent, `prompts/generate.md`) into `raw/<batch>.jsonl`.
2. Check (script): fields, type and status, IDs exist, wording overlap with the seed under 60%, no near-duplicates.
3. Candidates (script): seed-document пункты plus keyword hits over the whole corpus, into `raw/<batch>.candidates.md`. No vector search, so gold does not depend on our embedding model.
4. Judge (separate Claude agent, fresh context, `prompts/judge.md`) into `judged/<batch>.jsonl`: pass/fail and final citations.
5. Review (separate Claude agent acting as a senior customs attorney, `prompts/review.md`) into `reviewed/<batch>.jsonl`: keep, fix or drop; is the judge right.
6. Finalize (script) into `final/<batch>.jsonl`; judge-reviewer agreement printed.

Known limit: generator, judge and reviewer are all Claude, so this is model-checked, not expert-validated. Mitigations: three separate contexts with different instructions, the reviewer briefed to be adversarial, and the system under test is a different model family (OpenAI `gpt-4.1-mini`). A human expert spot-check of about 20 items is planned before the final report.

## Stage 0: one document (11 Nov 2026)

Document `lex-4587239`: criteria for the type of international road haulage (joint Ministry of Transport and customs regulation, 2019), 13 пункты. Second document for the cross-document item: `lex-451458` (entry and transit of foreign road carriers, 30 пункты).

- Generate: 15 items (A 3, B 2, C 1, D 1, E 2, F 2, G 2, H 2; noise on 3). About 69,000 agent tokens.
- Check: 15 of 15 passed on the first run; highest wording overlap 38%.
- Candidates: the first version was 1.7 MB (the seed document repeated per item, 15 keyword hits per query). Reworked: seed documents once at the top, 8 hits per query, hits cut to 800 characters: 374 KB, 43 seed-document пункты, 179 keyword hits.
- Judge: 14 pass, 1 fail (s0-09: labelled procedure, really a several-пункты question). About 119,000 agent tokens.
- Completeness finding: 4 items gained `lex-6524632/pril-1/p-2`, a 2023 Cabinet of Ministers regulation that restates the 2019 definitions of bilateral, transit and third-country haulage. The generator never saw that document; without the completion step, a system citing the 2023 rule would have been scored wrong.
- Fix during the run: agent command output is cut at about 30,000 characters; prompts now tell agents to save long documents to a file and read it in parts.
- Human review replaced by an attorney reviewer agent at the owner's request (see Known limit above).
- Review (attorney agent, about 110,000 agent tokens): kept 10, fixed 5, dropped 0 (counted by `finalize`; the agent's own summary said 8 and 7, its file says 10 and 5). Judge agreement 12/15 = 80%, below the 90% gate.
  - s0-01: added `lex-6524632/main/p-3` and `pril-1/p-5` (2023 resolution No. 277: customs ensures the trip type is determined at the border, by criteria set by the Ministry of Transport); answer rewritten to fit both texts.
  - s0-06: added Customs Code art. 120 (`lex-2876352/main/st-120`): transit deadline set by the customs office of departure, at most one thousand km per fifteen calendar days (verified in the text).
  - s0-08: added `lex-6524632/pril-1/p-5`. s0-09: type E to B. s0-14: persona traveller to driver.
- Legal notes from the review: lex-4587239 p-6 names as its basis an annex of resolution No. 202 (2018) that resolution No. 277 (2023) repealed; lex-451458 has status unknown and its 5-day exit rule sits beside the Code's transit limit; no administrative fine exists for a wrongly determined trip type (Administrative Liability Code checked).
- Result: 15 items in `final/batch-00.jsonl`.
- Root cause of the 80%: all three disagreements were пункты outside the candidate list; the judge rubric only allowed adding candidates. Fix (judge v2): read every document that supplies support, search two or three wordings, check the Customs Code and Tax Code. Generator v2: type E means ordered actions; persona must fit; type C uses `search`.
- Gate check: judge v2 re-runs batch-00 blind (no access to the review) and is compared with the attorney's final citations.

## Stage 1: five documents (11 Nov 2026)

Documents chosen by measured shape:
- `lex-2109331` short decree (5 пункты): ban on liquefied-gas transit by road.
- `lex-6845307` regulation with appendix (54): preliminary decision on country of origin.
- `lex-4649357` table-heavy list (6 пункты, 27 table lines): duty-exempt lab and technological equipment.
- `lex-2876352` large Code (490): Customs Code.
- `lex-4966540` cross-reference-heavy (53, 20 cross-references): authorized economic operators.

Two generators in parallel (prompt v2): A = Customs Code 10 + gas decree 5 (`batch-01a`), B = 6845307 7 + 4649357 6 + 4966540 7 (`batch-01b`). 35 items.

Stage 0 gate, re-run (judge v2 on batch-00, blind to the review; about 132,000 agent tokens)
- Verdict agreement with the attorney: 14/15 = 93%. Gate (90%) passed. The one difference: s0-01, judge pass, attorney rewrote the answer.
- Exact citation-list agreement: 11/15 = 73%. Differences are borderline support-versus-context calls: the judge added `lex-6524632/pril-1/p-10` (driver must carry permit and CMR) to s0-08, s0-09, s0-14; the attorney added `pril-1/p-5` to s0-01.
- Reading: verdicts are stable; the exact citation list is a judgement call on borderline пункты. The attorney's list is final. Citation agreement is tracked as its own number in every stage, because it bounds how precise exact-match F1 can be.

Stage 1 generation
- Generator A (`batch-01a`, 15 items, about 92,000 agent tokens): 0 check problems. Customs Code seeds from temporary import, payment deferral, declaration and transit; the Code has no separate liability chapter. It flagged its own s1-a14 (type G) as weak.
- Generator B (`batch-01b`, 20 items, about 122,000 agent tokens): 0 check problems after one rewrite (s1-b14 copied the law at 62%, reworded to 50%). Type C items pair 4966540 with Customs Code art. 272 and 332.
- Corpus findings from generator B: `lex-4649357` stores its whole 27-row table as one citation ID (`pril-1`), so row-level citation is impossible there; `lex-4966540` p-29 has an internal paragraph reference that does not match p-26.
- Candidates: batch-01a 61 seed-document пункты + 174 hits (437 KB); batch-01b 113 + 249 (849 KB).
- Two judges (v2) run in parallel, one per batch.

Stage 1 judging (judge v2)
- batch-01a (about 154,000 agent tokens): 8 pass, 7 fail; citations added on 2 items.
  - Incomplete answers, exception elsewhere in the corpus (4): s1-a02 (declaration can be refused or returned: `lex-3844565/pril-1/p-15`), s1-a04 (storage term set by customs: Code art. 225), s1-a06 (instalments over six months for importers with three clean years: art. 329 part 10), s1-a08 (daily interest on deferred payments: art. 332, 347).
  - Wrong "not found" (2): s1-a12 (Administrative Code art. 227¹⁹ fines for breaching border restrictions), s1-a13 (Law on transit of special cargoes `lex-31497` allows dangerous goods by permit).
  - Unrealistic (1): s1-a11, a question about which ministries must notify shippers.
- batch-01b (about 194,000 agent tokens): 14 pass, 6 fail; citations added on 5 items.
  - Expired law (3): the pharma exemption list `lex-4649357` applied only until 1 Jan 2022; s1-b08, s1-b12, s1-b13 treat it as current.
  - Wrong "not found" (2): s1-b06 (fee table `lex-7357270/pril-1`, row 6: 75% of БРВ), s1-b11 (Administrative Code art. 227²³, 227²⁴).
  - Overstated answer (1): s1-b18, Code art. 272 applies only to goods listed in art. 251.
  - Amending act: `lex-7387486/part-2/p-2` (2025) restates several пункты of 4966540 and is cited alongside them.
- Pattern: generators read only their seed documents. Large Codes are full of cross-article exceptions, the corpus contains fee tables and the Administrative Code that answer "not found" candidates, and some documents have expired. Planned generator v3: search the corpus before finalizing every answer, run two or three searches before any type F, check each document's time limits and status.
- Two attorney reviewers run in parallel, one per batch.

Stage 1 review (two attorney agents, about 102,000 and 162,000 agent tokens)
- batch-01a: kept 8, fixed 4, dropped 3 (s1-a11 unrealistic; s1-a12 fine depends on how the breach is classed; s1-a13 special-cargo law conflicts with the Cabinet's dangerous-goods list). Judge agreement 13/15 = 87%.
- batch-01b: kept 13, fixed 6, dropped 1 (s1-b11 no single answer). Judge agreement 14/20 = 70% counted strictly (same verdict and same final citations); verdicts differ on one item (s1-b07), the other five differ only in the final citation list after the attorney rewrote the answer.
- `finalize` now refuses to write a batch whose citations include an unknown ID; all three batches pass.
- Legal notes recorded by the reviewers: Customs Code art. 119 and art. 225 disagree on who sets the storage term after a breakdown in transit; `lex-4649357` is marked in force but its exemption ended 1 Jan 2022; `lex-7357270` (current fee schedule, 2025) has status unknown in the corpus; Code art. 331 may be cut off in the corpus (list ends with a semicolon); preliminary origin decisions are valid 3 years, classification decisions 1 year (art. 372).

Stage 1 result
- 35 generated, 31 final (4 dropped = 11%, gate under 30%: passed). Judge failed 13 of 35 (37%); the attorney saved most of them by correcting answers.
- All final items, Stage 0 + 1: 46. Types A 8, B 10, C 5, D 7, E 5, F 2, G 3, H 6. Status: answered 41, not_found 2, clarification_needed 3. 2.24 citations per answered item; 11 documents cited; noise on 10 items.
- Shortfall: types F and G are under target (12% and 8%), because the corpus answers more "not found" questions than the generators expected; four F/G items became answered or were dropped.
- Generator v3: search the corpus with two or three wordings before every answer; at least three searches (fee tables, Administrative Code, Customs Code) before any type F; check document status and end dates; no questions about internal implementation clauses.
- Usage so far: about 1.26 million agent tokens for 46 final items, roughly 27,000 per item, measured by the agent tool. Judge and review dominate, because they read the large candidate files and whole documents.

## Stage 2: topic clusters (12 Nov 2026)

Documents chosen by counting topic keywords in the document text (titles are often Uzbek), in force, 8 to 150 пункты, not used before:
- 02a duty exemptions and temporary import: 2989936, 3765553, 3020219, 5980252, 3838687, 3056981.
- 02b mandatory digital marking: 5118476, 6947647, 2336047, 5936141, 6266709.
- 02c customs transit and transport: 6334883, 7180781, 6626141, 4084526, 2815342, 7761056.
- 02d payments, customs value, individuals at the border: 3802366, 7912456, 5343844, 7484114, 5941961, 3133239.

23 documents, 4 batches of 25 items (A 4, B 3, C 3, D 3, E 2, F 4, G 3, H 3; noise on 5), weighted toward F and G to fill the Stage 1 shortfall. Generator prompt v3. Four generators run in parallel; each batch then goes to its own judge (v2) and attorney reviewer.
- All four generators stopped mid-run on the plan's session limit (HTTP 429, reset 21:00 Tashkent). Work so far was kept: batch-02a had 25 items written, 02b to 02d none. After the reset the same agents were resumed, not restarted.
- batch-02a generated: 25 items, 0 check problems after one rewrite (s2-a17 at 62%). Corpus findings from the generator: `lex-3838687` (Узчармсаноат benefits) expired 1 Jan 2023 and was changed by УП-6011 (`lex-4861560/part-2/p-18`); `lex-3020219` (foreign-investment tax benefits) is marked in force but the Tax Code art. 471 to 474 now sets different taxes and terms; `lex-3056981` p-4 was amended and p-5 repealed; `lex-5980252` (processing decree, 2022) conflicts with Customs Code art. 70, 71, 75 (generator avoided those points); `lex-2989936/pril-1/p-1` repeats text, `lex-3765553/main/p-3` starts at "б)". Several items about expired benefits are phrased in the past tense; their value is for the review to decide.
- batch-02c generated: 25 items, 0 check problems (about 205,000 agent tokens). Corpus findings: `lex-1912510` (route list, 2011) is repealed by `lex-7761056/pril-8/p-1` from 2026-01-10 but has status unknown and still comes up in searches; `lex-6334883` has parts repealed by No. 55 of 2025 and an inserted point 3¹ (late-delivery fees); `lex-2815342` (2015) ties fees to the minimum wage and uses old agency names; Customs Code art. 340 and `lex-7180781/pril-1/p-18` differ on whether a deposit refund needs an application; the 15 USD tinted-glass fee appears in both `lex-4084526` and `lex-3827326`; `lex-7761056` appendix IDs (pril-N) do not match its "ПРИЛОЖЕНИЕ № N" numbers.
- Pacing rule from the owner (12 Nov): at most 2 agents at a time; stop and notify near 80% of the 5-hour window. Proxy used: about 1.2 million agent tokens since the last reset (the first window ran out near 1.5 million).
- batch-02b generated: 25 items, 0 check problems (about 228,000 agent tokens). Corpus findings: `lex-6266709` (water and drinks marking) gives two start dates (1 Jul 2023 in pril-7/p-7, 1 Mar 2024 in main/p-2) and has gaps (pril-5/p-10 ends after "б", pril-7/p-3 to p-5 missing); batteries (8507) have different marking dates in `lex-5936141` and `lex-5118476`; `lex-5936141` has missing and split пункты (main p-6 to p-11, pril-5/p-18) and keeps an outdated annex copy; `lex-2336047` is the 2014 state-language labelling rule, not digital marking.
- batch-02d generated: 25 items, 0 check problems after one rewrite (s2-d19 at 64%) (about 230,000 agent tokens). Corpus findings: the tariff table `lex-3802366/pril-1` has footnote stars that do not match its footnotes, and footnote * (0% until 1 Jan 2026) has expired; `lex-6235548` sets lower brand-register rates that overlap the tariff; `lex-3133239` and `lex-5941961` accept different document languages; `lex-7357270` (fee rates 2025) has no status or date; `lex-1504698` (2009 rates) is repealed but ranks high in search.
- Search weakness found by generator 02d: keyword search never surfaced `lex-4585744` (unified customs payment, 30% but not less than 3 USD/kg). Cause, measured: the any-word (OR) query lets long tariff tables score above 1.0 while the short exact пункт scores 0.21; length normalisation (ts_rank_cd 1, 2, 8, 16) did not fix it; ё/е was ruled out. An all-words query ranks the right пункт 1st or 2nd when it matches. Fix in `golden_tools`: all-words hits first, then any-word hits; candidates for 02a to 02d rebuilt. The RAG system's own keyword search has the same weakness; recorded as a retrieval improvement to measure after v1.0.
- Usage since the 21:00 reset: about 861,000 agent tokens (four generators, counted in full). Next: judges for 02a and 02b, then stop near the 1.2 million line.
- Judge batch-02a: 21 pass, 4 fail, citations added on 7 items. Fails: s2-a05 states a superseded ban as current law (Tax Code art. 471-472 now apply); s2-a15 misses the 30-day compliance report and reconciliation act in the 2025 processing regulation `lex-7711036`; s2-a16 and s2-a18 are not "not found" (overstay fee 1 БРВ per day in `lex-7357270/pril-2/p-2`; yield norms set by the processor, Customs Code art. 76). New current-law documents found outside the candidates: `lex-7711036` (processing regime, 2025), `lex-3160012` (special economic zone tiers).
- Judge batch-02b: 18 pass, 7 fail, citations added on 9 items. Fails: s2-b06 and s2-b14 miss required steps or overstate (remarking report to Asl belgisi; Customs Code art. 95 allows marking on a customs warehouse); s2-b18 and s2-b19 are not "not found" (service price set by contract, `lex-5205248/pril-2/p-97`; 14x14 mm minimum, `lex-5936141/pril-5/p-30`); s2-b21 has one answer (art. 95), not a clarification; s2-b22 and s2-b25 depend on the known date conflicts between `lex-5936141`, `lex-6266709` and `lex-5118476`/`lex-7468249`. `lex-5936141` is cut off after main/p-5, so main/p-6 to p-11 could not be checked.
- Paused at about 1.36 million agent tokens since the 21:00 reset (judges 02a about 265,000, 02b about 238,000), past the 1.2 million line. Remaining for Stage 2: judges 02c and 02d, attorney reviews 02a to 02d, finalize.
- Judge batch-02c: 21 pass, 4 fail, citations added on 10 items. Fails: s2-c05 (documents must be presented at departure and destination posts, pril-1/p-16, p-22); s2-c10 and s2-c24 depend on the deposit-refund conflict (`lex-7180781` p-18/p-20 vs Customs Code art. 340, 341); s2-c15 misses mandatory steps (INN and bank details, deposit at least 5 days ahead). Cross-document restatements added: Licensing Law `lex-5511900` art. 28, 29; Customs Code art. 265; `lex-7357270/pril-2/p-2` (late-delivery fees); `lex-3827326/main/p-2` (tinted-glass fee). F items held: no receipt validity, no parking minimum, no scanning fee, no insurance sum in the corpus.
- Token cost per batch, measured: generator 69k to 230k, judge 119k to 265k, attorney 102k to 162k; about 20k to 28k per question across the three roles. Remaining 270 approved questions estimated at 7 to 7.5 million agent tokens.

- Judge batch-02d: 23 pass, 2 fail, citations added on 6 items (four add the Customs Code article that repeats the rule: art. 201, 306, 307, 308). Fails: s2-d17 and s2-d19 are not "not found" (off-hours fee exemption for automatic declarations in `lex-7357270`; 30% export duty on raw hides in `lex-7432084`, УП-47 of 2025).

Stage 2 review
- batch-02a (attorney): kept 12, fixed 5, dropped 8; judge agreement 16/25. Dropped: five Узчармсаноат items (benefits ended 1 Jan 2023 and were rewritten by УП-6011 from Oct 2020), s2-a05 (founder-payout ban only in the 2016 Положение; Tax Code art. 472 silent), s2-a12 (3-year cap in ПП-3756 overtaken by УП-101 p-9г: since 1 Jul 2022 duty benefits only by law), s2-a18 (asks for a yield figure no document gives). Fixed: s2-a16 turned from F into D (overstay fee 1 БРВ per day, capped at import payments). Lesson: documents whose benefits have expired produce mostly unusable items; Stage 3 seeds avoid them.
- Usage, second window: judge 02d about 234,000 and review 02a about 219,000 agent tokens.
- Reviews 02b and 02c stopped on the plan's session limit (429, reset 02:00 Tashkent, 12 Nov). Cause: the new session's token tally started at 0 while the window was already part-used, so the 1.2 million stop line was never reached. Rule fixed: count from the reset time in the last limit message. Both reviewers resumed at 06:43; window tally starts at the 02:00 reset.
- batch-02b (attorney): kept 15, fixed 7, dropped 3; judge agreement 19/25. Dropped: s2-b19 (question ambiguous), s2-b22 and s2-b25 (depend on conflicting marking dates). Fixes: s2-b18 F to A (service price set by contract), s2-b21 G to C (Customs Code art. 95 allows marking on a customs warehouse for any goods). Legal notes: drinks have three start dates in force (1 Oct 2022, 1 Mar 2024, 1 Aug 2024 for cans); appliances have group dates against one date for all codes; batteries have three treatments; fertiliser dates depend on a pilot with no final decision in the corpus.
- batch-02c (attorney): kept 20, fixed 2, dropped 3; judge agreement 24/25. Dropped: s2-c05 (transit regulation `lex-6334883` p-10 against p-16, p-22 on re-presenting E-archive documents), s2-c10 and s2-c24 (deposit refund conflict: automatic in `lex-7180781` against on application in Customs Code art. 340, 341). Fixed: s2-c07 (Licensing Law art. 29, `lex-5511900`, adds a fifth refusal ground), s2-c15 (three missing deposit steps). Legal notes: narcotics transit permit fee still in minimum wages (`lex-2815342` pril-11/p-14); no fee for an inspection-complex scan anywhere in the corpus.
- Usage, window from 02:00 reset: review 02b about 187,000 agent tokens (resumed part only), review 02c about 199,000.
- batch-02d (attorney, about 164,000 agent tokens): kept 19, fixed 4, dropped 2; judge agreement 21/25. Dropped: s2-d12 (off-hours conflict: `lex-5343844` fixes 18:00 to 09:00, `lex-7357270` item 3 from 1 Jan 2026 ties it to approved schedules), s2-d17 (corpus answers only partly). Fixed: s2-d14 (Customs Code art. 247 free premises, per-officer hourly fee, 2x БРВ at weekends), s2-d19 F to D (raw hides export duty 30%, cattle and horse hides not less than 300 USD/t, `lex-7432084`), s2-d20 (clarifying question adds electric 0% and new hybrid 15%), s2-d25 (display modules under heading 8524, still 5%). Legal note: car rows in tariff `lex-3802366/pril-1` carry footnote marks that do not match the printed footnotes; no item should quote an exact car rate from it.

Stage 2 result
- Generated 100, final 84 (kept 66, fixed 18, dropped 16).
- Judge agreement by batch: 02a 64%, 02b 76%, 02c 96%, 02d 84%; overall 80/100 = 80%. Low batches are the ones with expired or conflicting law (02a benefits, 02b marking dates); the judge passes items whose cited text is correct but no longer current or contradicted by another act. Planned: judge v3 adds a currency-and-conflict check for Stage 3.
- Drops: 13 of 16 come from expired law or conflicting acts. Planned: generator v4 gets the known list of expired and conflicting documents so it avoids them.
- Dataset total: 130 final items (Stage 0 15, Stage 1 31, Stage 2 84).
- Usage, window from 02:00 reset: about 550,000 agent tokens counted for Stage 2 reviews.

## Stage 3: whole corpus (12 Nov 2026)

Decisions
- The dataset is correct as of 12 November 2026, as the corpus states the law. No outside documents.
- Known corpus issues collected in `prompts/known_issues.md` with a policy: conflicts are not written; a rule ended by its own date is allowed as a deliberate item, at most one per batch; a replaced rule is answered from the newer act.
- Prompts: generator v4 (reads known_issues), judge v3 (new check `current`), reviewer v2 (reads known_issues).

Seed plan (`golden_tools plan`, written to `plan-stage3.jsonl`)
- Targets of 400 minus the 130 final items, minus about 40 reserved for real questions (A 15, D 10, E 10, F 5): A 61, B 41, C 24, D 11, E 17, F 32, G 20, H 24 = 230 generated items.
- Documents: all not repealed, not already seeded (30), not in the ended table (10). Each gets seeds in proportion to the square root of its пункт count (largest remainder), seed пункт drawn at random (fixed seed 3). B and E only on documents with several пункты.
- Result: 230 items over 194 documents (167 with one seed; the Tax Code gets 5, the Administrative Code 4), 10 batches of about 25.

## First score: system v0 on the 130 final items (12 Nov 2026)

- `eval/score.py` runs each item through the real graph (in-memory chat memory, nothing written to the app's tables) and reports status accuracy, citation precision, recall and F1, and retrieval recall@8. F1 counts 0 when the status is wrong; F and G score 1 when the status is right.
- Cost measured: 1,123,102 input + 24,235 output tokens on gpt-4.1-mini = $0.488, $0.0038 per item; about 3.5 s per item. Results in `eval/runs/score-v0-130.jsonl`.

| type | n | status | prec | recall | F1 | retr@8 |
|---|---|---|---|---|---|---|
| A | 24 | 0.75 | 0.17 | 0.15 | 0.15 | 0.15 |
| B | 19 | 0.68 | 0.18 | 0.07 | 0.09 | 0.08 |
| C | 16 | 0.88 | 0.24 | 0.20 | 0.22 | 0.24 |
| D | 19 | 0.68 | 0.21 | 0.20 | 0.21 | 0.23 |
| E | 13 | 0.85 | 0.37 | 0.21 | 0.25 | 0.22 |
| F | 11 | 0.64 | 0.64 | 0.64 | 0.64 | |
| G | 12 | 0.00 | 0.00 | 0.00 | 0.00 | |
| H | 16 | 0.69 | 0.44 | 0.36 | 0.38 | 0.36 |
| all | 130 | 0.67 | 0.26 | 0.21 | 0.22 | 0.21 |

Reading
- Retrieval is the bottleneck: of 107 items with gold citations, the top 8 hold a gold пункт for 38 and a gold document for 74. The system often finds the right law but the wrong пункт.
- 27 answerable items came back "not found", mostly because no gold пункт was retrieved.
- Clarification never fires: 0 of 12 type G items; 11 got a direct answer.
- Not-found questions: 7 of 11 right; 4 got an invented answer.
- Not yet split into train and test, and the dataset is 130 of 400: a baseline, not the final number.

Stage 3 generation, batch-03b (generator v4, about 126,000 agent tokens)
- 24 items, 1 plan line skipped (s3-b20: `lex-3403514` has no usable pair of пункты left; replaced or conflicting). 17 of 24 re-seeded within the same document, mostly away from implementation clauses, references and repealed lists. Check: 0 problems after one rewording (s3-b16 at 80% overlap).
- The generator applied known_issues and found four new conflicts, added to `prompts/known_issues.md`: dangerous-goods transit permit (`lex-31497` vs `lex-249633`), quarantine permit suspension (`lex-3540097` p-29 vs p-39), phytosanitary certificate deadline (1 vs 5 working days), export invoice prepayment (`lex-3403514` vs `lex-4213594`).
- Candidates: 496 seed-document пункты + 282 hits. Judge v3 started.

Stage 3 generation, batch-03a (generator v4, about 244,000 agent tokens)
- 25 items, none skipped, 8 re-seeded within the same document. Check: 0 problems on the first run.
- Three more conflicts added to `known_issues.md`: dangerous-goods transit permit term (90 vs 30 days), e-commerce export threshold (3,000 vs 5,000 USD), body that issues cultural-property export certificates.
- `lex--7853169` (negative ID) is a real lex.uz document, in force.
- Usage since the 02:00 reset: about 920,000 agent tokens counted, plus judge 03b running. Judge 03a waits for the next window.

Stage 3 judging, batch-03b (judge v3)
- 14 pass, 10 fail; citations added on 5 items (two restate the rule in a newer act: `lex-7080176/part-26/p-82`, Licensing Law art. 30).
- Fails: missing conditions or steps found elsewhere (s3-b10, b14, b17, b19, b23), ambiguous (b06, b21), wrong type (b04: conditions, not procedure), replaced law (b09 repealed annex, b11 SEZ Law 2020). The new `current` check fired on 2 items.
- Fail rate 42%, up from 20% in Stage 2: whole-corpus seeds are small, older documents whose rules were restated or limited elsewhere; the generator reads one of about 22 documents at a time.
- Judge 03b: about 282,000 agent tokens. Window since the 02:00 reset: about 1.2 million counted; paused at the stop line.
- Decision (owner): about 12 documents per generator instead of 22, so each document is read more carefully. Plan lines of batches 3 to 10 re-numbered into batches 3 to 15 of 12 documents (10 to 17 items each); seeds and types unchanged. Batches 1 and 2 (03a, 03b) stay as they are.

Stage 3 review, batch-03b (attorney v2)
- Kept 12, fixed 9, dropped 3; judge agreement 17/24. Dropped: s3-b09 (exception exists only in a 2016 drafting plan; `lex-3470834` main/p-2 missing), s3-b14 (deferral covers only listed enterprises, long ended), s3-b19 (instruction to the Ministry of Finance, not a cap). Fixed: s3-b11 rewritten from the SEZ Law art. 24 as type A; s3-b04 to type B; s3-b06 answer covers import and export declarations; missing steps and conditions added to b10, b13, b17, b23, b24.
- New entries in `known_issues.md`: border-crossing paid services (who may provide them), the УП-5215 gap and current ЕЭИСВО registration, the ozone-substance footnote.

Stage 3 judging, batch-03a (judge v3, about 329,000 agent tokens)
- 19 pass, 6 fail; citations added on 7 items (5 restate the rule in another act: Law on protective measures, permit passports, 2014 marking rules, Tax Code art. 19, ЕЭИСВО monitoring).
- Fails: wrong "not found" (s3-a07 six-month import ban in `lex-7080176`; s3-a22 CITES review times and fees), missing exemption (s3-a23 no permit payment for CITES imports), ambiguous or incomplete (s3-a05), replaced rule (s3-a08: 2011 experimental regulation, certificates now via «Единое окно»).
- Fail rate 24%, against 42% for 03b.
- Usage, window from about 12:16: review 03b about 219,000; judge 03a about 329,000.

Stage 3 review, batch-03a (attorney v2)
- Kept 19, fixed 1, dropped 5; judge agreement 24/25. All five drops are the judge's fails (s3-a05, a07, a08, a22, a23). Fixed: s3-a17 adds the current rule that the business enters contract data into ЕЭИСВО itself (`lex-4812424/main/p-1`). s3-a21 kept as type G (storage differs for narcotics, psychotropics, precursors).
- New entries in `known_issues.md`: wild-animal permit review term (15 vs 10 working days), CITES permit fees, `lex-1899503` replaced.
- Review 03a: about 202,000 agent tokens. Window tally about 750,000 plus generator 03c running.

Stage 3 generation, batch-03c (generator v4, 12 documents)
- 11 items from 14 plan lines; 3 skipped (`lex-3604605` only an ended exemption, `lex-3676962` every near miss answered elsewhere, `lex-3836280` courier flow replaced in 2025); 7 re-seeded. Check: 0 problems.
- New entries in `known_issues.md`: courier flow replaced, prior-information rules restated, `lex-3604605` ended, craft export certificate conflict.
- Generator 03c: about 345,000 agent tokens for 11 items (31,000 per item, against 10,000 for 03a and 5,000 for 03b): reading 12 documents in full costs more, not less. Window tally about 1.1 million; paused.

Stage 3 judging, batch-03c (judge v3)
- 11 pass, 0 fail; citations added on 5 items (four add the newer act that restates the rule: `lex-5592820`, `lex-5429990`, `lex-4673989`, `lex-4213594`). First batch with no fails: the generator read each of its 12 documents in full and checked the Codes.
- Cost test running in parallel: generator 03d (12 documents) without the full-reading instruction.
- Judge 03c: about 220,000 agent tokens. Window tally from the last continue: about 220,000 plus 03d generator and 03c review running.

Stage 3 review, batch-03c (attorney v2)
- Kept 8, fixed 3, dropped 0; judge agreement 9/11. Fixed: s3-c04 (extremist materials are recognised by a legal procedure; adds st-3, type A to B), s3-c07 (adds the air documents due on arrival, Customs Code st-18/p-3), s3-c11 (the customs committee keeps the register; how an exporter leaves it).
- Batches 03a to 03c: 60 items generated, 52 final (03a 20, 03b 21, 03c 11). Dataset total 182.
- Review 03c: about 175,000 agent tokens.

Stage 3 generation, batch-03d (generator v4, 12 documents, without the full-reading instruction; cost test)
- 12 items from 12 plan lines, none skipped, 11 re-seeded. Check: 0 problems. About 280,000 agent tokens, 23,000 per item (03c with full reading: 31,000).
- New entries in `known_issues.md`: inspection act storage conflict; `lex-4294054` restated by `lex-7816457`; `lex-4396721` VAT rule and `lex-4117764` SEZ approval overtaken.
- Judge 03d stopped on the session limit (429, reset 17:10). Cause: the tally was restarted at a later "continue" inside the same window (opened 12:10); real use in that window was about 1.6 million. Rule fixed: a window lasts 5 hours from first use after a reset. Judge resumed 17:12; new window tally starts 17:10.

Stage 3 judging, batch-03d (judge v3)
- 7 pass, 5 fail; citations added on 4 items. Fails: replaced by 2025 acts (s3-d01 SEZ land via `lex-7420301`, s3-d04 hides export fee replaced by УП-47 duty), internal clause or renamed ministry (s3-d02), answer restates an overtaken rule (s3-d08), not a customs question (s3-d09).
- Cost test result: full reading 31,000 generator tokens per item, 0% fails (03c); normal reading 23,000, 42% fails (03d). Full reading is cheaper per approved item. Generator prompt v5 makes it a rule.

Stage 3 review, batch-03d (attorney v2)
- Kept 4, fixed 2, dropped 6; judge agreement 10/12. Dropped: s3-d01, d04 (replaced in 2025), d02 (internal clause, renamed ministry), d06 (border vet post treats vehicles and the owner pays, but no amount: no single status), d09 and d11 (not customs questions). Fixed: s3-d05 (2025 risk-management wording), s3-d08 (answer rewritten from Tax Code art. 237).
- 03d confirms the cost test: without full reading, 6 of 12 items final.
- Review 03d: about 124,000 agent tokens. Window from 17:10: about 225,000 plus generator 03e running.

Stage 3 generation, batch-03e (generator v5)
- 16 items from 17 plan lines; 1 skipped (`lex-4634625`, alcohol retail permits replaced); 10 re-seeded, mostly Tax Code seeds moved to import VAT and excise articles. Check: 0 problems.
- Two new conflicts added: interest on deferred import VAT, fee for fruit and textile export certificates.
- Generator 03e: about 125,000 agent tokens (7,800 per item with full reading). Window from 17:10: about 350,000 plus generator 03f and judge 03e running.

Stage 3 generation, batch-03f (generator v5)
- 13 items from 13 plan lines, none skipped, 8 re-seeded. Check: 0 problems after one rewording (s3-f07 at 62%).
- New entries in `known_issues.md`: research-equipment and road-construction benefits in `lex-4861560`, SEZ «Термез» area and term, its 2020 charter, the dangling p-24¹ reference.
- Generator 03f: about 319,000 agent tokens (24,500 per item). Window from 17:10: about 670,000 plus judges 03e and 03f running.

Stage 3 judging, batch-03e (judge v3)
- 9 pass, 7 fail; citations added on 4 items. Fails: not customs (s3-e10 domestic profit tax, e15 court appeal, e16 VAT on IT services), incomplete (e04 certificate handed over in person; e08 exemption only for contracts with the foreign investor; e09 Customs Code art. 329-330 deferral rules), naming conflict (e01 assay body).
- Three of seven fails come from general-law seeds (Tax Code, court fees). Generator prompt rule 1 now requires an import, export, transit or border angle.
- Judge 03e: about 220,000 agent tokens. Window from 17:10: about 890,000 plus judge 03f running.

Stage 3 judging, batch-03f (judge v3)
- 7 pass, 6 fail; citations added on 3 items (two add the Customs Code article that repeats the rule: art. 338, 177). Fails: not customs (s3-f01 domestic precursor transport, f02 SEZ farmland), listed conflicts the generator itself had reported (f04 «Термез» area, f05 certificate fee), ambiguous (f08 three time limits in one пункт), possibly ended benefit (f10: duty benefits only by law since 1 Jul 2022; left to the reviewer).
- The judge reports the `search` command often returns generic hits and did most cross-checks by reading full documents.
- Judge 03f: about 160,000 agent tokens. Window from 17:10: about 1.05 million; paused.

Stage 3 review, batch-03e (attorney v2)
- Kept 9, fixed 2, dropped 5; judge agreement 15/16. Dropped: s3-e01 (new conflict: body notified of jewellery trade), e08 (exemption covers foreign-investor staff, not a joint venture), e10, e15, e16 (not customs). Fixed: s3-e04 (quarantine inspection and certificate handed over in person, pril-10 cited), s3-e09 (rewritten on Customs Code art. 329-330 and the VAT deferral Положение; Tax Code st-100 removed).
- Review 03e: about 154,000 agent tokens.

Stage 3 review, batch-03f (attorney v2)
- Kept 7, fixed 2, dropped 4; judge agreement 11/13. Dropped: s3-f01, f02 (not customs), f04, f05 (listed conflicts). Fixed: s3-f07 (storage on annulment covers released goods, Customs Code art. 177 governs), s3-f08 (all time limits of the пункт). Kept against the judge: s3-f10 (УП-101 limits new benefits only; ПП-916 benefit not cancelled).
- Review 03f: about 115,000 agent tokens. Window: about 270,000.

Embedding and chunking check (branch embed-large, PR #1)
- Golden items do not depend on the embedding model: generators, judges and reviewers read whole documents. Chunking matters, because citation IDs come from the chunker.
- Row-level IDs for long table annexes tried and reverted: retrieval-only gold пункт in top 8 fell from 54 to 43 of 154. 43 annexes stay one citation each; 27 golden items cite a whole annex. 19 row remaps parked in `remap.jsonl`, unused.
- text-embedding-3-large: gold пункт in top 8 54 to 98 of 154 (retrieval only); full run on 130 items status 0.68 to 0.84, F1 0.29 to 0.47.
- All 188 items final before 03e are now used in experiments and go to train in the split.

Stage 3 generation, batch-03g (generator v5)
- 13 items from 14 plan lines; 1 skipped (`lex-4966445`, licensing decree with no customs angle, annexes Uzbek-only); 7 re-seeded (headings, implementation clauses, form tables). Check: 0 problems.
- known_issues: conformity-assessment list replaced (`lex-5249376/pril-2`), УП-6044 restated; gaps on fumigation, lab expertise and marking fees.
- Generator 03g: about 353,000 agent tokens.

Stage 3 generation, batch-03h (generator v5)
- 13 items from 14 plan lines; 1 skipped (`lex-5313465`, customs audit regulation repealed by `lex-7816457` from 8 Feb 2026, still marked in force); 9 re-seeded. Check: 0 problems.
- known_issues: 4 ended or replaced (`lex-5313465`, «Термез» visa-free stay, `lex-5500359` contract types, `lex-5429990` pilots), 2 conflicts («Термез» duty-free goods, prior information with a preliminary declaration), 2 gaps.
- Generator 03h: about 303,000 agent tokens. Window: about 1.03 million; paused before judges 03g and 03h.

Stage 3 judging, batch-03h (judge v3)
- 13 pass, 0 fail; citations changed on 7 items (old and new wording cited where they agree, e.g. prior information 2018 and 2021; s3-h14 moved to the 2025 rewrite `lex-7387486/pril-1/p-1`).
- Flag for review: s3-h13 reimport from «Термез», `lex-6921780/main/p-2` read as covering goods bought in the centre only.
- Judge 03h: about 198,000 agent tokens.

Stage 3 judging, batch-03g (judge v3)
- 13 pass, 0 fail; citations added on 4 items (same rule restated in the Положение, the border-post regulation, Customs Code art. 348, the 2025 sanitary regulation).
- Flag for review: s3-g08 import-permit list (`lex-5179158/pril-9`) excludes handheld radios at 26965-27860 kHz, 5 W or less.
- Judge 03g: about 196,000 agent tokens.

Stage 3 review, batch-03g (attorney v2)
- Kept 12, fixed 1, dropped 0; judge agreement 12/13. Fixed: s3-g08 (import permit only for equipment on the `pril-9` list; low-power handheld radios exempt; the permit gives no right to use frequencies).
- Review 03g: about 137,000 agent tokens.

Stage 3 review, batch-03h (attorney v2)
- Kept 10, fixed 3, dropped 0; judge agreement 11/13. Fixed: s3-h04 (schema `lex-5336511/pril-2` cited), s3-h08 (answer names the limits that exist: 60-day term, declared quantity), s3-h13 (Customs Code recapture of export benefits on reimport, art. 58, 105, 111).
- Review 03h: about 165,000 agent tokens. Window: about 1.73 million plus generator 03i running.

Stage 3 generation, batch-03i (generator v5)
- 14 items from 14 plan lines, none skipped; 3 re-seeded (repeal clauses, preamble). Check: 0 problems.
- Stopped once on the session limit (reset 11:20) and resumed from its saved work.
- known_issues: `lex-5788310` repealed in 2026; conflicts on lost seal certificates, conditional customs value deadlines, tariff quota allocation; Air Code body name gap.

Stage 3 judging, batch-03i (judge v3)
- 10 pass, 4 fail. Fails: s3-i02 (tint rule amended, rear side windows need no permit), s3-i06 (new conflict: transit delivery confirmation 30 minutes vs 3 hours), s3-i08 (type A, not C), s3-i11 (listed conflict, tariff quota allocation). Citations added on 2 items.
- known_issues: 2 conflicts (tinting, transit confirmation), gap (Customs Code art. 278-280 missing).
- Judge 03i: about 188,000 agent tokens. Window from 11:20: about 250,000 (03i generator resume plus judge).

Stage 3 review, batch-03i (attorney v2)
- Kept 10, fixed 1, dropped 3; judge agreement 14/14. Dropped: s3-i02, i06, i11 (listed conflicts: tinting, transit confirmation, tariff quota). Fixed: s3-i08 (type C to A, Code art. 55 removed). Note: s3-i10 (G) follow-up for the general case touches the conditional customs value conflict.
- Review 03i: about 111,000 agent tokens.

Stage 3 generation, batch-03j (generator v5)
- 16 items from 16 plan lines, none skipped; 10 re-seeded (repeal lists, internal clauses, no customs angle). Check: 0 problems.
- Unverified generator note for the judge: after-hours applications counted on receipt (`lex-5871129/pril-1/p-4`) vs next working day (`lex-5870217`).
- Generator 03j: about 129,000 agent tokens. Window from 11:20: about 490,000 plus judge 03j and generator 03k running.

Stage 3 judging, batch-03j (judge v3)
- 13 pass, 3 fail. Fails: s3-j01 (decision itself costs 75% of БРВ), s3-j13 (new conflict: Customs Code art. 296 vs УП-101 on the basis for duty benefits), s3-j16 (warehouse representative liable for parcels held for customs, `lex-7816457/pril-16/p-63`). Citations added on 2 items.
- known_issues: preliminary-decision fee gap corrected; 2 conflicts added.
- Judge 03j: about 230,000 agent tokens. Window from 11:20: about 720,000 plus generator 03k running.

Stage 3 generation, batch-03k (generator v5)
- 14 items from 14 plan lines, none skipped; 8 re-seeded (internal clauses, blank forms, intro). Check: 0 problems.
- known_issues: conflicts on tax-free refund deadline and veterinary permit timing; notes on `lex-6201435` benefit basis and IFI import VAT deferral.
- Generator 03k: about 291,000 agent tokens. Window from 11:20: about 1.01 million plus review 03j running; judge 03k waits for the next window.

Stage 3 review, batch-03j (attorney v2)
- Kept 12, fixed 4, dropped 0; judge agreement 14/16. Fixed: s3-j01 (decision fee added), s3-j09 (staff qualification certificates since 1 Oct 2025), s3-j13 (narrowed to Cabinet resolutions: no under every act, ПП-3756 p-2 cited), s3-j16 (warehouse representative liability added).
- Review 03j: about 123,000 agent tokens. Window from 11:20: about 1.13 million; paused until 16:20.

Stage 3 generation, batch-03l (generator v5)
- 14 items from 15 plan lines; 1 skipped (`lex-67268`, 1997 Customs Service Law, no G case, st-7 overtaken by Customs Code art. 351); 5 re-seeded. Check: 0 problems.
- Stopped once on the session limit, resumed. known_issues: SEZ land auction overtaken (`lex-6598337`), `lex-67268` st-7, excise stamp size gap.

Stage 3 judging, batch-03k (judge v3)
- 11 pass, 3 fail. Fails: s3-k01 (missing lab and decision steps), s3-k04 (new conflict: storage price at Божхона-сервис warehouses), s3-k12 (missing veterinary conclusion, storage check, post-import inspection). Citations added on 7 items.
- Stopped once on the session limit, resumed.
- Judge 03k: about 245,000 agent tokens. Generator 03l: about 326,000.

Stage 3 review, batch-03k (attorney v2)
- Kept 11, fixed 2, dropped 1; judge agreement 13/14. Dropped: s3-k04 (listed conflict, Божхона-сервис storage price). Fixed: s3-k01 (full certification steps, p-23 to p-47), s3-k12 (veterinary conclusion, storage check, post-import inspection; permit term left out).
- Review 03k: about 112,000 agent tokens.

Stage 3 judging, batch-03l (judge v3)
- 12 pass, 2 fail. Fails: s3-l03 (G not ambiguous: first submission, 10 working days), s3-l13 (certificate regime not named; coverage rule only under technical regulations). Citations added on 5 items (2025 amendments, resolution № 318 as `lex-337775`).
- Judge 03l: about 189,000 agent tokens.

Stage 3 review, batch-03l (attorney v2)
- Kept 12, fixed 2, dropped 0; judge agreement 14/14. Fixed: s3-l03 (G to A, first submission 10 working days), s3-l13 (answer covers both certificate regimes).
- Review 03l: about 107,000 agent tokens.

Stage 3 generation, batch-03m (generator v5)
- 12 items from 13 plan lines; 1 skipped (`lex-7182993`, procedure Uzbek-only); 8 re-seeded. Check: 0 problems. Noise on 4 items instead of 3; kept.
- known_issues: weighing-error conflict, 2024 restatement of the 5-day transit exit rule, `lex-7180916` defects.
- Generator 03m: about 302,000 agent tokens.

Stage 3 generation, batch-03n (generator v5)
- 13 items from 14 plan lines; 1 skipped (`lex-7656521`, WTO notification procedure not yet effective); 4 re-seeded. Check: 0 problems.
- known_issues: 2 ended or not yet effective, 2 conflicts (audit challenge deadline, processing permit term), 2 notes.
- Generator 03n: about 295,000 agent tokens.

Stage 3 judging, batch-03m (judge v3)
- 12 pass, 0 fail. Citation added on s3-m10 (`lex-4737514/main/st-39`, SEZ Law restates the benefit).
- known_issues: SEZ Law st-39 benefit limited to the processing regime since 1 Jun 2025 (`lex-7420301/main/p-12`, `lex-7452010/pril-1/p-3`).
- Flags for review: m10 (decree narrowing a Law benefit), m12 (art. 94 part 4 limited shelf life reading), m09 (`lex-7357270` status unknown); known_issues line on `lex-5871129/pril-25` may be wrong (foreign-carrier rates present in `lex-7180916/part-10/p-15`).
- Judge 03m: about 237,000 agent tokens.

Stage 3 judging, batch-03n (judge v3)
- 11 pass, 2 fail. Fails: s3-n05 (Appeals Council conclusion is advisory, `lex-7653000/pril-1/p-23`; binding route Customs Code art. 409⁵-409⁶), s3-n08 (follow-up has more consequences: `lex-7711036/pril-1/p-6` payment security, КоАО st-227⁴ and 227¹⁸ fines). Citations added on 4 items.
- known_issues: Appeals Council gives recommendations only.
- Flags for review: n03 (sulphur export duty start date), n09 (identical vs similar goods), n10 (Tax Code st-246 p-6 equipment list missing), n13 (type B vs E), n07 (2027 GMP and ISO 13485 dates).
- Judge 03n: about 240,000 agent tokens.

Stage 3 review, batch-03m (attorney v2)
- Kept 11, fixed 1, dropped 0; judge agreement 12/12. Fixed: s3-m12 (answer adds the art. 94 part 4 shelf-life exception and art. 98 removal term).
- Notes: m10 decrees set procedure, not a new bar on the SEZ Law; m09 `lex-7357270` treated as current; known_issues line on `lex-5871129/pril-25` corrected (foreign-carrier rates are in `lex-7180916/part-10/p-15`).
- Review 03m: about 147,000 agent tokens.

Stage 3 review, batch-03n (attorney v2)
- Kept 7, fixed 5, dropped 1; judge agreement 8/13. Dropped: s3-n10 (not type F: servers VAT-exempt via `lex-5445287/pril-1` item 450). Fixed: s3-n05 (Council advisory, art. 409⁵-409⁶ route), s3-n07 (ISO 13485 inspection at registration since 26 Feb 2026, `lex-7853907/pril-6/p-8`), s3-n08 (payment security, КоАО fines), s3-n09 (identical goods added), s3-n13 (type B to E).
- Notes: n03 УП-67 p-17 start date 20 Apr 2025 confirmed; known_issues kiosk VAT line corrected.
- Review 03n: about 188,000 agent tokens.
- Finalized 03m (12) and 03n (12); final total 312 items.

Stage 3 generation, batch-03o (generator v5)
- 9 items from 10 plan lines; 1 skipped (`lex-828392`, 1997 ГТК regulation replaced, new one Uzbek-only); 8 re-seeded (4 Administrative Code seeds without a customs angle, repeal and amending clauses). Check: 0 problems. Noise on 3.
- known_issues: `lex-828392` added to the ended table.
- Generator 03o: about 204,000 agent tokens.
- Candidates: 181 seed-document пункты + 119 hits.

Stage 4 plan (`plan-stage4.jsonl`, 13 Nov 2026)
- Target raised to 400, all generated: no real users, so the 40-item real-question reserve is dropped. Per-type targets: Stages 0-2 + Stage 3 plan + the old reserve (A 100, B 60, C 40, D 40, E 40, F 48, G 32, H 40).
- Gap after 03o (expected 322): 78. Plan lines = gap / 0.85 yield: A 23, B 11, C 6, D 14, E 14, F 13, G 7, H 4 = 92.
- Result: 92 items over 75 open documents; the tool made 7 batches, the last with 3 lines, merged into batch 6 by hand: 6 batches (04a-04f) of 12 to 19.

Stage 4 generation, batch-04a (generator v5)
- 5 items from 13 plan lines; 8 skipped (Uzbek-only texts, ended pharma VAT list, no customs angle, no procedure); 3 re-seeded. Check: 0 problems. Noise on 4 of 5.
- known_issues: ended pharma raw-material VAT list (`lex-1478438`, `lex-1583936`), spare-parts exemption ended 1 Jan 2016 (`lex-1856015/main/p-10`), 2011 export fee rates replaced (`lex-1861873/pril-2`).
- Yield 38%: the open documents are leftovers (Uzbek-only, ended, no customs angle). Stage 4 plan needs rework before 04b.
- Generator 04a: about 152,000 agent tokens.

Stage 3 judging, batch-03o (judge v3)
- 6 pass, 3 fail. Fails: s3-o04 (art. 297 p-8 exemption not shown to be a treaty-based measure; pril-3 item 12 lists customs benefits as monitored), s3-o06 (missing storage conclusion `lex-5871129/pril-42` and КМ № 330 import certificate and licence), s3-o08 (not F: УП-5177 `lex-3326423/main/p-3`, obligatory payments only in national currency). Citations added on 3 items.
- known_issues: УП-5177 national-currency rule read as covering fines; `lex-7904841/pril-1/p-3` treaty exclusion unclear for IFI projects.
- Flags for review: o08 (fine as obligatory payment), o03 (tax audit trigger scope), o09, o10 (st-227²⁰ vs 227²⁵), o07 (СВХ as a regime).
- Judge 03o: about 162,000 agent tokens.

Stage 3 review, batch-03o (attorney v2)
- Kept 5, fixed 3, dropped 1; judge agreement 6/9. Dropped: s3-o04 (treaty exclusion unclear). Fixed: s3-o06 (full ordered steps, КМ № 330 and storage conclusion), s3-o07 (fines do not simply add up, Admin Code st-34 part 2), s3-o08 (F to C: fines only in sums, `lex-3326423/main/p-3`, st-332).
- known_issues: st-227²⁰ vs st-227²⁵ exclusion, st-34 part 2.
- Review 03o: about 132,000 agent tokens.
- Finalized 03o (8). Stage 3 done: final total 320 items.

Stage 4 generation, batch-04b (generator v5, type changes allowed)
- 12 items from 15 plan lines; 3 skipped (`lex-2226589` ended vet-drug VAT list, `lex-245313` timber exemption conflicts with Code art. 296, `lex-2647221` nothing left after line 14); 7 re-seeded; 5 type changes (F to A, B to A, C to D, D to A, A to C). Check: 0 problems. Noise on 4.
- known_issues: `lex-2226589` ended; conflicts on online software export (`lex-2315578` vs `lex-4812424`) and timber duty exemption.
- Yield 80% with type changes allowed (04a: 38% without).
- Generator 04b: about 217,000 agent tokens.

Stage 4 judging, batch-04a (judge v3)
- 3 pass, 2 fail. Fails: s4-a04 (not realistic: one-off 2009 aircraft lease), s4-a10 (КМ № 213 `lex-759479/main/p-1` bans ethyl alcohol imports; "no permit" misleading). Citations added on s4-a11 (УП-6011 restatement, current regulation definitions).
- known_issues: `lex-1517809` ended; `lex-210545` treated as current; food-alcohol permit vs import ban.
- Judge 04a: about 138,000 agent tokens.

Stage 4 review, batch-04a (attorney v2)
- Kept 3, fixed 0, dropped 2; judge agreement 5/5. Dropped: s4-a04 (not realistic), s4-a10 (ethyl alcohol import unresolved: КМ № 213 ban vs permit under КМ № 275, not in the corpus).
- Review 04a: about 101,000 agent tokens. Finalized 04a (3); final total 323.

Stage 4 judging, batch-04b (judge v3)
- 8 pass, 4 fail. Fails: s4-b03 (not realistic, no usable consequence), s4-b05 (1997 УП-1831 benefits not current), s4-b07 (rests on the conflicted online-store regime), s4-b09 (grant project ended 2016). Citations added on 2 items.
- known_issues: `lex-2449067`, `lex-228518` ended; `lex-2135967`, `lex-2619560` treated as current; `lex-2315578` registry, `lex-2222067` footnote gaps.
- Judge 04b: about 206,000 agent tokens.

Stage 4 review, batch-04b (attorney v2)
- Kept 6, fixed 2, dropped 4; judge agreement 11/12. Dropped: s4-b03, b05, b07, b09 (as the judge). Fixed: s4-b06 (general invoice rule in the answer), s4-b13 (A to C, КМ № 127 `lex-2166788/main/p-5`).
- Review 04b: about 134,000 agent tokens. Finalized 04b (8); final total 331.

Stage 4 top-up plan (`plan-stage4-reuse.jsonl`)
- Yield on leftover documents: 04a 3/13, 04b 8/15 plan lines kept after review. Remaining 61 lines (04c-04f) expected to give about 34; total about 365.
- `golden_tools plan --reuse`: already seeded documents with at least 40 пункты that no item seeds or cites (raw and final), same sqrt weighting and 12 documents per batch.
- Quotas from the per-type gap after 04c-04f at 55% yield, divided by 0.85: A 10, B 5, C 1, D 8, E 6, F 6, G 3, H 1 = 40 lines over 39 documents; the tool made 4 batches, the last (3 lines) merged into batch 3: 04g-04i of 12, 13 and 15.

Stage 4 generation, batch-04c (generator v5, type changes allowed)
- 13 items from 18 plan lines; 5 skipped (replaced fee act, rollout schedules, corporate act, institutional act with an ended exemption); 11 re-seeded; 6 type changes. Check: 0 problems. Noise on 5.
- known_issues: 4 ended or replaced (`lex-3506753/main/p-9`, `lex-3603204/main/p-6`, `lex-3103832`, `lex-3090662`), wine and cognac export permit issuer gap.
- Generator 04c: about 239,000 agent tokens.

Stage 4 generation, batch-04g (generator v5, reuse plan batch 1)
- 12 items from 12 plan lines, none skipped; 8 re-seeded; 1 type change (g08 F to A). Check: 0 problems. Noise on 4.
- known_issues: 3 gaps (certification appeals review term, SEZ equipment commissioning deadline, wild-animal permit body renamed `lex-2485767/pril-10` vs `lex-5871129/pril-70`).
- Yield 100% on reused large documents (leftover documents: 38 to 80%).
- Generator 04g: about 224,000 agent tokens.

Stage 4 judging, batch-04c (judge v3)
- 11 pass, 2 fail. Fails: s4-c10 (permit and 3 hours only on signs of violation, `lex-3403514/main/p-2`), s4-c13 (exemption ended, but rice duty is 0% in `lex-3802366/pril-1`). Citations added on 3 items.
- known_issues: 2014 paper-blank wildlife permits overtaken by electronic issue; wine permit only on signs of violation.
- Judge 04c: about 203,000 agent tokens.

Stage 4 judging, batch-04g (judge v3)
- 11 pass, 1 fail. Fail: s4-g05 (missing hunting act basis `lex-5871129/pril-70` item 12 note 5, and written declaration through the red corridor, Customs Code st-162). No citation changes; no near-duplicates of existing items.
- known_issues: no minimum insurance amount for special-goods transit.
- Judge 04g: about 186,000 agent tokens.

Stage 4 review, batch-04c (attorney v2)
- Kept 7, fixed 5, dropped 1; judge agreement 12/13. Dropped: s4-c10 (permit and 3 hours only on signs of violation; ordinary term is Code art. 248). Fixed: s4-c03 (attachments), s4-c06 (electronic permit, `lex-5871129/pril-69`), s4-c09 (condition), s4-c12 (Tax Code art. 75), s4-c13 (rice duty 0%).
- known_issues: conflict on the explosives use permit issuer.
- Review 04c: about 148,000 agent tokens. Finalized 04c (12); final total 343.

Stage 4 review, batch-04g (attorney v2)
- Kept 11, fixed 1, dropped 0; judge agreement 12/12. Fixed: s4-g05 (hunting act basis, red corridor declaration st-162, electronic permit wording).
- Review 04g: about 141,000 agent tokens. Finalized 04g (12); final total 355.

Stage 4 generation, batch-04d (generator v5)
- 12 items from 15 plan lines; 3 skipped (`lex-3789823` replaced by `lex-7853907`, `lex-4634625` no customs angle beyond d12); 9 re-seeded; 7 type changes. Check: 0 problems. Noise on 4.
- known_issues: 2 ended or replaced, 2 gaps (IMEI registration, КМ 463 per-item norms).
- Generator 04d: about 215,000 agent tokens.

Stage 4 generation, batch-04h (generator v5, reuse plan batch 2)
- 13 items from 13 plan lines, none skipped; 8 re-seeded; no type changes. Check: 0 problems. Noise on 5.
- known_issues: duty-free shop liquidation term gap.
- Generator 04h: about 229,000 agent tokens.

Stage 4 judging, batch-04d (judge v3)
- 9 pass, 3 fail. Fails: s4-d04 (tobacco transit permit and deposit back since 1 Sep 2024, УП-84 `lex-7180781`), s4-d07 (no customs angle), s4-d10 (domestic pharmacy trade; st-165¹ fine falls on the pharmacy). Citation additions: d03, d08, d09, d15.
- known_issues: tobacco transit regime restored (`lex-3905767/main/p-1`); gap on personal-import allowance for potent medicines.
- Judge 04d: about 164,000 agent tokens.

Stage 4 judging, batch-04h (judge v3)
- 10 pass, 3 fail. Fails: s4-h03 (state fee due in proportion if the claim is rejected, `st-10/p-20`), s4-h08 (no customs angle), s4-h10 (ambiguity not real: civil aircraft, Air Code st-74). Citation changes on h01, h05, h06, h07, h09, h11, h12, h13. No near-duplicates of final items.
- known_issues: none added.
- Judge 04h: about 184,000 agent tokens.

Stage 4 review, batch-04d (attorney v2)
- Kept 7, fixed 2, dropped 3; judge agreement 10/12. Dropped: s4-d04, d07, d10 (as judge). Fixed: s4-d02 (3-day and 3-trips rule, commercial-quantity presumption), s4-d11 (Administrative Code st-56³ applies below the 10 g criminal threshold).
- Legal notes: no personal-import allowance for potent medicines in the corpus.
- Review 04d: about 136,000 agent tokens. Finalized 04d (9); final total 364.

Stage 4 review, batch-04h (attorney v2)
- Kept 6, fixed 5, dropped 2; judge agreement 11/13. Dropped: s4-h08, h10 (as judge). Fixed: s4-h01 (customs marks only for Uzbek carriers, st-263 p-4; documents filed with the tax return), s4-h03 (proportional fee if the claim is rejected, st-10 p-20), s4-h04 (p-89 exception replaces the diplomatic-mission one; A to B), s4-h11 (3-month video and movement records; A to B), s4-h12 (Customs Code st-227; both readings of the 10-day term).
- Legal notes: `lex-4733026`, `lex-5592820`, `lex-5179158` have status unknown and are treated as current.
- Review 04h: about 174,000 agent tokens. Finalized 04h (11); final total 375.

Stage 4 generation, batch-04f (generator v5)
- 14 items from 19 plan lines; 5 skipped (f09 ethyl alcohol unresolved; f12, f13 no customs angle; f18 2005 act with empty p-1; f19 Uzbek-only instruction). 10 re-seeded; 2 type changes (B to C). Check: 0 problems.
- known_issues: excise stamp price and issue deadline gap; ecology conclusion term for destruction gap; `lex-818472` leasing note; `lex-837838` treated as current.
- Generator 04f: about 246,000 agent tokens.

Stage 4 generation, batch-04i (generator v5, reuse plan batch 3)
- 15 items from 15 plan lines, none skipped; 9 re-seeded; 2 type changes (i01 B to C, i11 E to A). Check: 0 problems.
- known_issues: licence-check conflict, `lex-5870217` narrower than Law `lex-5511900/main/st-51`.
- Generator 04i: about 321,000 agent tokens.

Stage 4 judging, batch-04f (judge v3)
- 13 pass, 1 fail. Fail: s4-f17 (alcohol needs a conformity certificate, not a sanitary conclusion; `lex-5249376/pril-1`, `lex-7840540/pril-1/p-2`, `lex-7080176/pril-31/p-3`). Citation additions: f05 (`lex-7711036/pril-1/p-56`, `p-60`).
- known_issues: `lex-837838` line changed to unresolved, write no item.
- Judge 04f: about 231,000 agent tokens.

Stage 4 judging, batch-04i (judge v3)
- 12 pass, 3 fail. Fails: s4-i01 (КМ № 80 does not cover the international road-freight licence; КМ № 636 not in corpus), s4-i09 (resumption route p-51, p-52 left out; p-47 unclear), s4-i12 (G not needed: p-24 and p-25 give one conditional answer). Citation additions: i11, i14. No near-duplicates.
- known_issues: КМ № 80 scope; `lex-7080176/pril-20/p-47` ambiguity.
- Judge 04i: about 240,000 agent tokens.

Stage 4 review, batch-04f (attorney v2)
- Kept 8, fixed 3, dropped 3; judge agreement 11/14. Dropped: s4-f02 (0302 99 is fish offal in HS 2022; corpus table hides it), s4-f10 (same as s3-l08 turn 1), s4-f17 (as judge). Fixed: s4-f05 (customs fees still charged), s4-f08 (500 9 = 1 Jan to 19 Mar), s4-f11 (emergency plan p-26, hazardous-site registration p-32 а).
- Finalized 04f (11); final total 386.
- Review 04f: about 141,000 agent tokens.

Stage 4 review, batch-04i (attorney v2)
- Kept 10, fixed 4, dropped 1 (finalize count; the attorney's own report said 9 / 5); judge agreement 13/15. Dropped: s4-i01 (КМ № 80 does not cover the licence; only its p-59 answers the refusal part). Fixed: s4-i09 (resumption route p-51, p-52), s4-i12 (G to B, p-24 and p-25), s4-i07 (p-54: both Uzbek and importing-country rules; A to B), s4-i13 (p-131 forced access; no notice during оперативно-розыскные мероприятия).
- Finalized 04i (14); final total 400.
- Review 04i: about 175,000 agent tokens.

Split v1.0 (golden_tools split, seed 7)
- 400 final items: dev 217, val 69, test 114. Rule: the 188 experiment-used items (eval/golden/experiment-used.txt plus eval/score-*.jsonl) and every item sharing their exact group go to dev; other groups fill test and val whole, larger first, by type share. Checked: 0 used items in val/test, 0 groups across sides.
- test: A 31, B 17, C 14, D 12, E 10, F 15, G 7, H 8 (answered 92, not_found 15, clarification_needed 7). val: A 20, B 10, C 9, D 7, E 6, F 10, G 3, H 4.
- Known limit: val/test items may cite documents that dev items also cite (Customs Code is in 33 later items); per-document isolation would leave only 113 eligible items. Chosen by the user.
- test.jsonl sha256 05b2ea56f8091b4c4ae217b86bc30117515ca45f0baacc9de7436e3e83003fb1. Run test once, at the milestone; tune on dev, choose between finished candidates on val.

Stage 4 generation, batch-04e (generator v5, reserve outside the v1.0 split)
- 9 items from 12 plan lines; 3 skipped (e02 SEZ Termez rests on УП-4853, not in corpus; e08, e10 no customs angle). 7 re-seeded; 1 type change (e04 A to C). Check: 0 problems.
- known_issues: conflict on interest for 120-day deferrals (textile exporters, SEZ) vs Tax Code st-100; gap on the УП-228 5% export-shortfall rule.
- Generator 04e: about 209,000 agent tokens.
- Left unjudged as a reserve by the user: judge, review and finalize only when a v1.0 item needs replacing.
- split is now frozen: test.sha256 holds the test hash; later runs add new final items to dev only and refuse if test.jsonl changed. Re-splitting needs split --reshuffle.

Dev baseline on the v1.0 dev split (eval/runs/score-dev-baseline.jsonl, commit 303235c)
- 217 items, text-embedding-3-large + LLM reranker (pool 30, top 8). Cost $1.2250, $0.0056 per item.
- all: status 0.82, P 0.51, R 0.47, F1 0.46, retrieval recall@8 0.61.
- per type F1: A 0.61, B 0.55, C 0.40, D 0.63, E 0.43, F 0.25 (status 0.25), G 0.00 (status 0.00), H 0.53.
- G analysis: all 18 answered, none clarified. The clarify decision lives only in rewrite, before retrieval, and only for messages too vague to search. G questions are clear to search; they are ambiguous only against the law (the пункт branches on a fact the user did not give). The deciding пункт was retrieved in 13 of 18 and cited in 11. Of the 18 answers, about 6 list every branch (s2-d21, s2-a21, s3-c09, s2-b20, s1-a14, s3-a14), about 8 pick one branch or assume one, 4 come from wrong пункты after a retrieval miss (s0-12, s0-13, s2-a20, s3-b08).

Experiment exp/clarify-after-retrieve on dev (eval/runs/score-dev-clarify.jsonl, branch commit b721119)
- Change: Answer schema gets clarification; the answer prompt asks one question when the пункты branch on a fact the user did not state; after_generate routes to clarify.
- Run interrupted at 135 items (laptop away) and resumed; resume printed $0.4742 for the last 82 items, the first part's cost was not captured (about $0.78 at the same rate).
- all: status 0.78 (baseline 0.82), F1 0.47 (0.46), recall@8 0.60 (0.61).
- G: 2 of 18 clarified (baseline 0). F: status 0.25 to 0.50, 6 items moved from answered to not_found, as expected.
- 12 false clarifications on A-D and F items. Most only restate the question back ("Нужно ли ...?") instead of naming cases from the пункты.
- Verdict: not merged. Net loss on status and the clarifying questions are poor. Next try needs a stricter test: clarify only when the shown пункты state different rules for named cases and the question names none of them.

Experiment exp/clarify-v2, screen on 60 dev items (eval/runs/score-screen-clarify-v2.jsonl, branch commit 22eb322)
- Screen set: all 18 G, the 12 items v1 wrongly clarified, 30 random others (seed 7). Cost $0.3370.
- Change from v1: prompt only. Clarify only when the пункты state different rules for named cases the question leaves open; never ask the user to confirm their own question.
- Result (status / F1, baseline vs v1 vs v2): G 18: 0.00/0.00, 0.11/0.11, 0.00/0.00. v1-false 12: 0.92/0.42, 0.00/0.00, 0.92/0.37. random 30: 0.90/0.53, 0.90/0.58, 0.93/0.58. all 60: 0.63/0.35, 0.48/0.32, 0.65/0.36.
- v2 never clarified once. The strict rule removed the false clarifications and also every true one.
- Verdict: not merged, no full dev run. A prompt rule inside the answer step swings between over- and under-asking; clarify work paused. G is 18 of 217 dev items, so even a perfect G adds about 0.08 F1.

Retrieval analysis for B, C, E (baseline dev run; pool check cost under $0.01, embeddings only)
- Gold never reaching the final 8: B 38 of 92, C 51 of 81, E 82 of 127. Gold that reaches the 8 is almost always cited (B 9, C 4, E 6 retrieved but not cited).
- Hybrid pool of 30 on the raw question: of the missed gold, not in the pool at all: B 26, C 42, E 67. In pool rank 9-12: B 4, C 3, E 2. Reranker dropped from hybrid top 8: B 4, C 4, E 5.
- So a bigger TOP_K or a better reranker recovers little; the gold never becomes a candidate.
- E misses sit next to retrieved пункты (24 within 2 numbers in the same container); C misses are in other documents (3 within 2). About 55 misses across types are статьи or annexes without a пункт number.

Experiment exp/neighbours, dev sample of 106 items (eval/runs/score-screen-neighbours.jsonl, branch commit ce5c856)
- Change: after reranking, add the пункты within 2 numbers of the top 3 results (same document and container) to the answer context, about 7 extra per question. Cost $0.6242.
- Sample: all 76 B, C, E dev items plus 30 random others (seed 7).
- B+C+E (status, P, R, F1, recall@context), baseline vs neighbours: 0.97 0.59 0.43 0.47 0.51 vs 0.99 0.58 0.44 0.47 0.58. Others 30: F1 0.36 vs 0.38. All 106: F1 0.44 vs 0.45.
- Gold reaching the model rose (0.51 to 0.58), F1 did not: 28 gold newly in context, 13 of them cited; 31 neighbour пункты cited, 21 of them not gold. E precision fell 0.57 to 0.49.
- Verdict: not merged. Retrieval gain is real, but appending neighbours adds noise the answer step cites. Next idea: add neighbours to the reranker pool instead, so the reranker keeps only the useful ones in the 8.

Experiment exp/neighbours-rerank, same 106-item dev sample (eval/runs/score-screen-neighbours-rerank.jsonl, branch commit 101925a)
- Change: neighbours (±2) of the top 3 hybrid candidates join the reranker pool (about 42 instead of 30); the reranker still keeps 8. Cost $0.5833.
- B+C+E F1 0.47 (baseline 0.47), others 0.39 (0.36), all 106 F1 0.45 (0.44). Gold in the 8: 0.51, same as baseline: the reranker drops the neighbours it was given.
- Verdict: not merged. Neighbour work stops here: appended neighbours add noise, pooled neighbours get dropped.

Free retrieval tuning (eval/tune_retrieval.py; one-time $0.003 for 175 dev question embeddings, then plain SQL)
- 175 dev items with gold, raw question (no rewrite, no reranker). Macro recall of gold пункты in top 30 / top 8.
- today (50 per side, RRF k 60, keyword:vector 1:1): 0.636 / 0.425. Keyword only: 0.199 / 0.072. Vector only: 0.655 / 0.543.
- vector weighted up: 1:3 with 100 per side: 0.666 / 0.548; C 0.486 / 0.382 (today 0.447 / 0.288).
- per-document cap and documents-first: no gain (cap 3: 0.542 @30; top 8 docs: 0.645 @30).
- deeper pool, 1:3 n=100: @50 0.705, @100 0.761, @150 0.819. About a fifth of gold is not even in the top 150.
- The keyword side mostly adds junk at equal weight. Pool recall gain is modest (+0.03 at 30); order inside the pool improves a lot (+0.12 at 8).

Experiment exp/f-notfound, dev sample of 54 items (eval/runs/score-screen-f.jsonl, branch commit 3ca0d08)
- Change: one answer-prompt rule: answer only when a пункт states exactly what was asked for the same subject; a different fee or permit, a general rule or a related fact means found=false. Cost $0.3056.
- Sample: all 24 F plus 30 random others (seed 7). Bar set before the run: F status at least 0.50, others lose at most 2.
- F status 0.25 to 0.38 (3 more items right). Others 30: status 0.83, F1 0.60, unchanged, no item lost or gained.
- Verdict: below the bar, not merged. Paid runs are stopped until an idea is shown to work offline and the user approves it.

F error analysis (free): the 15 F items the F-fix run still answered
- 9 answer around the question (related facts, not the item asked), 4 apply a rule from a different situation, 1 states a fact no пункт contains (s3-g11 "оператор не взимает плату"), 1 has disputable gold (s2-a17, added to known_issues for attorney review).
- Cause: one call both decides found and writes the answer; with a related пункт in hand it writes something. Prompt rules move 3 of 18.

Proposal, not run (paid runs frozen): answer check after generate
- One short call with only the question and the written sentences: "Do these sentences state the specific item asked (amount, term, fee, permission, yes/no)? Answer yes or no." No: route to not_found. No пункты in the prompt, so it judges directness, not truth.
- Size: about 800 input tokens against about 12,900 per question today, so about +6% per question in production.
- Test cost: build it on exp/f-notfound and rerun the same 54-item sample. Rewrite, reranker and generate are already in the LLM cache from that run, so only the new check calls are paid: about 54 x 800 tokens, about $0.02.
- Pass bar, set before any run: F status at least 0.50 (12 of 24), the 30 others lose at most 1 correct status. Otherwise drop it.

Experiment exp/answer-check (on top of exp/f-notfound), same 54-item sample (eval/runs/score-screen-answer-check.jsonl, branch commit 483cf05)
- Change: after verify, one short call sees only the question and the sentences and says whether they state the asked item; if not, not_found.
- Cost $0.0061: rewrite, reranker and generate all came from the LLM cache, only the 54 checks were paid. Production adds about 1,000 tokens per answered question.
- F status 0.25 (baseline) / 0.38 (F rule) / 0.71 (check): 17 of 24. Others 30: status 0.83 / 0.83 / 0.73, F1 0.60 / 0.60 / 0.58. All 54 F1 0.44 / 0.50 / 0.63.
- Bar: F at least 0.50 passed; others lose at most 1 failed (3 lost: s2-d03, s3-c03, s3-a02). The 3 answers imply the asked item without stating it outright (no corrections allowed, so rewrite; who pays the courier). Not merged on this bar.
- v2 (branch commit 6dc1a13): the check also accepts answers that imply the asked item or give the rule that settles it. Cost $0.0087. F status 0.75 (18 of 24); others 30 status 0.77, F1 0.60 (baseline 0.83, 0.60); all 54 F1 0.67 (baseline 0.44). Lost 2 others, both two-turn follow-ups (s3-c03, s3-a02). Bar (lose at most 1) missed by one item; not merged.
- v3 (branch commit 0e184a5): the check also sees the user's own message, so a follow-up answered by a rule passes. Cost $0.0080. F status 0.67 (16 of 24); others 30 status 0.80, F1 0.60; all 54 F1 0.63. Lost 1 other (s3-c03). Bar met: F at least 0.50, others lose at most 1. Next before merge: full dev run.

Answer check v3, full dev run (eval/runs/score-dev-answer-check.jsonl, branch commit 0e184a5): stopped at 112 of 217
- OpenAI returned 429 "You have no credits remaining" at item 113. Cost of the 112 items not printed (the run died before the summary).
- On the 112 done (baseline vs check), status / F1: A 1.00/0.74 vs 1.00/0.74; B 0.93/0.48 vs 1.00/0.53; C 1.00/0.39 vs 0.89/0.40; D 1.00/0.52 vs 0.73/0.36; E 1.00/0.39 vs 0.91/0.42; F 0.20/0.20 vs 0.70/0.70; G 0/0 vs 0/0; H 1.00/0.47 vs 0.73/0.42; all 0.82/0.43 vs 0.79/0.47.
- Bar (F1 above baseline, status above baseline, no type but F drops more than 0.05 in status) already fails on these 112: status 0.79, D -0.27, H -0.27, C -0.11, E -0.09. The check rejects good D (numbers) and H (follow-up) answers far more often than the 54-item sample showed. Not merged.

## 14 Nov: answer check v4, follow-up turns skip the check (offline, $0)

Built on exp/answer-check. Simulated on the 112 saved dev rows: a rejected answer is restored from the baseline run when the rule skips the check (approximation: the baseline answer stands in for the pre-check answer).

| rule | status | F1 | D | F | H |
|---|---|---|---|---|---|
| baseline | 0.821 | 0.432 | 0.52 | 0.20 | 0.47 |
| v3 as run | 0.786 | 0.467 | 0.36 | 0.70 | 0.42 |
| v4: skip on follow-up turns | 0.821 | 0.476 | 0.36 | 0.70 | 0.49 |
| skip when a number is asked and given | 0.795 | 0.460 | 0.47 | 0.50 | 0.42 |

Kept the follow-up rule only. The number rule also lets 2 F answers through (s2-b17, s4-g09), so it is net worse. D stays hurt: s4-g10 (10 days, correct) and s2-a16 are rejected by the check; the rest of the D drop comes from the F prompt rule in generate.
Not proven: needs a paid run of the remaining 105 dev items plus the restored H items (blocked: no OpenAI credits, paid runs frozen).

## 14 Nov: why gold пункты are never retrieved (offline, $0)

Dev, 461 gold пункты, fused pool at depth 150: 120 are outside it (26%). All 120 exist in the database; only 7 are split into pieces, 3 are short.
- 79 of the 120 sit in a document already in the top 30; 67 have a sibling gold пункт from the same document that was found.
- By type: E 44, C 28, B 21, A 11, H 9, D 7. Multi-part questions dominate.
- Vector rank of a missed пункт: median 323 of 17,207.

In-document search (reserve slots for the best пункты by meaning inside the top documents), pool 30 with weights 1:3: 0.666 at best 0.678 (+3 inside top 3 docs, +5 inside top 3). Pool 50: 0.705 to 0.713. Too small to use.
Reason: inside its own document the missed пункт ranks 17th by meaning (median, 88 cases, documents of about 60 пункты); only 11 of 88 rank in the top 5. The question vector does not describe the пункт: a multi-part question is one vector, and the sub-part a пункт answers is diluted.
Next: search with each part of the question (split clauses, or sub-questions), then fuse. Splitting is free; embedding the parts costs about $0.002 for dev.

## 14 Nov: synonyms and rare words for keyword search (offline, $0)

eval/synonyms.json: 26 user words mapped to legal terms (фура -> транспортное средство, растаможка -> таможенное оформление, ГТД -> таможенная декларация, ...), picked from the dev question words that never occur in the gold пункты. Added to the OR keyword query.

| setting (dev, recall of gold) | @30 | @8 |
|---|---|---|
| keyword only | 0.199 | 0.072 |
| keyword only + synonyms | 0.211 | 0.061 |
| 1:3 n=100 | 0.666 | 0.548 |
| 1:3 n=100 + synonyms | 0.660 | 0.546 |
| 1:2 n=100 + synonyms | 0.665 | 0.531 |

Also tried dropping common words from the keyword query (Postgres ts_rank has no rarity weighting): best was keeping only words in at most 0.5% of chunks, keyword only 0.158 to 0.264, but in the 1:3 mix 0.664 to 0.670.
Result: no gain in the mix. Meaning search carries retrieval; better keyword search does not change the top 30. Not moved into app/. The parts experiment (question splitting) stays the open lead.

## 14 Nov: equivalent пункт review of the dev baseline (offline, $0, judged by Claude)

Every пункт the dev baseline cited outside the gold, on answers with the right status: 94 items, 204 citations, all read against the question and the missed gold. Labels in eval/golden/equivalents-dev.jsonl, one line each with the reason:
- same (6): states the same rule as a missed gold пункт (often the same text in a parallel act)
- duplicate (2): the asked rule from a parallel act, gold already cited
- extra-valid (41): a correct, needed rule the gold does not list
- no (155): related or wrong; every doubtful case went here

| scoring (dev baseline, 217 items) | F1 |
|---|---|
| official | 0.462 |
| "same" counted as its gold | 0.473 |
| + duplicates ignored | 0.476 |
| + extra-valid added to the gold | 0.515 |

The gold is not changed and score.py is not changed. "same" is close to mechanical (identical or near-identical text); "extra-valid" is a judgment call and needs a human check before it enters the gold. Most of the F1 loss is real: 155 of 204 extra citations are not valid.

Correction (same day): checking act titles showed 2 of the 6 "same" pairs cite the right text from the wrong act (ДТС instruction for imports on an export question; rules for rulings on benefits on an origin-ruling question). Downgraded to no, together with 2 duplicates from the same wrong act; 1 pair (TIR carnet rule) is now partial. Labels: same 3, partial 1, extra-valid 41, no 159.
Corrected F1: official 0.462, with same 0.469, with same and partial 0.470. The extra-valid labels were judged by text only, without the act-scope check, so they are less reliable than first stated.
Decision for reporting: the official score stays the reported number. The labels are judged by Claude on Claude-built output and only dev was reviewed, so a corrected dev score is not comparable with the test score.

## 16 Nov: all dev extra citations judged, one gold fix (offline, $0, judged by Claude)

204 more extra citations from the K=12 run and the paid fixed-context arms judged into equivalents-dev.jsonl (now 408 lines, none unjudged on any dev run). Rule for type H: only the last turn is scored, so a citation that answers turn 1 is partial.
Gold fix: s1-b12 now cites decree 519 of 2022 (lex-6201435/main/p-1, main/p-2, pril-1); the old gold (decree 1008 of 2019) said the exemption ended in 2022, which decree 519 extended to 2028. Details and scores in RAG_RESEARCH.md R28.


## 17 Nov: gold fix s2-a17 (offline, $0)

s2-a17 asked how long the Center under the Ministry of Economic Development may review the list of exempt equipment. Gold said not found (the seed act lex-3765553 gives no term). lex-5131865/pril-1/p-8 states "Центр в двадцатидневный срок проводит экспертизу"; the Center is defined in pril-1/p-2 as the same ГУП. Now type A, answered, cites lex-5131865/pril-1/p-8. Found while reading the F items answered in R34/R35.

## 25 Nov: test gold fixes from the NotebookLM audit (offline, $0, approved item by item by the owner)

8 test items flagged by the NotebookLM audit were checked against the law text in the chunks table (details and quotes: reports/notebooklm/gold-review.md). Approved by the owner on 25 Nov: "approve c12, c11, acceptables; keep h08".
- s4-c12: gold + lex-3765553/main/p-2 ("запрещается принятие правительственных и ведомственных решений по предоставлению льгот").
- s4-c11: gold + lex-4812424/pril-1/p-6 ("экспорт ... осуществляется после 50-процентного поступления средств").
- New eval/golden/equivalents-test.jsonl, 4 extra-valid: s3-m08 lex-7357259/pril-1/p-13, s3-j09 lex-2876352/main/st-284, s3-o08 lex-2876352/main/st-328, s4-c11 lex-5941736/main/p-1.
- Kept: s3-h08 (not_found, owner's choice), s4-f03, s4-d12, s3-o08 gold.
- test.sha256 updated to the new file (b1b60025...). The two fixes are also written to final/batch-04c.jsonl, so test.jsonl rebuilt from final/ is byte-identical (checked).
- Selection note: items were picked because both systems cited the same non-gold пункт, so the fixes can only raise scores; the old-gold number stays reported next to the new one.
