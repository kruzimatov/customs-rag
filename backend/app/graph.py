"""LangGraph answering flow: rewrite -> retrieve and rerank -> evidence gate -> decide -> generate -> verify.

decide (DECIDE=1) returns a verdict and the shown пункты that state each asked item; code routes ambiguous questions
to clarify, not-in-context ones to not_found, and lets generate read and cite only the selected пункты.

Run: python -m app.graph   (paid: a few LLM calls)
"""
import re
import uuid

import psycopg
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg.rows import dict_row

from app import config, prompts
from app.rag import gaps
from app.retrieval import HybridRetriever, documents, neighbour_documents, neighbour_ids, rank, round_robin, search_both
from app.state import Decision, DecisionItem, QuotedDecision, QuotedSentence, Ranking, Rewrite, Selection, SplitRewrite, State, answer_schema

NOT_FOUND = "В предоставленных документах ответ не найден."

llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT)
answer_llm = ChatOpenAI(model=config.ANSWER_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT)
gap_llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT, max_tokens=config.GAP_OUT_TOKENS)
retriever = HybridRetriever(k=config.RERANK_POOL)


def rewrite(state: State):
    schema, prompt = (SplitRewrite, prompts.REWRITE + prompts.SPLIT_RULE.format(n=config.DECOMPOSE_MAX)) if config.SPLIT_SEARCH else (Rewrite, prompts.REWRITE)
    r = llm.with_structured_output(schema).invoke([SystemMessage(prompt), *state["messages"][-config.HISTORY:]])
    parts = list(dict.fromkeys(p.strip() for p in getattr(r, "parts", []) if p.strip()))[:config.DECOMPOSE_MAX]
    return {"question": r.question, "parts": parts if len(parts) > 1 else [], "clarification": r.clarification,
            "answer": [], "selected": [], "feedback": "", "attempts": 0}


def listing(docs):
    """Candidates as the LLM reranker and the gap judge read them: ID, end of the heading path, best window."""
    return "\n\n".join(f"[{d.metadata['id']}] {d.metadata['path'][-config.PATH_TAIL:]}\n{d.metadata['snippet'][:config.RERANK_CHARS]}" for d in docs)


def rerank(question, docs, mode=None):
    """The LLM picks the TOP_K candidates that answer the question; the pool's own order fills any gap."""
    task = f"Вопрос: {question}\n\nВерни не более {config.TOP_K} ID.\n\nПункты:\n{listing(docs)}"
    schema, prompt = (Selection, prompts.RERANK_SET) if (mode or config.RERANK_MODE) == "set" else (Ranking, prompts.RERANK)
    ranking = llm.with_structured_output(schema).invoke([SystemMessage(prompt), HumanMessage(task)])
    by_id = {d.metadata["id"]: d for d in docs}
    picked = [i for i in dict.fromkeys(ranking.ids) if i in by_id][:config.TOP_K]
    rest = [i for i in by_id if i not in picked]
    return [by_id[i] for i in picked + rest[:config.TOP_K - len(picked)]], picked


def find(question, user=None, parts=()):
    """Hybrid pool, then the LLM reranker: (answer documents, LLM-picked IDs, pool IDs). Eval replaces it to fix the context.
    With sub-questions, each is searched and cross-encoded alone and the pools share the slots; the reranker then picks a covering set."""
    if len(parts) > 1:  # ponytail: one Modal call per part; batch all pairs in one call if latency matters
        pool = round_robin([documents(rank(p, search_both(p, None)), config.RERANK_POOL) for p in parts], config.RERANK_POOL)
    else:
        pool = documents(rank(question, search_both(question, user)), config.RERANK_POOL) if user else retriever.invoke(question)
    docs, picked = rerank(question, pool, "set" if len(parts) > 1 else None)
    return docs, picked, [d.metadata["id"] for d in pool]


