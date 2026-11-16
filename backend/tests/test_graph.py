from langchain_core.documents import Document

from app import config, graph, prompts
from app.state import Answer, QuotedSentence, Sentence, answer_schema

OLD_ANSWER_TAIL = "- If the пункты do not answer the question, return found=false and no sentences."


def _state(answer, docs):
    return {"answer": answer, "docs": [Document(page_content=t, metadata={"id": i, **m}) for i, t, m in docs]}


def test_default_answer_step_is_unchanged():
    assert answer_schema(False, False) is Answer
    system = graph.answer_system()
    assert system.endswith(prompts.CITE_RULES["minimal"] + "\n" + OLD_ANSWER_TAIL)
    assert "verdict" not in system and "evidence" not in system


def test_switches_change_schema_and_prompt(monkeypatch):
    quoted = answer_schema(True, False)
    assert list(quoted.model_fields) == ["found", "sentences"]
    checked = answer_schema(True, True)
    assert list(checked.model_fields) == ["verdict", "clarification", "sentences"]
    monkeypatch.setattr(config, "CITE_QUOTES", True)
    monkeypatch.setattr(config, "ANSWER_CHECK", True)
    monkeypatch.setattr(config, "ANSWER_NEIGHBOURS", 1)
    system = graph.answer_system()
    assert prompts.QUOTE_RULE in system and prompts.FOUND_RULES["check"] in system and prompts.CONTEXT_RULE in system


def test_quoted_sentence_keeps_ids_and_quotes():
    s = QuotedSentence(text="t", evidence=[{"id": "a", "quote": "x"}, {"id": "a", "quote": "y"}, {"id": "b", "quote": "z"}])
    assert graph._sentence(s) == {"text": "t", "citation_ids": ["a", "b"], "quotes": [["a", "x"], ["a", "y"], ["b", "z"]]}
    assert graph._sentence(Sentence(text="t", citation_ids=["a"])) == {"text": "t", "citation_ids": ["a"]}
    assert graph._sentence(Sentence(text="t", citation_ids=["[a] "])) == {"text": "t", "citation_ids": ["a"]}
    assert graph._sentence(QuotedSentence(text="t", evidence=[{"id": "[b]", "quote": "z"}]))["citation_ids"] == ["b"]


def test_quoted_ignores_case_and_punctuation():
    text = "Декларация подаётся в течение 15 дней, со дня ввоза товаров."
    assert graph.quoted("в течение 15 дней со дня ввоза", text)
    assert graph.quoted("ДЕКЛАРАЦИЯ подаётся", text)
    assert not graph.quoted("в течение 30 дней", text)
    assert not graph.quoted("  ,. ", text)
    assert graph.quoted("Декларация подаётся ... со дня ввоза", text)
    assert graph.quoted("декларация подается в течение 15 дней со дня ввоза товаров", text)  # one letter differs
    assert not graph.quoted("Декларация подаётся ... в течение 30 суток после вывоза", text)
    assert not graph.quoted("декларация подаётся в течение 30 дней со дня ввоза товаров", text)  # 8 of 9 words, wrong number


def test_verify_checks_quotes_and_context_only():
    docs = [("a", "Срок подачи 15 дней.", {}), ("n", "Соседний пункт.", {"context_only": True})]
    ok = graph.verify(_state([{"text": "t", "citation_ids": ["a"], "quotes": [["a", "срок подачи 15 дней"]]}], docs))
    assert ok == {"feedback": ""}
    wrong_quote = graph.verify(_state([{"text": "t", "citation_ids": ["a"], "quotes": [["a", "30 дней"]]}], docs))
    assert "30 дней" in wrong_quote["feedback"]
    cites_context = graph.verify(_state([{"text": "t", "citation_ids": ["n"]}], docs))
    assert cites_context["feedback"].startswith("эти предложения без допустимых ссылок")


def test_empty_answer_goes_to_clarify_only_with_a_question():
    base = {"answer": [], "feedback": "", "attempts": 1}
    assert graph.after_verify({**base, "clarification": None}) == "not_found"
    assert graph.after_verify({**base, "clarification": "Для личного или коммерческого использования?"}) == "clarify"
