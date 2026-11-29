# Gold v1.1 candidate ledger

Prepared 27 Nov 2026. This is a review queue, not a gold change. `gold-v1.0`
remains the frozen original benchmark. A candidate becomes a change only with
direct official Lex text that supports the proposed status or citation.

## Evidence sources and boundaries

- Current gold: `eval/golden/test.jsonl`.
- External baseline: `reports/notebooklm/questions-complete-2026-11-27.xlsx`
  (SHA-256 `449b8a81d7e5563fa76cdfe36c4609af1af56bec407cef02e8e46f9a5a63bdc4`).
- Comparator: R58, `eval/score-test-gap41.jsonl`.
- All 70 external answers had an explicit status and cited no ID outside the
  uploaded corpus.
- This comparison is diagnostic only. It is not permission to tune against or
  overwrite the frozen test split.

## Priority 1: both systems failed the status

These are the strongest gold-risk candidates. They are not corrections yet.

| Item | Current label | Observed evidence | Candidate action | Decision rule |
| --- | --- | --- | --- | --- |
| `test:s3-h08` | F, `not_found` | Both systems answered and cited `lex-5408754/pril-1/p-23`; NotebookLM also cited related points. | Recheck whether p-23 actually answers the wording. | Change status only if the official text directly answers it. |
| `test:s3-o01` | G, `clarification_needed` | Both systems answered and independently used `lex-7840540/pril-1/p-4`. | Recheck whether the missing fact really changes the legal result. | Change to `answered` only if p-4 makes a single outcome unconditional. |
| `test:s3-l15` | G, `clarification_needed` | Both systems answered, but with different citations in the same certification regulation. | Recheck the ambiguity against the exact question and all cited points. | Keep clarification if the outcome depends on unstated facts. |
| `test:s4-d12` | B, `answered` | Both systems returned `not_found`; gold has three specific citations. | Re-read the gold sources and question. | Keep if the three points jointly give the requested answer; otherwise quarantine or correct. |

## Priority 2: both systems had zero citation F1

These can be retrieval misses, citation-granularity problems, or gold errors.
They require text review, not a model vote.

| Item | Current label | System behavior | Candidate action |
| --- | --- | --- | --- |
| `test:s3-o08` | C, `answered` | NotebookLM said `not_found`; R58 answered, but neither cited either gold point. | Recheck answerability and whether the gold points directly resolve the currency question. |
| `test:s3-k06` | D, `answered` | Both answered with non-gold points. | Check whether the numeric rule is in the gold points or a valid alternative exists. |
| `test:s4-f03` | F, `not_found` | NotebookLM chose the correct status but cited supporting-looking text; R58 answered. | Keep status unless direct source text proves an answer exists. Do not add citations to a valid `not_found` label. |

## Priority 3: shared citations outside the gold set

Both systems cited the same non-gold point on these answered rows. This is a
lead for a possible acceptable alternative or missing context citation, not
proof that the gold is incomplete.

| Item | Shared non-gold citation(s) | Candidate action |
| --- | --- | --- |
| `test:s3-l10` | `lex-7180781/pril-1/p-5`, `lex-7761056/pril-6` | Check whether either states a fact required by the question. |
| `test:s3-j09` | `lex-2876352/main/st-284` | Check for a directly supported alternative citation. |
| `test:s4-d03` | `lex-4084526/pril-1/p-6` | Check whether it is necessary rather than merely nearby context. |
| `test:s3-m06` | `lex-7711036/pril-3/p-1` | Check against the reference proposition. |
| `test:s3-l11` | `lex-7048763/pril-17/p-4` | Check against the reference proposition. |
| `test:s3-e12` | `lex-7483820/main/p-10` | Check against the reference proposition. |
| `test:s4-i14` | `lex-7853907/pril-6/p-18` | Check against the reference proposition. |
| `test:s3-m08` | `lex-7357259/pril-1/p-13` | Check against the reference proposition. |

## Initial local source-text review, 27 Nov

This review reads the exact existing corpus text. It does not establish that a
source whose stored metadata lacks a positive current-status marker is current
law, so it does not modify a benchmark.

