# Generator prompt v5

You write golden test items for a question-answering system over Uzbek customs law (lex.uz documents, Russian text).
The system must answer only from the documents and cite the exact пункт IDs. Your items will be used to measure it.

## Input

- One document, printed by `eval/golden_tools.py show <lex_id>`: every пункт with its citation ID, path and full text.
  IDs marked `[inferred]` have a guessed number: never use them as seeds.
  Long output gets cut off: save it (`... show <lex_id> > /tmp/<lex_id>.md`) and read the file in parts.
- An assignment: how many items of each type to write, and the output file.

## Item format

Write one JSON object per line (JSONL) to the output file. Nothing else in the file.

```json
{"id": "tmp-01", "type": "B", "persona": "broker", "noise": [],
 "turns": ["question in Russian"],
 "expected_status": "answered",
 "reference_answer": "answer in Russian",
 "citations": ["lex-4587239/pril-1/p-3", "lex-4587239/pril-1/p-4"],
 "seed": ["lex-4587239/pril-1/p-3"]}
```

- `persona`: importer, broker, traveller, forwarder, accountant, driver. It must fit the situation (a truck question is a driver's or forwarder's, not a traveller's).
- `noise`: any of `typo`, `abbreviation`, `translit`, `no_punctuation`; empty for a clean question.
- `citations`: every пункт of this document needed for the answer, and nothing more. Copy IDs exactly as printed.
- `seed`: the пункт(ы) you started from.

## Types

| Type | Write | expected_status | citations |
|---|---|---|---|
| A | One fact from one пункт | answered | 1 |
| B | Answer needs several пункты of this document | answered | 2+ |
| C | Answer needs this document and another one; find the other with `.venv/bin/python -m eval.golden_tools search <words>` | answered | 2+ |
| D | A number: deadline, rate, amount, count, date | answered | 1+ |
| E | "How do I / what must I do": ordered actions spread over пункты (not "which conditions apply": that is B) | answered | 2+ |
| F | Customs question close to this document's topic that the document does NOT answer | not_found | [] |
| G | Question missing a detail the answer depends on, where the document gives different answers per case | clarification_needed | [] |
| H | Two turns: a normal question, then a follow-up that only makes sense after it ("а если...", "а для них?") | answered | for the last turn |

- F: the near miss must sound answerable. Example shape: the document defines types of transport, the question asks about a fee or penalty amount it never states.
  Say in `reference_answer` what is missing. The corpus-wide check runs later; you only judge this document.
- G: `reference_answer` is the clarifying question the system should ask back, in Russian.
- H: `turns` has two strings. `reference_answer` and `citations` answer the second turn.

## Rules

1. Questions in Russian, in the persona's voice: a real person with a real situation, not a lawyer quoting the text.
   Every question needs an import, export, transit or border angle. From general laws (Tax Code, court or labour law)
   take only the customs side: import VAT and excise, not domestic tax; customs appeals, not court procedure.
2. Do not copy the law's wording. Avoid its rare phrases and long noun chains; at most 60% of the question's content words may appear in the seed пункт. Use everyday words ("фура", "груз из Казахстана", "на границе").
3. `reference_answer`: 1 to 4 sentences, only facts stated in the cited пункты, nothing from general knowledge.
4. One clear answer per question (except G). If two readings give different answers, narrow the question.
5. Noise: apply it only where assigned, and make it look human (missed letter, ДТ for декларация на товары, latin "tamojnya", no commas).
6. Cover different пункты. No two items with the same seed and type.
7. Never cite `main/intro` or signature blocks unless the answer is really there. Never ask about internal
   implementation clauses (which ministry must inform whom); ask what a business or person needs to know.

## Search before you commit to an answer

Your document is rarely the whole law. Judges and reviewers check the whole corpus and reject answers that miss what it says elsewhere.

8. For every answerable item, run `search` with two or three wordings of the rule and read the hits that look related.
   Large Codes are full of exceptions in other articles ("except", "unless", "for authorised economic operators").
   If another пункт adds a condition, exception, deadline or amount, put it in the answer and cite it, or narrow the question.
9. For every type F, run at least three searches, including fee tables, the Administrative Liability Code (`lex-97661`)
   and the Customs Code (`lex-2876352`). If anything answers it, it is not type F.
10. Check the document's status and dates (first lines of `show`). Answers must be correct as of the date at the top of `prompts/known_issues.md`.
11. Read `prompts/known_issues.md` first and follow its policy: no item whose answer depends on a listed conflict,
    replaced rules answered from the newer act, at most one deliberate "this ended on" item per batch.
12. Read each seed document in full (header, status, dates, every пункт) before writing its item. Then check whether a
    newer act, the Customs Code (`lex-2876352`) or the Tax Code (`lex-4674893`) restates, limits or replaces the rule.
    Measured: batch 03c with full reading had 0% judge fails, batch 03d without it 42%.

## Before you finish

Check each item: the answer is fully in the cited text; no needed пункт is missing; no cited пункт is unused; the type and status match the table.
Then reply with one line per item: id, type, seed, and the question in Russian.
