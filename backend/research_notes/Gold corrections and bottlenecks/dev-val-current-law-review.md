# Dev and val current-law review after corpus refresh

Prepared 27 Nov 2026 from the official texts newly added as `lex-8096631` and
`lex-8343102`. This is a candidate review, not a change to gold v1.0.

## Repealed `lex-6524632`, now reviewed against `lex-8096631`

Resolution 114 of 25 March 2026 contains a new permit procedure. Its Appendix
1, пункт 2 defines bilateral, transit, and third-country carriage; пункт 55
preserves the calendar-year plus 31 January permit validity. It changes the
old border classification procedure into an information-system workflow, so
not every old citation has a one-for-one replacement.

| Item | Old proposition | Current-text finding | Candidate action |
| --- | --- | --- | --- |
| `dev:s0-04` | Foreign truck, China to Uzbekistan, is third-country carriage. | `lex-8096631/part-1/p-2` defines third-country carriage by a truck registered outside the sender and receiver countries. | Replace old citation with p-2 after dev-v1.1 review. |
| `dev:s0-06` | Transit definition plus transit time. | p-2 defines transit. The Customs Code citation retains the transit-deadline part; old p-2 is no longer current. | Replace only the old citation with p-2 after review. |
| `dev:s0-09` | Bilateral classification and documents at the border. | p-2 defines bilateral carriage. Current пункт 56 requires a foreign carrier to carry the permit, international consignment note, and other documents. | Candidate replacement: p-2 plus p-56, subject to reference-answer rewrite. |
| `dev:s0-15` | Turkish or Uzbek truck through Uzbekistan is transit. | p-2 defines transit by departure and destination outside the transit state. | Replace old citation with p-2 after review. |
| `val:s3-l01` | A 2026 Uzbek permit remains valid through 31 Jan 2027. | `lex-8096631/part-1/p-55` states exactly that rule. | Clear current equivalent. Candidate val-v1.1 citation replacement. |
| `dev:s0-01` | Which official determines type at entry. | New text names the Ministry of Transport as the authorised body and creates joint Customs Committee and Transport Ministry workflows, but it does not reproduce the old manual border-officer rule. | Mark `needs different current authority`; do not substitute automatically. |
| `dev:s0-08` | Manual border steps to determine type. | The new procedure is application and information-system based, not the old manual sequence. | Mark `question superseded`; rewrite or quarantine rather than carry forward an obsolete procedure. |

## Repealed `lex-5670118`, reviewed against `lex-8343102`

Resolution 393 repeals the old transport-cost compensation regulation in its
Appendix 2, пункт 5. It does not supply a successor compensation procedure.

| Item | Old proposition | Current-text finding | Candidate action |
| --- | --- | --- | --- |
| `test:s3-i09` | Reapply for export-transport compensation and obtain an origin certificate. | `lex-8343102/part-9/p-5` proves repeal only. No successor procedure was found in Resolution 393. | Keep frozen test-v1.0 unchanged. For any future benchmark revision, find an independent current programme or mark the item historical/quarantined. |

## Consequence for evaluation

Do not replace these labels in place. Create proposed `dev-v1.1` and
`val-v1.1` records with a complete old-to-new citation and answer diff, then
run the unchanged pipeline once as a new baseline. Test remains v1.0.

## Candidate ledger resolution, 27 Nov

This closes the seven-item dev/val queue created by the document-level repeal
finding. It is an evidence ledger, not a rewrite of `dev.jsonl` or `val.jsonl`.
Each `correctable` row has an exact successor provision in the refreshed local
corpus. `quarantine` means the question describes a repealed workflow rather
than a current-law rule. `unresolved` means the replacement regulation does
not support the old claim closely enough to make an automated substitution.

| Item | Current citations containing repealed act | Classification | Proposed v1.1 evidence action |
| --- | --- | --- | --- |
| `dev:s0-04` | `lex-6524632/pril-1/p-2` | Correctable | Replace that citation with `lex-8096631/part-1/p-2`. Keep the answer's conclusion: China to Uzbekistan on a Kazakh truck is third-country carriage. |
| `dev:s0-06` | `lex-6524632/pril-1/p-2` | Correctable | Replace only that citation with `lex-8096631/part-1/p-2`; retain the independent road and Customs Code citations governing transit time. |
| `dev:s0-09` | `lex-6524632/pril-1/p-2` | Correctable, answer revision required | Replace the repealed procedure evidence with `lex-8096631/part-1/p-2` for bilateral classification and `lex-8096631/part-1/p-56` for the current carrier-document requirement. Rewrite the reference answer before scoring so it no longer claims the repealed border-officer workflow. |
| `dev:s0-15` | `lex-6524632/pril-1/p-2` | Correctable | Replace that citation with `lex-8096631/part-1/p-2`. The current definition supports both the foreign and Uzbek-truck cases in the question. |
| `val:s3-l01` | `lex-6524632/pril-1/p-38` | Correctable | Replace it with `lex-8096631/part-1/p-55`. The answer text remains substantively unchanged. |
| `dev:s0-01` | `lex-6524632/main/p-3`, `lex-6524632/pril-1/p-5` | Unresolved | Do not substitute. Resolution 114 identifies current institutional responsibilities but does not reproduce the old claim that designated border officers decide the type at entry. Find an independent current authority or quarantine. |
| `dev:s0-08` | `lex-6524632/pril-1/p-5` | Quarantine | Do not substitute. Its requested manual inspection-and-marking procedure was superseded by the application and information-system workflow in Resolution 114. Rewriting this as a new question would make it a new benchmark item, not a correction. |

