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
