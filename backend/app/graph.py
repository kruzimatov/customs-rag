"""LangGraph answering flow: rewrite -> retrieve and rerank -> evidence check -> generate -> verify.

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
from app.retrieval import HybridRetriever, neighbour_documents
from app.state import QuotedSentence, Ranking, Rewrite, Selection, State, answer_schema

NOT_FOUND = "В предоставленных документах ответ не найден."

llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0)
retriever = HybridRetriever(k=config.RERANK_POOL)


def rewrite(state: State):
    r = llm.with_structured_output(Rewrite).invoke([SystemMessage(prompts.REWRITE), *state["messages"][-config.HISTORY:]])
    return {"question": r.question, "clarification": r.clarification, "answer": [], "feedback": "", "attempts": 0}


def rerank(question, docs):
    """The LLM picks the TOP_K candidates that answer the question; the pool's own order fills any gap."""
    listing = "\n\n".join(f"[{d.metadata['id']}] {d.metadata['path'][-config.PATH_TAIL:]}\n{d.metadata['snippet'][:config.RERANK_CHARS]}" for d in docs)
    task = f"Вопрос: {question}\n\nВерни не более {config.TOP_K} ID.\n\nПункты:\n{listing}"
    schema, prompt = (Selection, prompts.RERANK_SET) if config.RERANK_MODE == "set" else (Ranking, prompts.RERANK)
    ranking = llm.with_structured_output(schema).invoke([SystemMessage(prompt), HumanMessage(task)])
    by_id = {d.metadata["id"]: d for d in docs}
    picked = [i for i in dict.fromkeys(ranking.ids) if i in by_id][:config.TOP_K]
    rest = [i for i in by_id if i not in picked]
    return [by_id[i] for i in picked + rest[:config.TOP_K - len(picked)]], picked


def find(question):
    """Hybrid pool, then the LLM reranker: (answer documents, LLM-picked IDs, pool IDs). Eval replaces it to fix the context."""
    pool = retriever.invoke(question)
    docs, picked = rerank(question, pool)
    return docs, picked, [d.metadata["id"] for d in pool]


def retrieve(state: State):
    docs, picked, candidates = find(state["question"])
    if config.ANSWER_NEIGHBOURS:  # rules run over neighbouring пункты; the picked ones bring theirs along
        near = neighbour_documents(picked, config.ANSWER_NEIGHBOURS, {d.metadata["id"] for d in docs})
        docs += [d.model_copy(update={"metadata": {**d.metadata, "context_only": not config.NEIGHBOURS_CITABLE}}) for d in near]
    return {"docs": docs, "candidates": candidates}


def answer_system():
    rules = [prompts.CITE_RULES[config.CITE_RULE]] + [prompts.QUOTE_RULE] * config.CITE_QUOTES
    rules += [prompts.CONTEXT_RULE] * (config.ANSWER_NEIGHBOURS > 0 and not config.NEIGHBOURS_CITABLE)
    return prompts.ANSWER.format(cite_rule="\n".join(rules), found_rule=prompts.FOUND_RULES["check" if config.ANSWER_CHECK else "found"])


def _id(raw):
    return raw.strip().strip("[]").strip()  # the model sometimes copies the brackets around an ID


def _sentence(s):
    if not isinstance(s, QuotedSentence):
        return {"text": s.text, "citation_ids": [_id(i) for i in s.citation_ids]}
    ids = [_id(e.id) for e in s.evidence]
    return {"text": s.text, "citation_ids": list(dict.fromkeys(ids)), "quotes": [[i, e.quote] for i, e in zip(ids, s.evidence)]}


def generate(state: State):
    label = lambda d: " (только контекст)" if d.metadata.get("context_only") else ""
    context = "\n\n".join(f"[{d.metadata['id']}]{label(d)} {d.metadata['path']}\n{d.page_content}" for d in state["docs"])
    task = f"Пункты:\n{context}\n\nВопрос: {state['question']}"
    if state["feedback"]:
        task += f"\n\nПредыдущий ответ отклонён: {state['feedback']}"
    a = llm.with_structured_output(answer_schema(config.CITE_QUOTES, config.ANSWER_CHECK)).invoke([SystemMessage(answer_system()), HumanMessage(task)])
    found = a.verdict == "sufficient" if config.ANSWER_CHECK else a.found
    out = {"answer": [_sentence(s) for s in a.sentences] if found else [], "attempts": state["attempts"] + 1}
    if config.ANSWER_CHECK:  # an ambiguous question goes back to the user instead of to not_found
        out["clarification"] = a.clarification if a.verdict == "ambiguous_query" else None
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
    citable = {d.metadata["id"]: d.page_content for d in state["docs"] if not d.metadata.get("context_only")}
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
    best = max((d.metadata["best_similarity"] for d in state["docs"]), default=0)
    return "generate" if best >= config.MIN_SIMILARITY else "not_found"


def after_verify(state: State):
    if not state["answer"]:
        return "clarify" if state.get("clarification") else "not_found"
    if not state["feedback"]:
        return "respond"
    return "generate" if state["attempts"] < config.MAX_ATTEMPTS else "not_found"


def build(checkpointer=None):
    g = StateGraph(State)
    for node in (rewrite, retrieve, generate, verify, clarify, not_found, respond):
        g.add_node(node.__name__, node)
    g.add_edge(START, "rewrite")
    g.add_conditional_edges("rewrite", after_rewrite, ["clarify", "retrieve"])
    g.add_conditional_edges("retrieve", after_retrieve, ["generate", "not_found"])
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
