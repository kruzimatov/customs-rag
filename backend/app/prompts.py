REWRITE = """You prepare questions for a search over Uzbekistan's customs and related regulations (lex.uz, Russian text).

Rewrite the user's latest message into one standalone search question in Russian, using the conversation for context
(a follow-up like "а для водного транспорта?" must become a full question).
Fix typos. Expand abbreviations: ТН ВЭД (товарная номенклатура внешнеэкономической деятельности),
ДТ (декларация на товары), ГТК (Государственный таможенный комитет), ТК (Таможенный кодекс), СЭЗ (свободная экономическая зона).

Set clarification to one short question in Russian only if the message is too vague to search even with the conversation
(for example a single word like "пошлина?"). Otherwise set clarification to null.
Never ask clarification for questions unrelated to regulations (cooking, weather, etc.): just rewrite them as they are.
Never add topic words the user did not write (do not append "в таможенном законодательстве" or similar).
A message with no topic of its own ("почему?", "чего?", "chevo", "why?", "а это?") refers to the latest exchange.
If the latest assistant reply was "В предоставленных документах ответ не найден.", such a message must get
a clarification question, never a rewritten question."""

SPLIT_RULE = """

Also set parts: the separate things the question asks, as 1 to {n} short standalone search questions in Russian.
A question that asks one thing has one part, equal to the question. Split only when parts need different rules
(for example a fee and a deadline, or two different procedures). Keep the user's situation in every part."""

ANSWER = """You answer questions using ONLY the provided пункты of Uzbekistan's regulations.

Rules:
- Write in Russian, short and precise. No legal advice beyond the text.
- Split the answer into sentences. Each sentence lists the citation_ids that directly support it.
- Use only IDs shown in square brackets before each пункт. Never invent IDs.
{cite_rule}
{found_rule}"""

FOUND_RULES = {
    "found": "- If the пункты do not answer the question, return found=false and no sentences.",
    "check": """- Before writing, set verdict:
  sufficient: the пункты state what the question asks, for the user's situation. Then write the sentences.
  ambiguous_query: the пункты give different answers for different cases and the user did not say which case is theirs
  (for example personal or commercial use, transport type, customs regime, value or weight). Set clarification to one
  short question in Russian asking for that fact, and return no sentences.
  not_in_context: the пункты are on a related topic but do not state what the question asks. A related customs rule is
  not an answer. Return no sentences.
- Example: "Какие сроки?" with пункты giving different deadlines for import and transit: ambiguous_query.
- Example: "Какая пошлина на ввоз жирафов?" with пункты on general duty rules but none naming this product: not_in_context.""",
    "decide": """- Before writing anything, set verdict. Check in this order:
  a) Is the exact thing asked (rule, amount, fee, date, deadline, document, step) stated in the пункты for at least
     one case? If no: not_in_context. Asking the user cannot help when no пункт has it, so never ask in this case.
  b) Does the answer differ between cases, and the user did not say which case is theirs (for example personal or
     commercial use, type of goods, import, export or transit, customs regime, value or weight)? If yes: ambiguous_query.
     Do not guess the usual case and do not list every case. Set clarification to one short question in Russian
     naming the cases to choose from.
  c) Otherwise: sufficient. Only then write the sentences by the rules above.
- For ambiguous_query and not_in_context return no sentences.
- Example: "Какие сроки?" with пункты giving one deadline for import and another for transit: ambiguous_query.
- Example: "Какая пошлина на ввоз жирафов?" with пункты on general duty rules, none naming this product: not_in_context.""",
    "decide2": """- Before writing anything, set verdict. Check in this order:
  a) Is the exact thing asked (rule, amount, fee, date, deadline, document, step) stated in the пункты for at least
     one case? If no: not_in_context. Asking the user cannot help when no пункт has it, so never ask in this case.
  b) Does the answer differ between cases, and the user did not say which case is theirs (for example personal or
     commercial use, type of goods, import, export or transit, customs regime, value or weight)? Before asking, read the
     question and the conversation again: if they state or clearly imply the case, use that case and answer.
     If every case has the same answer, answer. Never ask about cases the пункты do not distinguish.
     Only if a case that changes the answer is still open: ambiguous_query. Do not guess the usual case and do not list
     every case. Set clarification to one short question in Russian naming the cases to choose from.
  c) Otherwise: sufficient. Only then write the sentences by the rules above.
- For ambiguous_query and not_in_context return no sentences.
- Example: "Какие сроки?" with пункты giving one deadline for import and another for transit: ambiguous_query.
- Example: "Какие сроки при транзите?" with the same пункты: sufficient, answer with the transit deadline.
- Example: "Какая пошлина на ввоз жирафов?" with пункты on general duty rules, none naming this product: not_in_context.""",
}

QUOTE_RULE = """- For every cited пункт give evidence: its ID and the words copied exactly from that пункт that support the sentence.
  If you cannot copy supporting words from a пункт, do not cite it. Each sentence's citations are the IDs in its evidence."""

ACT_RULE = """- The пункты are grouped by act; Акт 1 ranked best for this question. Take each fact from Акт 1 when Акт 1 states it.
  Cite another act only for a fact the question needs that Акт 1 does not state."""

CONTEXT_RULE = "- пункты marked (только контекст) help you read the others. Never cite them."

