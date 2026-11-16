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
}

QUOTE_RULE = """- For every cited пункт give evidence: its ID and the words copied exactly from that пункт that support the sentence.
  If you cannot copy supporting words from a пункт, do not cite it. Each sentence's citations are the IDs in its evidence."""

CONTEXT_RULE = "- пункты marked (только контекст) help you read the others. Never cite them."

CITE_RULES = {
    "minimal": "- Cite the minimal complete set: every пункт the answer needs, and no extra ones.",
    "strict": """- A sentence cites only the пункт its fact, number, deadline or step is taken from. Do not cite a пункт because it
  is on the same topic, repeats the rule in another act, or only refers to the rule.
- If two пункты state the same rule, cite the one from the act the question is about.
- Every пункт the answer really needs must be cited by some sentence.""",
}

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