| Item | Local-source finding | Proposed v1.1 action | Confidence |
| --- | --- | --- | --- |
| `test:s3-h08` | `lex-5408754/pril-1/p-23` permits one periodic declaration for all identical goods moved during a period, but supplies no maximum number of lots. The 60-day rule is for the complete declaration. | Keep `not_found`: neither system may convert the absence of a numeric maximum into a sourced affirmative rule. | High |
| `test:s3-o01` | `lex-7840540/pril-1/p-4` directly states all three duration cases: product shelf life, no expiry, and identical goods under one contract. | Candidate: change to `answered`, add p-4, and phrase the conditional answer. The question can be answered conditionally without a follow-up. | High, pending source-currentness check |
| `test:s3-l15` | `lex-7080176/part-26/p-78` preserves a positive periodic evaluation when the same certification body receives the application within one year; p-24 allows reliance on existing test results in the stated circumstances. | Candidate: change to `answered`, add p-24 and p-78, and state the conditions. This is an ambiguity-policy issue, not a lack of source support. | High |
| `test:s4-d12` | `lex-4634625/main/p-2` expressly prohibits agencies from requesting the Appendix 2 documents from 1 Jan 2020; Appendix 2 names both residence certificates. | Keep exactly as is. Both `not_found` outputs are retrieval failures. | High |
| `test:s3-o08` | `lex-3326423/main/p-3` requires obligatory payments in national currency, except consular fees. `lex-97661/main/st-332` governs payment of the administrative fine. | Keep exactly as is. The gold is directly supported; the two systems missed the currency rule. | High |
| `test:s3-k06` | `lex-6284990/pril-8/p-7` gives 10 days to remedy and reapply, while p-5 gives the two-day review period. | Keep exactly as is. Both systems missed direct source text. | High |
| `test:s4-f03` | `lex-462045/pril-1/p-8` and p-14 require payment at nominal value but provide no nominal price. | Keep `not_found` exactly as is. NotebookLM's status is correct but its citations do not turn an unstated price into an answer. | High |

The only two proposed label changes are `test:s3-o01` and `test:s3-l15`.
They must remain proposals until a separately declared `test-v1.1` review,
with source-currentness evidence and old/new scores reported together.

## Existing source-currency work remains first

Before any source-based gold correction, follow
`source_refresh_manifest.md`: ingest the two confirmed replacement resolutions,
mark the old acts repealed without deleting them, and review only affected dev
and val items. The test stays unchanged until a separately declared benchmark
revision is justified.

## Next decision order

1. Review the four Priority 1 rows from official text, recording a quote and
   the precise claim it supports.
2. Review the three Priority 2 rows the same way.
3. Review Priority 3 only where the candidate point supports a required fact,
   not incidental background.
4. Propose dev and val corrections in a versioned candidate file first.
5. For test, preserve `test-v1.0`; any approved correction becomes a distinct
   `test-v1.1` with both scores reported.

## From RAGAS R133 (29 Nov): faithful and relevant answers with low citation F1 (dev only)
- s2-b08 (F1 0.20, gold 7 пункты; ALREADY in equivalents-dev.jsonl: p-14 extra-valid, 2166788 p-5 partial, so RAGAS agrees with the hand labels, nothing to add): the answer cites `lex-6266709/pril-5/p-14` (how digital identification is applied to IMPORTED water and soft drinks, incl. at a customs warehouse before release for free circulation). It answers the question directly and is not in gold. Candidate: add as valid. `lex-2166788/main/p-5` (content of state-language marking) is also on topic; weaker candidate. The answer still misses the state-language marking rules in gold, so part of the loss is real.
- s2-a07 (F1 0.40): no gold change. The answer misses gold `lex-2989936/pril-1/p-2` (full exemption for up to one year) and gives the general 2-year temporary import term instead, so it is faithful to what it cites but answers the "how long" part wrongly. RAGAS faithfulness cannot catch an incomplete or wrong-focus answer. p-2 was not among the 12 shown, so this is a retrieval miss (neighbour пункт of a cited one). Cited `lex-2876352/main/st-65` (Code article delegating the list) is a defensible supporting citation; optional equivalent.
