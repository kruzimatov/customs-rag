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
       reports/notebooklm/ids.txt --system R58=eval/score-test-gap41.jsonl
   ```
   Prints status accuracy, precision, recall, F1 per type for NotebookLM and R58 on the same questions,
   the paired difference with a 95% CI clustered by group, how many cited IDs do not exist,
   and writes `notebooklm-audit.csv`: questions where every run misses gold or both cite the same non-gold пункт.
   Those go to the gold audit first.

Partial sheets work: only rows with an answer are scored.

## Check done
Feeding R58's own answers into the sheet gives identical scores for both columns (70 q: status 0.84, F1 0.62;
R58 on all 114 is 0.637), so the ID parser and scoring match `eval.score`.