def retrieve(state: State):
    user = next((m.content for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None)
    docs, picked, candidates = find(state["question"], user, state.get("parts") or ())
    if config.GAP_SEARCH and on_topic(docs):  # off-topic questions skip the extra calls
        docs += gap_documents(state["question"], docs)
    if config.ANSWER_NEIGHBOURS:  # rules run over neighbouring пункты; the picked ones bring theirs along
        near = neighbour_documents(picked, config.ANSWER_NEIGHBOURS, {d.metadata["id"] for d in docs})
        docs += [d.model_copy(update={"metadata": {**d.metadata, "context_only": not config.NEIGHBOURS_CITABLE}}) for d in near]
    return {"docs": docs, "candidates": candidates}


def gap_documents(question, docs):
    """пункты stating what the shown ones miss: each gap query searched and cross-encoded like a question, best new ones kept."""
    queries = gaps.find_gaps(gap_llm, question, listing(docs))
    found = [documents(rank(q, search_both(q, None)), config.RERANK_POOL) for q in queries]  # ponytail: one search per gap, sequential
    by_id = {d.metadata["id"]: d for ds in found for d in ds}
    add = gaps.fill([d.metadata["id"] for d in docs], [[d.metadata["id"] for d in ds] for ds in found],
                    config.GAP_PER_QUERY, config.GAP_LOOK, config.GAP_MAX_ADD)
    return [by_id[i] for i in add]


def on_topic(docs):
    """Off-topic gate (an off-topic question scores about 0.31); real questions, answerable or not, pass it."""
    return max((d.metadata["best_similarity"] for d in docs), default=0) >= config.MIN_SIMILARITY


def decide(state: State):
    """The model names the asked items and the shown пункты stating each; IDs it was not shown are dropped.
    DECIDE_RULE=quote: each пункт comes with copied words, and code keeps it only if the words are really in it."""
    task = f"Пункты:\n{context(state['docs'])}\n\nВопрос: {state['question']}"
    texts = {doc.metadata["id"]: doc.page_content for doc in state["docs"] if not doc.metadata.get("context_only")}
    quote = config.DECIDE_RULE == "quote"
    d = answer_llm.with_structured_output(QuotedDecision if quote else Decision).invoke(
        [SystemMessage(prompts.DECIDE_RULES[config.DECIDE_RULE]), HumanMessage(task)])
    return verdict_update(proven(d, texts) if quote else d, set(texts))


def proven(d: QuotedDecision, texts: dict[str, str]) -> Decision:
    """The decision with only the пункты whose quoted words are in their text; an item with none left names no пункт."""
    def ok(e):
        i = shown_id(e.id, set(texts))
        return i is not None and quoted(e.quote, texts[i])
    return Decision(verdict=d.verdict, clarification=d.clarification,
                    items=[DecisionItem(item=it.item, ids=[e.id for e in it.evidence if ok(e)]) for it in d.items])


def verdict_update(d: Decision, shown: set[str]) -> dict:
    """Code, not the model, has the last word: outside an ask-back, the shown пункты Decide names are the verdict.
    Named пункты mean answer (even under not_in_context); none means not found (even under sufficient)."""
    if d.verdict == "ambiguous_query":
        return {"selected": [], "clarification": d.clarification or prompts.CLARIFY_FALLBACK}
    named = (shown_id(i, shown) for item in d.items for i in item.ids)
    return {"selected": list(dict.fromkeys(i for i in named if i)), "clarification": None}


def shown_id(raw: str, shown: set[str]) -> str | None:
    """The shown ID the model meant: exact, or with words appended after it ("a/p-2 п. 2 е)")."""
    i = _id(raw)
    return i if i in shown else max((s for s in shown if i.startswith(s + " ")), key=len, default=None)


def answer_docs(state: State):
    """What generate reads and may cite: the decide step's selection when there is one, else every shown пункт."""
    picks = state.get("selected") or []
    chosen = set(picks) | set(neighbour_ids(picks, config.DECIDE_NEIGHBOURS, set()))  # a rule often runs over the next пункты
    return [d for d in state["docs"] if d.metadata["id"] in chosen] if picks else state["docs"]


def answer_system(decided: bool = False):
    """decided: Decide already found the пункты, so the answer step gets no rule for refusing."""
    rules = [prompts.CITE_RULES[config.CITE_RULE]] + [prompts.QUOTE_RULE] * config.CITE_QUOTES
    rules += [prompts.CONTEXT_RULE] * (config.ANSWER_NEIGHBOURS > 0 and not config.NEIGHBOURS_CITABLE)
    rules += [prompts.ACT_RULE] * config.CONTEXT_BY_ACT
    found_rule = "" if decided else prompts.FOUND_RULES[config.CHECK_RULE if config.ANSWER_CHECK else "found"]
    return prompts.ANSWER.format(cite_rule="\n".join(rules), found_rule=found_rule)


def _id(raw):
    return raw.strip().strip("[]").strip()  # the model sometimes copies the brackets around an ID


def _sentence(s):
    if not isinstance(s, QuotedSentence):
        return {"text": s.text, "citation_ids": [_id(i) for i in s.citation_ids]}
    ids = [_id(e.id) for e in s.evidence]
    return {"text": s.text, "citation_ids": list(dict.fromkeys(ids)), "quotes": [[i, e.quote] for i, e in zip(ids, s.evidence)]}


def context(docs):
    """The пункты as the answer step reads them; with CONTEXT_BY_ACT, grouped under their act, best-ranked act first."""
    label = lambda d: " (только контекст)" if d.metadata.get("context_only") else ""
    show = lambda d: f"[{d.metadata['id']}]{label(d)} {d.metadata['path']}\n{d.page_content}"
    if not config.CONTEXT_BY_ACT:
        return "\n\n".join(show(d) for d in docs)
    acts: dict[str, list] = {}
    for d in docs:
        acts.setdefault(d.metadata["lex_id"], []).append(d)
    return "\n\n".join(f"=== Акт {n}: {group[0].metadata['path'].split(' > ')[0]}\n\n" + "\n\n".join(show(d) for d in group)
                       for n, group in enumerate(acts.values(), 1))


def generate(state: State):
    task = f"Пункты:\n{context(answer_docs(state))}\n\nВопрос: {state['question']}"
    if state["feedback"]:
        task += f"\n\nПредыдущий ответ отклонён: {state['feedback']}"
    ask = lambda check, decided: answer_llm.with_structured_output(answer_schema(config.CITE_QUOTES, check)).invoke(
        [SystemMessage(answer_system(decided)), HumanMessage(task)])
    a = ask(config.ANSWER_CHECK, False)
    found = a.verdict == "sufficient" if config.ANSWER_CHECK else a.found
    clarification = a.clarification if config.ANSWER_CHECK and a.verdict == "ambiguous_query" else None
    if not (found and a.sentences) and state.get("selected"):  # Decide owns the status; a refusal here is asked again without the refusal rule
        a, clarification = ask(False, True), None
        found = bool(a.sentences)
    out = {"answer": [_sentence(s) for s in a.sentences] if found else [], "attempts": state["attempts"] + 1}
    if config.ANSWER_CHECK:  # an ambiguous question goes back to the user instead of to not_found
        out["clarification"] = clarification
    return out


def _words(text):
    return re.sub(r"\W+", " ", text.lower()).strip()


def quoted(quote, text):
    """True if every part of the quote between ellipses is in the text, ignoring case and punctuation:
    word for word, or with at least QUOTE_MATCH of its words and all of its numbers present (small copying slips)."""
    words = _words(text)
    vocab = set(words.split())
    parts = [p for p in (_words(part) for part in re.split(r"\.\.\.|…", quote)) if p]
    share = lambda p: sum(w in vocab for w in p.split()) / len(p.split())
    numbers_kept = lambda p: all(w in vocab for w in p.split() if any(c.isdigit() for c in w))  # a wrong number never passes
    return bool(parts) and all(p in words or (share(p) >= config.QUOTE_MATCH and numbers_kept(p)) for p in parts)


def verify(state: State):
    citable = {d.metadata["id"]: d.page_content for d in answer_docs(state) if not d.metadata.get("context_only")}
    bad = [s["text"] for s in state["answer"] if not s["citation_ids"] or set(s["citation_ids"]) - citable.keys()]
    misquoted = [f"[{i}] {q}" for s in state["answer"] for i, q in s.get("quotes", []) if i in citable and not quoted(q, citable[i])]
    problems = [f"эти предложения без допустимых ссылок: {bad}"] * bool(bad)
    problems += [f"этих цитат нет в указанных пунктах: {misquoted}"] * bool(misquoted)
    return {"feedback": "; ".join(problems)}


def clarify(state: State):
    return {"status": "clarification_needed", "messages": [AIMessage(state["clarification"])]}


def not_found(state: State):
    return {"status": "not_found", "answer": [], "messages": [AIMessage(NOT_FOUND)]}


def group_sentences(answer):
    """Consecutive sentences with the same sources share one citation mark: [(texts, ids), ...]."""
    groups = []
    for s in answer:
        if groups and groups[-1][1] == s["citation_ids"]:
            groups[-1][0].append(s["text"])
        else:
            groups.append(([s["text"]], s["citation_ids"]))
    return groups


def respond(state: State):
    text = " ".join(f"{' '.join(texts)} [{', '.join(ids)}]" for texts, ids in group_sentences(state["answer"]))
    return {"status": "answered", "messages": [AIMessage(text)]}


def after_rewrite(state: State):
    return "clarify" if state["clarification"] else "retrieve"


def after_retrieve(state: State):
    if not on_topic(state["docs"]):
        return "not_found"
    return "decide" if config.DECIDE else "generate"


def after_decide(state: State):
    if state.get("clarification"):
        return "clarify"
    return "generate" if state.get("selected") else "not_found"


def after_verify(state: State):
    if not state["answer"]:
        return "clarify" if state.get("clarification") else "not_found"
    if not state["feedback"]:
        return "respond"
    return "generate" if state["attempts"] < config.MAX_ATTEMPTS else "not_found"


def build(checkpointer=None):
    g = StateGraph(State)
    for node in (rewrite, retrieve, decide, generate, verify, clarify, not_found, respond):
        g.add_node(node.__name__, node)
    g.add_edge(START, "rewrite")
    g.add_conditional_edges("rewrite", after_rewrite, ["clarify", "retrieve"])
    g.add_conditional_edges("retrieve", after_retrieve, ["decide", "generate", "not_found"])
    g.add_conditional_edges("decide", after_decide, ["clarify", "generate", "not_found"])
    g.add_edge("generate", "verify")
    g.add_conditional_edges("verify", after_verify, ["respond", "generate", "not_found", "clarify"])
    for node in ("clarify", "not_found", "respond"):
        g.add_edge(node, END)
    return g.compile(checkpointer=checkpointer)


def postgres_checkpointer():
    """Chat memory in our Postgres; conversation_id is the LangGraph thread_id."""
    conn = psycopg.Connection.connect(config.DATABASE_URL, autocommit=True, prepare_threshold=0, row_factory=dict_row)
    saver = PostgresSaver(conn)
    saver.setup()
    return saver


def ask(graph, question, conversation_id):
    out = graph.invoke({"messages": [HumanMessage(question)]}, {"configurable": {"thread_id": conversation_id}})
    return {
        "status": out["status"],
        "text": out["messages"][-1].content,
        "answer": out.get("answer", []),
        "sources": [{**d.metadata, "text": d.page_content} for d in out.get("docs", [])]
        if out["status"] == "answered"
        else [],
    }


if __name__ == "__main__":
    graph = build(postgres_checkpointer())
    cid = str(uuid.uuid4())
    for q, new_chat in [
        ("Какие документы перевозчик представляет при ввозе товаров автомобильным транспортом?", False),
        ("А при водном транспорте?", False),
        ("Как приготовить плов?", True),
        ("пошлина?", True),
    ]:
        if new_chat:
            cid = str(uuid.uuid4())
        r = ask(graph, q, cid)
        print(f"\nQ: {q}\n[{r['status']}] {r['text'][:600]}")