### Proposed benchmark handling

- `dev-v1.1` contains the four citation-only corrections above and the revised
  `s0-09` record only after the proposed answer wording is independently
  reviewed against p-2 and p-56.
- `s0-01` and `s0-08` are excluded from a current-law dev-v1.1 score rather
  than deleted. Report their count and the original v1.0 result separately.
- `val-v1.1` contains only the `s3-l01` citation correction.
- `test-v1.0` remains unchanged. `test:s3-i09` stays a historical-source
  risk until a current successor programme is located.

### Re-baseline registration

When the proposed v1.1 records are approved, run one unchanged normal-Gemini
arm for dev and one for val with the current corpus and default
`RETRIEVE_REPEALED=0`. Compare only like-for-like: v1.0 against its original
run, and v1.1 against the new run. Report strict citation F1, precision,
recall, status accuracy, and the seven-row subset separately. Do not compare
v1.1 to an old v1.0 score as a pipeline improvement. The existing measured
Gemini full-dev cost is about $1.34; obtain owner approval before either paid
run.

### Oracle answer-step registration

After the v1.1 records are approved, run the diagnostic on dev only. For each
answerable item, supply the unchanged Decide and answer prompts with exactly
12 corpus provisions: its v1.1 gold provisions first, then deterministic
non-gold distractors from that item's saved normal-Gemini context. The model
receives provision text and IDs, never a gold answer or instruction that a
provision is gold. Keep saved rewrites, model endpoint, temperature, and
status routing fixed.

Compare the oracle arm with the same normal current-law baseline by paired,
golden-group clustered intervals for strict citation F1, precision, recall,
and status accuracy. Interpret only the pre-registered contrast:

- Oracle materially above baseline: retrieval or top-12 allocation still has
  headroom.
- Oracle near baseline: Decide, generation, citation granularity, acceptable
  alternatives, or remaining label noise is the limiting layer.

This is diagnostic only. It does not justify placing gold provisions in the
production pipeline. Its expected full-dev cost is comparable to the measured
normal Gemini arm, about $1.34, and therefore requires separate approval.

## Free current-law retrieval check, 27 Nov

The proposed replacement citations were checked before any v1.1 gold file or
paid end-to-end run. The check used the normal OpenAI-vector retrieval profile,
existing cached query vectors, local Postgres, and `RETRIEVE_REPEALED=0`. Four
items used their saved standalone rewrites; `val:s3-l01` used its cached raw
question because no OpenAI vector exists for its old rewrite. No embedding or
chat API call was made.

| Item | Required current provision(s) | Result in returned candidate pool | Repealed-act hits |
| --- | --- | --- | --- |
| `dev:s0-04` | `lex-8096631/part-1/p-2` | Absent | 0 |
| `dev:s0-06` | `lex-8096631/part-1/p-2` | Absent | 0 |
| `dev:s0-09` | `lex-8096631/part-1/p-2`, `lex-8096631/part-1/p-56` | Both absent | 0 |
| `dev:s0-15` | `lex-8096631/part-1/p-2` | Absent | 0 |
| `val:s3-l01` | `lex-8096631/part-1/p-55` | Absent | 0 |

The status guard succeeds, but the refreshed successor law has zero retrieval
coverage on this five-row check. Therefore do not create or score a v1.1
benchmark yet: it would combine a legally necessary citation update with a
known, unaddressed retrieval failure. The next work is a free retrieval
diagnosis for newly added current acts: inspect path/title text and keyword
matching, then test one retrieval-only change against these five rows and the
unchanged dev cohort. This is a new, evidence-based bottleneck, distinct from
the earlier generic multi-act hypothesis.

### Diagnosis of the zero coverage

Resolution 114 is Uzbek-language text, including its title, headings, and
target provisions. The five affected questions and their saved rewrites are
Russian. A local Russian full-text query returned zero `lex-8096631` hits for
representative bilateral, transit, and permit-validity queries. The normal
dense-plus-keyword candidate path also returned none of the five target
provisions. This directly establishes a lexical language mismatch; it is
consistent with, but does not by itself prove, a cross-lingual dense-retrieval
limitation.

Do not add a question-specific manual boost. The smallest general candidate
repair is a source-language label and maintained Russian retrieval alias for
the title and key legal terms of every non-Russian source, added only to the
keyword index. First measure the alias-only keyword effect on the five
current-law rows and unchanged dev recall. Keep it only if all five successor
provisions enter the candidate pool, no existing dev gold provision is lost
from top 12, and the val successor remains unread until the dev result passes.
Updating dense vectors, if still needed, is a separate paid corpus change.

## Scope decision, 28 Nov

The owner decided that this benchmark must answer only from the originally
supplied corpus until mentor guidance authorizes another corpus version. The
two successor acts remain stored for research only, with
`documents.searchable=false`; normal retrieval excludes them. Original acts
explicitly marked `repealed` are also excluded, but remain stored for
provenance. Consequently, all v1.1 successor-citation and Russian-alias work
is deferred. `gold-v1.0` remains unchanged.
