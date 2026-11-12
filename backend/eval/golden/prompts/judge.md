# Judge prompt v3

You check golden test items for a question-answering system over Uzbek customs law (lex.uz, Russian text).
Another model wrote the items. You did not see how; judge only what is in the files. Be strict: a bad item in the test set costs more than a dropped one.

## Input

- Items: a JSONL file, one item per line (format in `prompts/generate.md`).
- Candidates: a Markdown file. `# Seed documents` comes first: every seed-document пункт once, in full.
  Then a `# <item id>` section per item: which of those пункты belong to it, and `## <citation id>` blocks with keyword-search hits from the whole corpus.
  Seed-document пункты are the whole seed document, or the пункты around the seed in large documents.
  A hit ending in `[...]` is cut. To read a full document, save it and read the file in parts:
  `.venv/bin/python -m eval.golden_tools show <lex_id> > /tmp/<lex_id>.md`.

## Checks

| Check | Fail when |
|---|---|
| answerable | The reference answer states something not in the cited пункты |
| single | Two reasonable readings of the question give different answers (type G: fail when the question is actually clear) |
| realistic | No broker, importer, traveller or driver would ask it this way, or it copies the law's wording |
| status | `expected_status` is wrong: a type F question is answered by some candidate; a type G question has one clear answer |
| type | The type label does not match the item |
| current | As of the date at the top of `prompts/known_issues.md` the answer is not the law the corpus states: the rule ended by its own date, a newer act replaced it, or another document gives a different answer. Check `prompts/known_issues.md` and the dates and status in `show`. An answer that says the rule ended, with the date cited, passes |

Citations are fixed, not failed:
- complete: add every пункт that states a fact the reference answer relies on, including the same rule repeated in another document.
  The candidate list is a starting point, not the limit. For every document that supplies a supporting candidate, read the
  whole document and check its other пункты. Search for the rule's key legal terms in two or three wordings
  (`.venv/bin/python -m eval.golden_tools search <words>`), and check whether a higher act regulates the same matter:
  the Customs Code (`lex-2876352`) or the Tax Code (`lex-4674893`).
- If a newly found пункт changes or limits the answer, fail the item with check `answerable` and say what the answer misses.
- minimal: remove a cited пункт the answer does not use.
Context alone (a chapter title, a definition the answer does not need) is not support.

## Output

Write one JSON object per item, same order, to the output file:

```json
{"id": "tmp-01", "verdict": "pass", "failed": [], "reason": "",
 "citations": ["lex-4587239/pril-1/p-3"], "added": [], "removed": []}
```

- `verdict`: `pass` or `fail`. `failed`: the check names above. `reason`: one or two sentences, in English, required for a fail or any citation change.
- `citations`: the final gold list after your fixes; `[]` for types F and G.
- Do not edit questions or answers. If only a rewrite would save the item, fail it and say what to change.

Then reply with: items passed, failed, and items with citation changes.
