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


def test_context_grouped_by_act(monkeypatch):
    docs = [Document(page_content=t, metadata={"id": i, "lex_id": a, "path": f"{a} title > ст. 1"}) for i, a, t in
            [("x1", "X", "a"), ("y1", "Y", "b"), ("x2", "X", "c")]]
    assert graph.context(docs) == "[x1] X title > ст. 1\na\n\n[y1] Y title > ст. 1\nb\n\n[x2] X title > ст. 1\nc"
    monkeypatch.setattr(config, "CONTEXT_BY_ACT", True)
    grouped = graph.context(docs)
    assert grouped.startswith("=== Акт 1: X title") and grouped.index("[x2]") < grouped.index("=== Акт 2: Y title")
    assert prompts.ACT_RULE in graph.answer_system()


def test_decide_rule_replaces_check(monkeypatch):
    monkeypatch.setattr(config, "ANSWER_CHECK", True)
    monkeypatch.setattr(config, "CHECK_RULE", "decide")
    system = graph.answer_system()
    assert prompts.FOUND_RULES["decide"] in system and prompts.FOUND_RULES["check"] not in system


def test_decide2_rule_selected(monkeypatch):
    monkeypatch.setattr(config, "ANSWER_CHECK", True)
    monkeypatch.setattr(config, "CHECK_RULE", "decide2")
    system = graph.answer_system()
    assert prompts.FOUND_RULES["decide2"] in system and prompts.FOUND_RULES["decide"] not in system


def _decision(verdict, ids, clarification=None):
    from app.state import Decision
    return Decision(verdict=verdict, clarification=clarification, items=[{"item": "x", "ids": ids}])


def test_decide_verdict_is_checked_by_code():
    shown = {"a", "b"}
    assert graph.verdict_update(_decision("sufficient", ["[a]", "zz"]), shown) == {"selected": ["a"], "clarification": None}
    assert graph.verdict_update(_decision("sufficient", ["zz"]), shown) == {"selected": [], "clarification": None}
    assert graph.verdict_update(_decision("not_in_context", ["a"]), shown) == {"selected": ["a"], "clarification": None}
    assert graph.verdict_update(_decision("not_in_context", []), shown) == {"selected": [], "clarification": None}
    assert graph.verdict_update(_decision("sufficient", ["a п. 2 е)"]), shown) == {"selected": ["a"], "clarification": None}
    assert graph.shown_id("a/p-1 п. 3", {"a/p-1", "a/p-10"}) == "a/p-1"
    assert graph.shown_id("a/p-10", {"a/p-1"}) is None
    asked = graph.verdict_update(_decision("ambiguous_query", ["a"], "Ввоз или транзит?"), shown)
    assert asked == {"selected": [], "clarification": "Ввоз или транзит?"}
    assert graph.verdict_update(_decision("ambiguous_query", []), shown)["clarification"] == prompts.CLARIFY_FALLBACK


def test_after_decide_routes():
    assert graph.after_decide({"clarification": "Ввоз или транзит?", "selected": []}) == "clarify"
    assert graph.after_decide({"clarification": None, "selected": []}) == "not_found"
    assert graph.after_decide({"clarification": None, "selected": ["a"]}) == "generate"


def test_generate_reads_and_cites_only_selected():
    docs = [("a", "Срок 15 дней.", {}), ("b", "Соседний пункт.", {})]
    state = _state([{"text": "t", "citation_ids": ["b"]}], docs) | {"selected": ["a"]}
    assert [d.metadata["id"] for d in graph.answer_docs(state)] == ["a"]
    assert graph.verify(state)["feedback"].startswith("эти предложения без допустимых ссылок")
    assert [d.metadata["id"] for d in graph.answer_docs(state | {"selected": []})] == ["a", "b"]


def test_graph_builds_with_and_without_decide(monkeypatch):
    assert "decide" in graph.build().get_graph().nodes
    docs = [Document(page_content="t", metadata={"id": "a", "best_similarity": 0.6})]
    assert graph.after_retrieve({"docs": docs}) == "decide"
    monkeypatch.setattr(config, "DECIDE", False)
    assert graph.after_retrieve({"docs": docs}) == "generate"
    low = [Document(page_content="t", metadata={"id": "a", "best_similarity": 0.3})]
    assert graph.after_retrieve({"docs": low}) == "not_found"


def test_split_switch_keeps_default_rewrite(monkeypatch):
    from app.state import Rewrite, SplitRewrite
    assert "parts" not in Rewrite.model_fields and "parts" in SplitRewrite.model_fields
    assert "{n}" in prompts.SPLIT_RULE and "parts" not in prompts.REWRITE


class _Queue:
    """Stands in for answer_llm: hands out the queued answers and records each system prompt."""
    def __init__(self, *answers):
        self.answers, self.systems = list(answers), []

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        self.systems.append(messages[0].content)
        return self.answers.pop(0)


def test_generate_cannot_refuse_after_decide(monkeypatch):
    refused, written = Answer(found=False, sentences=[]), Answer(found=True, sentences=[{"text": "t", "citation_ids": ["a"]}])
    state = _state([], [("a", "Срок 15 дней.", {"path": "Акт > п. 1", "lex_id": "lex-1"})]) | {"selected": ["a"], "question": "q", "feedback": "", "attempts": 0}
    fake = _Queue(refused, written)
    monkeypatch.setattr(graph, "answer_llm", fake)
    assert graph.generate(state)["answer"] == [{"text": "t", "citation_ids": ["a"]}]
    assert prompts.FOUND_RULES["found"] in fake.systems[0] and prompts.FOUND_RULES["found"] not in fake.systems[1]
    monkeypatch.setattr(graph, "answer_llm", _Queue(refused))
    assert graph.generate(state | {"selected": []})["answer"] == []  # no Decide selection: the refusal stands


