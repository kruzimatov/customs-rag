# NotebookLM baseline kit (test split, 70 questions)

Built by `python -m eval.notebooklm` (sources, sheet). No API calls, nothing paid.

## Files
- `sources-01.txt` .. `sources-12.txt`: all 301 lex.uz documents, whole documents per file, up to ~200k words each
  (NotebookLM limit is 500k). Every пункт starts with its ID on its own line, e.g. `[lex-97661/main/st-1]`,
  the same IDs the gold uses (all 277 test gold IDs exist).
- `questions.xlsx` / `questions.csv`: 70 of the 114 test questions, stratified by type
  (A 19, B 10, C 9, D 7, E 6, F 9, G 5, H 5), mixed order. No gold answers in the sheet.
- `instruction.txt`: the fixed Russian instruction (already inside every `prompt_1` cell).
- `ids.txt`: every citable ID, used by the scorer to flag invented IDs.

## Steps (about 1.5 to 2 hours by hand)
1. notebooklm.google.com, new notebook, upload the 12 `sources-*.txt` files.
2. For each row of `questions.xlsx`:
   - Start with an empty chat (clear the chat history first, so earlier answers do not carry over).
   - Paste `prompt_1`. If `prompt_2` is not empty (type H, follow-up), paste it as the next message in the same chat.
   - Copy NotebookLM's LAST answer (for H rows, the answer to `prompt_2`) into `answer`. Keep the `СТАТУС:` line and the `[lex-...]` IDs.
   - `status_override` only if the answer has no СТАТУС line and the scorer would guess wrong (answered / not_found / clarification_needed).
3. Save as `questions-filled.xlsx` (or .csv) in this folder.
4. Score (offline, from the repo root):
   ```
   python -m eval.notebooklm score reports/notebooklm/questions-filled.xlsx eval/golden/test.jsonl \
       reports/notebooklm/ids.txt --system R58=eval/runs/score-test-gap41.jsonl
   ```
   Prints status accuracy, precision, recall, F1 per type for NotebookLM and R58 on the same questions,
   the paired difference with a 95% CI clustered by group, how many cited IDs do not exist,
   and writes `notebooklm-audit.csv`: questions where every run misses gold or both cite the same non-gold пункт.
   Those go to the gold audit first.

Partial sheets work: only rows with an answer are scored.

## Check done
Feeding R58's own answers into the sheet gives identical scores for both columns (70 q: status 0.84, F1 0.62;
R58 on all 114 is 0.637), so the ID parser and scoring match `eval.score`.

## Completed external baseline, 27 Nov 2026

`questions-complete-2026-11-27.xlsx` is the completed 70-question export,
SHA-256 `449b8a81d7e5563fa76cdfe36c4609af1af56bec407cef02e8e46f9a5a63bdc4`.
All 70 populated answers have an explicit status and cite no ID outside the
uploaded sources. The workbook's blank formatted rows are ignored.

On the same 70 test rows, NotebookLM achieved status accuracy 0.929, precision
0.580, recall 0.792, and citation F1 0.641. R58 achieved 0.843, 0.720, 0.623,
and 0.630. The paired F1 difference is +0.002, 95% CI -0.083 to +0.086.
The per-question best-of-both oracle is 0.762. This is a frozen descriptive
external baseline, not a target for tuning the test split.

`notebooklm-audit-complete-2026-11-27.csv`, SHA-256
`12dd83f15cfbe796f2b63f9de73435d8ea6751650b43ef1b1f0bbcec38f46407`,
contains the 16 rows queued for source-based review.
