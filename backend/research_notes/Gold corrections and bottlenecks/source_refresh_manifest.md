# Source refresh manifest: confirmed repealed authorities

Prepared 27 Nov 2026. Updated after the versioned corpus refresh. This is not
a gold change. The test split is listed only by item ID and must not be used to
tune.

## Why a corpus refresh comes before a gold fix

Two source documents marked `unknown` locally are now confirmed repealed on
their official Lex page. Their replacement resolutions are absent from the
local corpus. Replacing a gold ID without first ingesting and reading the
current text would create an unresolvable citation.

| Repealed source | Official repeal evidence | Replacement to ingest | Local chunks: old / replacement |
| --- | --- | --- | --- |
| `lex-5670118` | Lost force 2026-07-21 under Cabinet Resolution 393. [Lex](https://lex.uz/docs/5670118) | `lex-8343102`, Cabinet Resolution 393 of 2026-07-20. [Lex](https://lex.uz/docs/8343102) | 36 / 0 |
| `lex-6524632` | Lost force 2026-03-26 under Cabinet Resolution 114. [Lex](https://lex.uz/docs/6524632) | `lex-8096631`, Cabinet Resolution 114 of 2026-03-25. [Lex](https://lex.uz/docs/8096631) | 66 / 0 |

## Affected final rows

| Repealed source | Dev | Val | Test, no content reviewed |
| --- | --- | --- | --- |
| `lex-5670118` | none | none | `test:s3-i09` |
| `lex-6524632` | `dev:s0-01`, `dev:s0-04`, `dev:s0-06`, `dev:s0-08`, `dev:s0-09`, `dev:s0-15` | `val:s3-l01` | none |

## Required, ordered work

1. Download each official Lex record with URL, retrieval timestamp, and text hash.
2. Ingest both documents as a new corpus version. Do not overwrite the old
   source text or its chunks.
3. Mark the two old `documents.status` rows `repealed`, with their repeal date
   and replacement Lex ID. The code must expose this provenance to evaluation,
   not silently delete historical text.
4. Compare each affected dev and val proposition against the replacement text.
   Record one of: `current equivalent found`, `question now not answerable`,
   `needs different current authority`, or `historical item retained`.
5. Propose any dev/val gold change as a versioned `v1.1` candidate with direct
   current-source evidence. Do not overwrite v1.0.
6. Leave test untouched. If source review eventually justifies a test change,
   create a separately versioned benchmark revision and disclose it rather than
   overwriting the frozen test.

## Refresh completed, 27 Nov 2026

Both official Lex pages were downloaded on 27 Nov and saved as reproducible
Markdown sources. The raw-page SHA-256 is stored in each file header.

| Current act | Local source | Raw Lex SHA-256 | Chunks / embedded vectors | Status |
| --- | --- | --- | --- | --- |
| `lex-8343102` | `md_files/lex-8343102.md` | `3e9c9b9e2c24f949022d2d92f234194e5a16cc792c3d44b13c5208fd5cdb15d0` | 111 / 111 | `in_force` |
| `lex-8096631` | `md_files/lex-8096631.md` | `f2b33b09f80941e627e21d4669ba7cdf9941366c39418ee662ded4ba635aa289` | 94 / 94 | `in_force` |

The local `documents` rows for `lex-5670118` and `lex-6524632` are now
`repealed`; their 36 and 66 chunks remain in the database for historical
provenance. Two syncs were needed because an extracted document-title defect
was caught and corrected before final verification. The exact embedding inputs
were 146,101 then 144,649 tokens, estimated at about $0.04 total at the
configured embedding rate.

Important implementation finding: production retrieval currently does not join
`documents` or filter by status. A status-aware retrieval exclusion must be
measured on dev and confirmed on val before it becomes an app change. Marking a
document `repealed` alone does not change current retrieval output.

## Other known gold candidates, not approved changes

| Candidate | Evidence | Action now |
| --- | --- | --- |
| `dev:s2-a17` add `lex-5131865/pril-1/p-2` | It makes the Centre and 20-day examination rule self-contained. | Hold until `lex-5131865` has positive current-status evidence. |
| `test:s4-c11`, `test:s4-c12` provenance gaps | Final citation sets are not reconstructable from stored review artifacts. | Repair provenance or quarantine from provenance-sensitive claims; do not alter test now. |
| NotebookLM alternatives | 24 current disagreements, mostly same-status citation selection. | Add only after direct source-text review; not by model vote. |