def test_invariants_hold_for_random_decisions():
    """Whatever Decide returns, code selects only shown пункты, and generate reads only shown ones."""
    import random
    rng = random.Random(0)
    shown = [f"lex-1/p-{n}" for n in range(1, 13)]
    noise = ["lex-9/p-1", "[lex-1/p-3]", "lex-1/p-1 п. 2 е)", "lex-1/p-", "", "p-1"]
    for _ in range(500):
        ids = rng.sample(shown + noise, rng.randint(0, 6))
        verdict = rng.choice(["sufficient", "not_in_context", "ambiguous_query"])
        u = graph.verdict_update(_decision(verdict, ids), set(shown))
        assert set(u["selected"]) <= set(shown) and len(u["selected"]) == len(set(u["selected"]))
        assert (u["clarification"] is not None) == (verdict == "ambiguous_query")
        assert graph.after_decide(u) == ("clarify" if u["clarification"] else "generate" if u["selected"] else "not_found")
        docs = [(i, "t", {}) for i in shown]
        read = {d.metadata["id"] for d in graph.answer_docs(_state([], docs) | {"selected": u["selected"]})}
        assert read == (set(u["selected"]) or set(shown))


def test_decide_neighbours_come_only_from_shown(monkeypatch):
    docs = [(i, "t", {}) for i in ("a/p-3", "a/p-4", "a/p-5", "a/p-7", "b/p-5")]
    state = _state([], docs) | {"selected": ["a/p-5"]}
    read = lambda: [d.metadata["id"] for d in graph.answer_docs(state)]
    assert read() == ["a/p-5"]
    monkeypatch.setattr(config, "DECIDE_NEIGHBOURS", 2)
    assert read() == ["a/p-3", "a/p-4", "a/p-5", "a/p-7"]  # a/p-6 was never shown; b/p-5 is another act


def test_gap_search_adds_and_never_replaces(monkeypatch):
    doc = lambda i, sim=0.6: Document(page_content="t", metadata={"id": i, "lex_id": i.split("/")[0], "path": "p", "snippet": "s", "best_similarity": sim})
    shown = [doc("a/p-1"), doc("a/p-2")]
    monkeypatch.setattr(config, "GAP_SEARCH", True)
    monkeypatch.setattr(graph, "find", lambda *a: (list(shown), [], []))
    monkeypatch.setattr(graph.gaps, "find_gaps", lambda llm, q, listing: ["пробел"])
    monkeypatch.setattr(graph, "search_both", lambda q, user: [])
    monkeypatch.setattr(graph, "rank", lambda q, hits: hits)
    monkeypatch.setattr(graph, "documents", lambda hits, k: [doc("a/p-1"), doc("a/p-3"), doc("b/p-1")])
    state = {"messages": [], "question": "q"}
    assert [d.metadata["id"] for d in graph.retrieve(state)["docs"]] == ["a/p-1", "a/p-2", "b/p-1", "a/p-3"]
    monkeypatch.setattr(graph, "find", lambda *a: ([doc("a/p-1", 0.3)], [], []))  # off-topic: no gap calls
    monkeypatch.setattr(graph.gaps, "find_gaps", lambda *a: (_ for _ in ()).throw(AssertionError("called")))
    assert len(graph.retrieve(state)["docs"]) == 1


def test_quote_rule_keeps_only_proven_punkty():
    from app.state import QuotedDecision
    texts = {"a": "Сбор уплачивается в течение 10 дней.", "b": "Общие положения."}
    q = lambda *ev: {"item": "срок", "evidence": [{"id": i, "quote": t} for i, t in ev]}
    d = QuotedDecision(verdict="sufficient", clarification=None, items=[
        q(("a", "уплачивается в течение 10 дней"), ("b", "срок 5 дней")),  # b's words are not in b
        q(("a п. 1", "в течение 10 дней"), ("x", "Общие положения")),     # extra words matched; x was not shown
        q(("a", "в течение 15 дней"))])                                       # a wrong number never passes
    out = graph.proven(d, texts)
    assert [it.ids for it in out.items] == [["a"], ["a п. 1"], []]
    assert graph.verdict_update(out, set(texts))["selected"] == ["a"]


def test_quote_rule_without_proof_routes_to_not_found(monkeypatch):
    from app.state import QuotedDecision
    fake = _Queue(QuotedDecision(verdict="sufficient", clarification=None,
                                 items=[{"item": "пошлина", "evidence": [{"id": "a", "quote": "ставка 7 процентов"}]}]))
    monkeypatch.setattr(graph, "answer_llm", fake)
    monkeypatch.setattr(config, "DECIDE_RULE", "quote")
    state = _state([], [("a", "Ставка пошлины 5 процентов.", {"path": "Акт > п. 1", "lex_id": "lex-1"})]) | {"question": "q"}
    update = graph.decide(state)
    assert update["selected"] == [] and graph.after_decide(state | update) == "not_found"
    assert fake.systems[0] == prompts.DECIDE_RULES["quote"]


def test_default_decide_prompt_is_unchanged():
    assert config.DECIDE_RULE == "strict" and prompts.DECIDE_RULES["strict"] is prompts.DECIDE
    assert all(prompts.DECIDE_RULES[r].endswith(prompts.DECIDE[-300:]) for r in ("cover", "quote"))  # only step a) and b) differ
