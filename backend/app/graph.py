"""LangGraph answering flow: rewrite -> retrieve and rerank -> evidence gate -> decide -> generate -> verify.

decide returns a verdict and the shown пункты that state each asked item; code routes ambiguous questions
to clarify, not-in-context ones to not_found, and lets generate read and cite only the selected пункты.
Every status is chosen by the after_* routers at the end of this file.

Run: python -m app.graph   (paid: a few LLM calls)
"""
import logging
import time
import uuid
from functools import lru_cache

import openai
import psycopg
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg.rows import dict_row
from pydantic import ValidationError

from app import config, keys, prompts
from app.rag import gaps, table_lines
from app.retrieval import candidates, neighbour_ids, pieces
from app.state import Answer, Decision, Ranking, Rewrite, State

log = logging.getLogger(__name__)
RERANK_FAILURES = 0  # reranker answers that were not valid JSON; those questions keep the pool order
LENGTH_FAILURES = 0  # 28 Dec: Qwen3-30B looped to the output cap in generate; such a step counts as finding nothing

NOT_FOUND = "В предоставленных документах ответ не найден."

_SPECS = {  # one OpenAI-compatible client per step; the key comes from app.keys at call time
    "chat": dict(model=config.CHAT_MODEL, max_tokens=config.MAX_OUTPUT_TOKENS, base_url=config.CHAT_BASE_URL, key_env=config.CHAT_API_KEY_ENV),
    "answer": dict(model=config.ANSWER_MODEL, max_tokens=config.MAX_OUTPUT_TOKENS, reasoning_effort=config.ANSWER_REASONING_EFFORT,
                   base_url=config.ANSWER_BASE_URL, key_env=config.ANSWER_API_KEY_ENV),
    "gap": dict(model=config.CHAT_MODEL, max_tokens=config.GAP_OUT_TOKENS, base_url=config.CHAT_BASE_URL, key_env=config.CHAT_API_KEY_ENV),
    "table": dict(model=config.TABLE_LINES_MODEL, max_tokens=config.TABLE_LINES_OUT_TOKENS, base_url=config.ANSWER_BASE_URL,
                  key_env=config.ANSWER_API_KEY_ENV),
}


@lru_cache(maxsize=256)  # ponytail: one client per (step, key), so cached keys stay in memory; fine for hundreds of users
def _client(step: str, key: str | None) -> ChatOpenAI:
    spec = {k: v for k, v in _SPECS[step].items() if k != "key_env"}
    return ChatOpenAI(temperature=0, timeout=config.CHAT_TIMEOUT, api_key=key, **spec)


def _llm(step: str) -> ChatOpenAI:
    return _client(step, keys.openrouter(_SPECS[step]["key_env"]))


def llm() -> ChatOpenAI:
    return _llm("chat")


def answer_llm() -> ChatOpenAI:
    return _llm("answer")


def gap_llm() -> ChatOpenAI:
    return _llm("gap")


def table_llm() -> ChatOpenAI:
    return _llm("table")

def rewrite(state: State):
    r = llm().with_structured_output(Rewrite).invoke([SystemMessage(prompts.REWRITE), *state["messages"][-config.HISTORY:]])
    return {"question": r.question, "clarification": r.clarification, "answer": [], "selected": [], "feedback": "", "attempts": 0}


def listing(docs):
    """Candidates as the LLM reranker and the gap judge read them: ID, end of the heading path, best window."""
    return "\n\n".join(f"[{d.metadata['id']}] {d.metadata['path'][-config.PATH_TAIL:]}\n{d.metadata['snippet'][:config.RERANK_CHARS]}" for d in docs)


