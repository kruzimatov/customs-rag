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
- Cost measured: 1,123,102 input + 24,235 output tokens on gpt-4.1-mini = $0.488, $0.0038 per item; about 3.5 s per item. Results in `eval/score-v0-130.jsonl`.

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