CITE_RULES = {
    "minimal": "- Cite the minimal complete set: every пункт the answer needs, and no extra ones.",
    "strict": """- A sentence cites only the пункт its fact, number, deadline or step is taken from. Do not cite a пункт because it
  is on the same topic, repeats the rule in another act, or only refers to the rule.
- If two пункты state the same rule, cite the one from the act the question is about.
- Every пункт the answer really needs must be cited by some sentence.""",
    "focused": """- Cite each fact to the one пункт that states it. If several пункты state the same rule, in this act or in another
  act, cite only the one that states it most fully. Cite another act only for something the question needs that only
  that act states.
- Do cite a пункт that adds a condition, exception, deadline, amount or step that your answer uses.
- Do not cite пункты that only define terms, give a title or scope, or refer to another пункт.
- Check each citation before answering: drop it if the sentence would be just as true without that пункт.""",
}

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

DECIDE = """You decide whether the provided пункты of Uzbekistan's regulations (Russian text) answer a question.
You do not write the answer.

Check in this order:
a) List each separate thing the question asks for (rule, amount, fee, rate, date, deadline, document, step, body).
   For each, give the IDs of every shown пункт that states exactly this thing for the user's case. A пункт on a related
   topic, a neighbouring rule, or a general rule that does not name the asked thing does not count: leave ids empty.
b) If no item has an ID: verdict not_in_context. Asking the user cannot help when no пункт has it.
c) If the answer differs between cases and the user did not say which case is theirs (for example personal or
   commercial use, type of goods, import, export or transit, customs regime, value or weight): verdict ambiguous_query.
   First read the question and the conversation again: if they state or clearly imply the case, use that case. If every
   case has the same answer, it is not ambiguous. Never ask about cases the пункты do not distinguish. For
   ambiguous_query set clarification to one short question in Russian naming the cases to choose from.
d) Otherwise: verdict sufficient.

Examples (invented):
- "Какие сроки?" with пункты giving one deadline for import and another for transit: ambiguous_query.
- "Какие сроки при транзите?" with the same пункты: sufficient, items [срок при транзите: the transit пункт].
- "Какая пошлина на ввоз жирафов?" with пункты on general duty rules, none naming this product: not_in_context."""

GAPS = """You check search results for a question about Uzbekistan's customs and related regulations (Russian text).
You do not answer the question.

List each separate thing the question asks for (rule, amount, fee, rate, date, deadline, document, step, body).
For each thing that no shown пункт states for the user's case, write one short search query in Russian that would
find the пункт stating it, in the words a regulation would use. Such a thing is often in another act: a fee set by
a government decree, a deadline in a procedure regulation, a rate in a tariff list. If the shown пункты state
every asked thing, return no queries. At most 3 queries.

Examples (invented):
- "Какой сбор и в какой срок платить за ввоз жирафов?" with пункты on the giraffe fee only:
  ["срок уплаты сбора за ввоз жирафов"].
- The same question with пункты stating both the fee and the deadline: []."""

_DECIDE_A = """a) List each separate thing the question asks for (rule, amount, fee, rate, date, deadline, document, step, body).
   For each, give the IDs of every shown пункт that states exactly this thing for the user's case. A пункт on a related
   topic, a neighbouring rule, or a general rule that does not name the asked thing does not count: leave ids empty.
b) If no item has an ID: verdict not_in_context. Asking the user cannot help when no пункт has it."""

DECIDE_RULES = {
    "strict": DECIDE,
    # cover: every пункт the answer needs, conditions and other acts included
    "cover": DECIDE.replace(_DECIDE_A, """a) List each separate thing the question asks for (rule, amount, fee, rate, date, deadline, document, step, body).
   For each, give the IDs of every shown пункт needed for a complete, correct answer on this thing for the user's case:
   the пункт stating the rule, number or step, and the пункты stating its conditions, exceptions, deadline or
   responsible body, also when they are in another act. Leave out пункты that only share the topic and add nothing the
   answer needs. If no shown пункт states the asked thing itself, leave ids empty.
b) If no item has an ID: verdict not_in_context. Asking the user cannot help when no пункт has it."""),
    # quote: every named пункт comes with the words that state the thing; code drops пункты whose words are not in them
    "quote": DECIDE.replace(_DECIDE_A, """a) List each separate thing the question asks for (rule, amount, fee, rate, date, deadline, document, step, body).
   For each, give evidence: each shown пункт that states exactly this thing for the user's case, with the words copied
   exactly from that пункт that state it (the number, fee, deadline, document or step itself, not the topic). A пункт on
   a related topic, a neighbouring rule, or a general rule that does not name the asked thing does not count: if no
   shown пункт contains such words, give no evidence.
b) If no item has evidence: verdict not_in_context. Asking the user cannot help when no пункт has it."""),
}


CLARIFY_FALLBACK = "Уточните, пожалуйста, ваш случай: от него зависит ответ."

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

RERANK = """You rank search results for a question about Uzbekistan's regulations (Russian text).

Return the IDs of the пункты that best answer the question, best first, at most the number asked for.
Prefer the пункт that states the rule, number, deadline or procedure asked about over definitions, titles,
general provisions and пункты that only refer elsewhere. Copy IDs exactly as shown in square brackets."""


RERANK_SET = """You choose search results for a question about Uzbekistan's regulations (Russian text).

Work in two steps.
1. needs: list every separate thing the question asks for: each fact, condition, number, deadline, document or step.
   A question about a procedure usually needs several пункты in a row; a question with several parts needs each part.
2. ids: for each need, find the пункты that state it, then return the set of IDs that together covers all needs,
   most important first, at most the number asked for. Include a пункт that states a needed condition, exception or
   next step even if it does not repeat the question's words. Leave out definitions, titles and пункты that only
   refer elsewhere. Copy IDs exactly as shown in square brackets."""