def rerank(question, docs):
    """The LLM picks the TOP_K candidates that answer the question; the pool's own order fills any gap."""
    task = f"Вопрос: {question}\n\nВерни не более {config.TOP_K} ID.\n\nПункты:\n{listing(docs)}"
    try:
        ids = llm().with_structured_output(Ranking).invoke([SystemMessage(prompts.RERANK), HumanMessage(task)]).ids
    except ValidationError as e:  # 3 Dec test run: a control character in the model's JSON crashed the question
        global RERANK_FAILURES
        RERANK_FAILURES += 1
        log.warning("reranker output invalid (%d so far), keeping pool order: %s", RERANK_FAILURES, str(e)[:200])
        ids = []
    by_id = {d.metadata["id"]: d for d in docs}
    picked = [i for i in dict.fromkeys(ids) if i in by_id][:config.TOP_K]
    rest = [i for i in by_id if i not in picked]
    return [by_id[i] for i in picked + rest[:config.TOP_K - len(picked)]]


def find(question):
    """Search pool, then the LLM reranker: (answer documents, pool IDs). Eval replaces it to fix the context."""
    pool = candidates(question, config.RERANK_POOL)
    return rerank(question, pool), [d.metadata["id"] for d in pool]


def retrieve(state: State):
    docs, pool = find(state["question"])
    if config.GAP_SEARCH and on_topic(docs):  # off-topic questions skip the extra calls
        docs += gap_documents(state["question"], docs)
    if config.TABLE_LINES and on_topic(docs):
        docs = [table_lines.extend(table_llm(), state["question"], d, pieces(d.metadata["id"])) for d in docs]
    return {"docs": docs, "candidates": pool}


def gap_documents(question, docs):
    """пункты stating what the shown ones miss: each gap query searched and cross-encoded like a question, best new ones kept."""
    queries = gaps.find_gaps(gap_llm(), question, listing(docs))
    found = [candidates(q, config.RERANK_POOL) for q in queries]  # ponytail: one search per gap, sequential
    by_id = {d.metadata["id"]: d for ds in found for d in ds}
    add = gaps.fill([d.metadata["id"] for d in docs], [[d.metadata["id"] for d in ds] for ds in found],
                    config.GAP_PER_QUERY, config.GAP_LOOK, config.GAP_MAX_ADD)
    return [by_id[i] for i in add]


def on_topic(docs):
    """Off-topic gate (an off-topic question scores about 0.31); real questions, answerable or not, pass it."""
    return max((d.metadata["best_similarity"] for d in docs), default=0) >= config.MIN_SIMILARITY


def structured(llm, schema, messages):
    """The parsed answer, or None (logged, counted) when the model ran into the output cap without finishing."""
    try:
        return llm.with_structured_output(schema).invoke(messages)
    except openai.LengthFinishReasonError:
        global LENGTH_FAILURES
        LENGTH_FAILURES += 1
        log.warning("%s output hit MAX_OUTPUT_TOKENS (%d so far); treated as nothing found", schema.__name__, LENGTH_FAILURES)
        return None


def decide(state: State):
    """The model names the asked items and the shown пункты stating each; IDs it was not shown are dropped."""
    task = f"Пункты:\n{context(state['docs'])}\n\nВопрос: {state['question']}"
    d = structured(answer_llm(), Decision, [SystemMessage(prompts.DECIDE), HumanMessage(task)])
    if d is None:
        return {"selected": [], "clarification": None}
    return verdict_update(d, {doc.metadata["id"] for doc in state["docs"]})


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
    return prompts.ANSWER.format(cite_rule=prompts.CITE_RULE, found_rule="" if decided else prompts.FOUND_RULE)


def _id(raw):
    return raw.strip().strip("[]").strip()  # the model sometimes copies the brackets around an ID


def context(docs):
    """The пункты as the decide and answer steps read them."""
    return "\n\n".join(f"[{d.metadata['id']}] {d.metadata['path']}\n{d.page_content}" for d in docs)


def generate(state: State):
    task = f"Пункты:\n{context(answer_docs(state))}\n\nВопрос: {state['question']}"
    if state["feedback"]:
        task += f"\n\nПредыдущий ответ отклонён: {state['feedback']}"
    ask = lambda decided: structured(answer_llm(), Answer, [SystemMessage(answer_system(decided)), HumanMessage(task)])
    a = ask(False)
    sentences = a.sentences if a and a.found else []
    if not sentences and state.get("selected"):  # Decide owns the status: a refusal here is asked again without the refusal rule
        sentences = getattr(ask(True), "sentences", [])
    answer = [{"text": s.text, "citation_ids": [_id(i) for i in s.citation_ids]} for s in sentences]
    return {"answer": answer, "attempts": state["attempts"] + 1}


