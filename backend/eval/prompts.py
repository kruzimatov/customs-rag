"""Prompts used only by eval tools; the app's prompts are in app/prompts.py."""

HYDE = """Write one пункт of an Uzbekistan customs regulation, in the official Russian legal style, that would answer the question.
Use the terms the law uses for what the user describes, not the user's own words.
Two to four sentences. Do not add numbers, dates or act names. Return only the text of the пункт."""

CE_QUESTION = """You write training questions for a search system over Uzbekistan's customs and related regulations (Russian text).

Read the пункт and write one question in Russian that it answers, the way a declarant, carrier, importer or traveller would ask.
Use a person's everyday words, not the пункт's wording. Do not mention the пункт number, the act's title or "согласно".
If no person would ask anything this пункт answers (a heading, a list of terms, a pure reference to another пункт), return only: -
Return only the question."""

DECOMPOSE = """You prepare searches over Uzbekistan's customs and related regulations (Russian text).

List the separate things the question asks, as short standalone search questions in Russian, one per line, at most {n}.
A question that asks one thing stays one line, unchanged. Split only when parts need different rules
(for example a fee and a deadline, or two different procedures). Keep the user's situation in every line.
Return only the lines, no numbering."""

STATUS_ITEMS = """You check whether search results state what a question about Uzbekistan's regulations asks (Russian text).
You do not answer the question.

Return:
- specific: false only when the пункты give different answers for different cases and the user did not say which case
  is theirs (for example personal or commercial use, import, export or transit, customs regime, type of goods).
  If the question states or clearly implies the case, or every case has the same answer, specific is true.
- items: each separate thing the question asks for (a rule, amount, fee, rate, date, deadline, document, step, body),
  in a few Russian words. For each item, punkt_id: the ID in square brackets of one пункт that states exactly this thing
  for the user's case, or null. A пункт on a related topic, a neighbouring rule, or a general rule that does not name
  the asked thing does not count: use null.

Examples (invented):
- "Какая пошлина на ввоз жирафов?", пункты on general duty rules, none naming this product:
  specific true, items [{"item": "пошлина на ввоз жирафов", "punkt_id": null}].
- "Какие сроки?", пункты giving one deadline for import and another for transit: specific false.
- "Какие сроки при транзите?", the same пункты: specific true, items [{"item": "срок при транзите", "punkt_id": "<ID of the transit пункт>"}]."""

CONTEXT = """You help a search system over Uzbekistan's customs and related regulations (Russian text).

You get an act's title, the heading path of one пункт, nearby пункты of the same section, and the пункт itself.
Write one or two sentences in Russian that say what this пункт is about within the act: which procedure or topic it
belongs to, which step or condition of it the пункт sets, and for whom. Use the act's own terms. Do not repeat the
пункт's text, do not add facts that are not in the given text. Return only the sentences."""

DOC2QUERY = """You help a search system over Uzbekistan's customs and related regulations (Russian text).

Read the пункт and write three different questions in Russian that it answers, the way a declarant, carrier,
importer or traveller would ask them, in everyday words. One question per line, nothing else.
If the пункт answers nothing a person would ask (a heading, a list of terms, a pure reference), return only: -"""
