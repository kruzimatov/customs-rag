# Corpus-v2 freeze, 28 Nov 2026

## Frozen input

- Scope: the original 301 Markdown source documents only.
- Source SHA-256: `81013ea084860dbe918d0762c48bc287f053ae6c42aae5efae73b0a29318b1ca`.
- Parsed chunks: 17,221.
- Chunk manifest SHA-256 (`id`, `path`, `text` in sorted source-file order): `9783d0ed78e334bb70d5482a853626d52b8f3565986180346a1672cdd692d16e`.
- Statuses: 290 `in_force`, 11 `repealed`, 0 `unknown`.
- Structural checks: zero duplicate IDs and zero chunks over 6,000 characters.
- Benchmark invariant: all 535 distinct dev/val gold citation roots resolve in this corpus.

## Included repairs

- Bounded splitting of long table rows.
- Preamble headings represented as text chunks rather than path labels.
- Russian-first structural paths, while retaining original legal body text.
- Numeric provisions exported as Markdown headings are parsed as provisions.

## Reviewed exceptions, not silently rewritten

- Bilingual duplicate blocks in `5205248`, `5936141`, `3905767`, and `7180916`: correcting them in source could renumber provision IDs. No source deletion occurs without an explicit old-to-new citation map.
- The two fields numbered 7 in `3844565` are retained pending authoritative source confirmation.
- Blank Markdown table rows and formula flags are audit signals, not evidence of missing legal text.
- The source-order anomaly in `5485658` is recorded for primary-source review and is not mechanically reordered.

This freeze is the only permitted input for the Gemini corpus-v2 embedding job. Gold v1.0 is unchanged.