def verify(state: State):
    citable = {d.metadata["id"] for d in answer_docs(state)}
    bad = [s["text"] for s in state["answer"] if not s["citation_ids"] or set(s["citation_ids"]) - citable]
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


# Routing: the only place a status is chosen.
#   rewrite: too vague to search            -> clarify
#   retrieve: off-topic (low similarity)    -> not_found
#   decide: ambiguous / no shown пункт named -> clarify / not_found
#   verify: no answer, or bad citations twice -> not_found
def after_rewrite(state: State):
    return "clarify" if state["clarification"] else "retrieve"


def after_retrieve(state: State):
    return "decide" if on_topic(state["docs"]) else "not_found"


def after_decide(state: State):
    if state.get("clarification"):
        return "clarify"
    return "generate" if state.get("selected") else "not_found"


def after_verify(state: State):
    if not state["answer"]:
        return "not_found"
    if not state["feedback"]:
        return "respond"
    return "generate" if state["attempts"] < config.MAX_ATTEMPTS else "not_found"


def build(checkpointer=None):
    g = StateGraph(State)
    for node in (rewrite, retrieve, decide, generate, verify, clarify, not_found, respond):
        g.add_node(node.__name__, node)
    g.add_edge(START, "rewrite")
    g.add_conditional_edges("rewrite", after_rewrite, ["clarify", "retrieve"])
    g.add_conditional_edges("retrieve", after_retrieve, ["decide", "not_found"])
    g.add_conditional_edges("decide", after_decide, ["clarify", "generate", "not_found"])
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


STAGES = {"rewrite": "understand", "retrieve": "search", "decide": "select", "generate": "write", "verify": "check"}


def ask(graph, question, conversation_id, on_stage=None, callbacks=None):
    """Runs one turn. on_stage(stage) is called as each step in STAGES starts (shown to the user while they wait)."""
    out, started, steps, t0 = None, {}, [], time.perf_counter()
    turn = {"messages": [HumanMessage(question)]}
    for mode, chunk in graph.stream(turn, {"configurable": {"thread_id": conversation_id}, "callbacks": callbacks},
                                    stream_mode=["tasks", "values"]):
        if mode == "values":
            out = chunk  # the last one is the final state, as invoke returns it
        elif "input" in chunk:  # a task start event has the input, its end event the result
            started[chunk["id"]] = time.perf_counter()
            if on_stage and chunk["name"] in STAGES:
                on_stage(STAGES[chunk["name"]])
        elif chunk["id"] in started:
            steps.append({"step": chunk["name"], "ms": round((time.perf_counter() - started.pop(chunk["id"])) * 1000)})
    return {
        "status": out["status"],
        "text": out["messages"][-1].content,
        "answer": out.get("answer", []),
        "sources": [{**d.metadata, "text": d.page_content} for d in out.get("docs", [])]
        if out["status"] == "answered"
        else [],
        "trace": trace(out, steps, round((time.perf_counter() - t0) * 1000)),
    }


def trace(out: State, steps: list[dict], total_ms: int) -> dict:
    """What the admin question log shows: step times, models, and what search found this turn (older turns' docs
    stay in the state, so they count only when retrieve ran)."""
    ran = {s["step"] for s in steps}
    return {"total_ms": total_ms, "steps": steps,
            "models": {"chat": config.CHAT_MODEL, "answer": config.ANSWER_MODEL, "embed": config.EMBED_MODEL},
            "search_question": out.get("question"),
            "candidates": len(out.get("candidates") or []) if "retrieve" in ran else 0,
            "shown": [d.metadata["id"] for d in out.get("docs") or []] if "retrieve" in ran else [],
            "selected": list(out.get("selected") or []) if "decide" in ran else [],
            "attempts": out.get("attempts", 0)}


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
