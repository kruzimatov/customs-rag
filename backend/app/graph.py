"""LangGraph answering flow: rewrite -> retrieve and rerank -> evidence check -> generate -> verify.

Run: python -m app.graph   (paid: a few LLM calls)
"""
import uuid

import psycopg
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg.rows import dict_row

from app import config, prompts
from app.retrieval import HybridRetriever
from app.state import Answer, Ranking, Rewrite, State

MIN_SIMILARITY = 0.45  # from tests: off-topic question 0.31, real questions 0.61-0.66
MAX_ATTEMPTS = 2  # first answer + one retry
HISTORY = 3  # rewrite sees the last exchange + the new message, so vague follow-ups cannot jump to older topics
TOP_K = 8  # пункты the answer step sees
RERANK_POOL = 30  # hybrid candidates the reranker chooses from
RERANK_CHARS = 500  # text per candidate shown to the reranker
PATH_TAIL = 150  # end of the heading path shown to the reranker
NOT_FOUND = "В предоставленных документах ответ не найден."

llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0)
retriever = HybridRetriever(k=RERANK_POOL)


def rewrite(state: State):
    r = llm.with_structured_output(Rewrite).invoke([SystemMessage(prompts.REWRITE), *state["messages"][-HISTORY:]])
    return {"question": r.question, "clarification": r.clarification, "answer": [], "feedback": "", "attempts": 0}


def rerank(question, docs):
    """The LLM picks the TOP_K candidates that answer the question; hybrid order fills any gap."""
    listing = "\n\n".join(f"[{d.metadata['id']}] {d.metadata['path'][-PATH_TAIL:]}\n{d.page_content[:RERANK_CHARS]}" for d in docs)
    task = f"Вопрос: {question}\n\nВерни не более {TOP_K} ID.\n\nПункты:\n{listing}"
    ranking = llm.with_structured_output(Ranking).invoke([SystemMessage(prompts.RERANK), HumanMessage(task)])
    by_id = {d.metadata["id"]: d for d in docs}
    picked = [i for i in dict.fromkeys(ranking.ids) if i in by_id][:TOP_K]
    rest = [i for i in by_id if i not in picked]
    return [by_id[i] for i in picked + rest[:TOP_K - len(picked)]]


def retrieve(state: State):
    pool = retriever.invoke(state["question"])
    return {"docs": rerank(state["question"], pool), "candidates": [d.metadata["id"] for d in pool]}


def generate(state: State):
    context = "\n\n".join(f"[{d.metadata['id']}] {d.metadata['path']}\n{d.page_content}" for d in state["docs"])
    task = f"Пункты:\n{context}\n\nВопрос: {state['question']}"
    if state["feedback"]:
        task += f"\n\nПредыдущий ответ отклонён: {state['feedback']}"
    a = llm.with_structured_output(Answer).invoke([SystemMessage(prompts.ANSWER), HumanMessage(task)])
    sentences = [s.model_dump() for s in a.sentences] if a.found else []
    return {"answer": sentences, "attempts": state["attempts"] + 1}


def verify(state: State):
    allowed = {d.metadata["id"] for d in state["docs"]}
    bad = [s["text"] for s in state["answer"] if not s["citation_ids"] or set(s["citation_ids"]) - allowed]
    return {"feedback": f"эти предложения без допустимых ссылок: {bad}" if bad else ""}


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
    return "generate" if best >= MIN_SIMILARITY else "not_found"


def after_verify(state: State):
    if not state["answer"]:
        return "not_found"
    if not state["feedback"]:
        return "respond"
    return "generate" if state["attempts"] < MAX_ATTEMPTS else "not_found"


def build(checkpointer=None):
    g = StateGraph(State)
    for node in (rewrite, retrieve, generate, verify, clarify, not_found, respond):
        g.add_node(node.__name__, node)
    g.add_edge(START, "rewrite")
    g.add_conditional_edges("rewrite", after_rewrite, ["clarify", "retrieve"])
    g.add_conditional_edges("retrieve", after_retrieve, ["generate", "not_found"])
    g.add_edge("generate", "verify")
    g.add_conditional_edges("verify", after_verify, ["respond", "generate", "not_found"])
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
