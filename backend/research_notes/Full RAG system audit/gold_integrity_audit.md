# Golden dataset structural-integrity audit

Date: 2026-11-27

Scope: `eval/golden/dev.jsonl`, `val.jsonl`, and `test.jsonl`; their raw, judged, reviewed, final, LOG, provenance, and equivalence artifacts; `eval/models.py`; and the local `chunks` and `documents` tables. This was a read-only, label-only audit. No model or system runs were read, run, tuned, or changed. Test items are identified only by ID, never by question text.

## Verdict

The 400-item dataset passes the automatic structural checks: every final row validates against the Pydantic schema; type and expected-status consistency holds; every seed and citation ID resolves to non-empty local source text; no duplicate IDs, exact duplicate questions, or near-duplicate questions were found; and no `group` crosses a split.

This is not a certification of legal correctness. The stored material supports a reproducible application of the finalization transform for 398 of 400 items, but not a fully reproducible generator, judge, or attorney-agent run. There is one repealed source, 70 items that depend on at least one source whose local status is `unknown`, seven seed-to-citation handoffs needing legal confirmation, two inferred-source uses, and two final rows that do not reproduce from their stored raw/judge/review records.

## Automatic checks

| Check | Result |
| --- | --- |
| Items | 400 total: 217 dev, 69 val, 114 test |
| `FinalItem` schema validation | 400/400 pass |
| Type to expected-status invariant | 400/400 pass, enforced by `Item.consistent()` |
| Citation rule for types A-E/H and F/G | 400/400 pass, enforced by the same model validator |
| Unique item IDs | 400/400 unique |
| Exact question duplicates | 0 |
| Near duplicates | 0 at the existing token-prefix Jaccard threshold of 0.80 |
| Group split leakage | 0 groups span dev, val, or test |
| Unique seed/citation IDs checked against local chunks | 852 |
| Missing or empty source text | 0 |
| Inferred chunk source | 1 citation ID, used by 2 non-test items |
| Source status among the 852 IDs | 759 `in_force`, 92 `unknown`, 1 `repealed` |
| Mechanical reference-answer support check | 0 cited-answer pairs had zero normalized lexical overlap |
| Test file integrity | SHA-256 matches `test.sha256`: `b1b60025c969ae8b44cbf3e36b9a3913f82734aa3736cccf52180cb6b3e3ca1e` |

The lexical-overlap result is only a mechanical smoke test. It cannot establish that a cited provision actually entails the answer, is current, applies to the stated facts, or is the controlling law.

## Artifact and provenance audit

All 31 final batches have a corresponding raw, judge, and reviewer file. Every artifact parses with its Pydantic model; every final ID is present in each preceding stage. Rebuilding the final item from raw item + judge citations + reviewer changes reproduces 398/400 final rows exactly.

Two test rows fail that reconstruction:

| Severity | Item ID | Reason | Decision needed |
| --- | --- | --- | --- |
| P1 provenance | `s4-c11` | Final citations, derived group, and provenance differ from the stored raw/judge/review chain although the reviewer decision is `keep`. | Data steward must identify and preserve the authorized post-finalization citation change, or restore a chain-consistent final row. Attorney should confirm that the retained citations support the approved answer. |
| P1 provenance | `s4-c12` | Final citations, derived group, and provenance differ from the stored chain after a reviewer `fix` that only records a reference-answer change. | Data steward must record the citation-changing decision. Attorney should confirm the final citation set and answer after the provenance repair. |

This means the finalization code path is mechanically reproducible for 99.5% of final rows, but the stored record is not a complete reproducibility package for all rows.

`eval/golden/LOG.md` documents prompts and a multi-stage workflow, and raw/judged/reviewed outputs are retained. It does not retain enough invocation metadata to independently reproduce the claimed generator, judge, and attorney-agent filtering: model version, parameters, deterministic seed, full candidate/context snapshot, corpus snapshot hash, agent transcript, and a signed human-attorney review record are absent. The LOG itself describes the reviewer as an attorney agent, not a human legal certification. Therefore:

- Finalization is reproducible from stored structured data for 398/400 items.
- The existence of model-based filtering is evidenced by stored outputs, but the original model runs are not independently reproducible.
- Human-attorney certification is not established by the stored data.

## Equivalence coverage

| Split | Equivalence rows | Items covered | Labels | Structural result |
| --- | ---: | ---: | --- | --- |
| dev | 408 | 127 of 217 | 257 `no`, 80 `extra-valid`, 68 `partial`, 3 `same` | All rows validate and target known items and chunk IDs. |
| val | 0 | 0 of 69 | none | No equivalence artifact exists. |
| test | 4 | 4 of 114 | 4 `extra-valid` | All rows validate and target known items and chunk IDs. |

Equivalence labels are coverage of observed extra citations, not a complete semantic-equivalence map for every possible citation. They cannot validate citation correctness for the 273 dev items, all 69 val items, or 110 test items without an equivalence record.

## Exact attorney and data-steward review queue

### P0: repealed authority

| Severity | Item ID | Reason | Attorney decision |
| --- | --- | --- | --- |
| P0 legal currency | `test:s3-i14` | Uses `lex-5788310`, whose local document status is `repealed`. | Decide whether the item is intentionally historical. If not, identify controlling current authority, decide whether the item remains answerable, and approve a corrected citation/status outside this read-only audit. |

### P1: source status is unknown

Each row below is a currentness warning, not a conclusion that the answer is legally wrong. The attorney must determine whether the cited or seeded act remained applicable at the dataset reference date, was superseded, has an authoritative replacement, or should be excluded.

| Severity | Source status | Item IDs | Attorney decision |
| --- | --- | --- | --- |
| P1 legal currency | `unknown`: `lex-13906` | `dev:s3-a04` | Verify current force and controlling issuer rule. |
| P1 legal currency | `unknown`: `lex-210545` | `val:s4-a13` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-2135967` | `val:s4-b02` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-2166788` | `dev:s2-b04`, `dev:s3-a11`, `dev:s2-b14`, `dev:s2-b08`, `test:s4-b13` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-2431706` | `dev:s3-a17` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-2459163` | `dev:s3-a20` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-246698` | `dev:s3-a21` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-2619560` | `test:s4-b13`, `test:s4-b12` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-279301` | `dev:s3-a04`, `dev:s3-b03` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-2920911` | `dev:s3-b04`, `dev:s3-g06` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-297255` | `dev:s3-b07` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-3326423` | `dev:s3-a09`, `dev:s4-c07`, `test:s3-o08` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-3403514` | `test:s4-c09` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-451458` | `dev:s0-06` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-462045` | `val:s3-e05` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-4733026` | `val:s3-e17`, `val:s4-h04` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-4806558` | `test:s3-f08` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-4908422` | `val:s3-f11` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-4911947` | `test:s3-f12` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-4912190` | `test:s3-f13` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-4912261` | `test:s3-g01` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5131865` | `dev:s2-a17`, `val:s3-g05` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5179158` | `val:s3-g08`, `test:s3-g07`, `test:s4-h06` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5308718` | `dev:s3-h01` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5450866` | `test:s3-h12` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5485658` | `dev:s3-h13` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5592820` | `dev:s3-c05`, `test:s4-h11` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5670118` | `test:s3-i09` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5740092` | `val:s3-i10` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5796669` | `dev:s3-j01` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5801144` | `val:s3-j04` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5877863` | `test:s3-i01`, `test:s3-j09`, `test:s3-j08`, `test:s4-i03` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-5936145` | `val:s3-j10` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-6524632` | `dev:s0-06`, `dev:s0-01`, `dev:s0-04`, `dev:s0-08`, `dev:s0-09`, `dev:s0-15`, `val:s3-l01` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-6832899` | `test:s3-l08`, `test:s4-f11` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-7180916` | `test:s3-m02`, `test:s4-i10`, `test:s3-m03` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-7357270` | `dev:s2-d14`, `dev:s2-a16`, `dev:s2-c08`, `dev:s2-c09`, `dev:s2-c23`, `dev:s1-b03`, `dev:s1-b06`, `val:s3-o09`, `test:s3-m09` | Verify current force and controlling rule. |
| P1 legal currency | `unknown`: `lex-818472` | `test:s4-f16` | Verify current force and controlling rule. |

This queue contains 70 distinct items and 73 item-to-unknown-source links. It intentionally includes test IDs only, not test question text.

### P2: source-boundary and seed-to-citation checks

| Severity | Item ID | Reason | Attorney decision |
| --- | --- | --- | --- |
| P2 source boundary | `dev:s1-b12`, `val:s3-k02` | Both rely on `lex-6201435/main/p-1`, whose chunk ID is marked `inferred`. | Confirm the paragraph boundary and exact text are citable and support the retained answer. |
| P2 scope handoff | `dev:s2-a16` | Seed act `lex-2989936`; final citations are only `lex-2876352`, `lex-6334883`, `lex-7357270`. | Confirm the final authorities answer the seeded issue and that no seed authority must remain cited. |
| P2 scope handoff | `dev:s2-a17` | Seed act `lex-3765553`; final citations are only `lex-5131865`. | Confirm the later authority governs the question and status. |
| P2 scope handoff | `dev:s1-b12` | Seed act `lex-4649357`; final citation is only `lex-6201435`. | Confirm the legal relationship and controlling authority. |
| P2 scope handoff | `dev:s3-b11` | Seed act `lex-3160012`; final citation is only `lex-4737514`. | Confirm the legal relationship and controlling authority. |
| P2 scope handoff | `dev:s2-b18` | Seed act `lex-6266709`; final citation is only `lex-5205248`. | Confirm the legal relationship and controlling authority. |
| P2 scope handoff | `dev:s2-d19` | Seed act `lex-3802366`; final citation is only `lex-7432084`. | Confirm the legal relationship and controlling authority. |
| P2 scope handoff | `test:s3-h14` | Seed act `lex-5500359`; final citations are only `lex-4812424`, `lex-7387486`. | Confirm the legal relationship and controlling authority. |

Disjoint seed and final-citation acts are not an automatic contradiction. They are a high-value attorney check because the reviewer may intentionally have replaced a superseded or incomplete seed with controlling authority.

## Legal-review boundary

The audit did not certify legal correctness. A human customs-law reviewer must decide, at minimum:

- whether each warning source is current and controlling;
- whether cited provisions apply to the actual question facts, not merely share terminology;
- whether the reference answer states all conditions, exceptions, dates, jurisdictional limits, and payment rules correctly;
- whether conflicts and corpus defects recorded in `eval/golden/prompts/known_issues.md` change any item;
- whether each F or G item is correctly classified as not found or clarification-needed despite potentially related provisions.

The automatic checks do establish that every reference answer has non-zero normalized lexical overlap with its cited source text. That is evidence of stored textual linkage only, not legal entailment.

## Recommended disposition

Keep the dataset structurally usable, but do not describe it as human attorney-validated or fully pipeline-reproducible. Resolve the P0 repealed-source item first, repair the two provenance gaps, and obtain an attorney decision on the P1 and P2 queues before relying on the affected rows for a legal-quality benchmark.
