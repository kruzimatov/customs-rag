"""Run the RAG system on golden items and score it.

  python -m eval.score run OUT.jsonl FINAL.jsonl... [--limit N]   paid: OpenAI calls, prints measured cost
                                                                  LLM answers are cached in eval/.llm-cache.sqlite, so
                                                                  steps whose prompt did not change cost nothing on a rerun
  python -m eval.score run OUT.jsonl FINAL.jsonl... --fixed BASE.jsonl
                                                                  same, but each question gets the пункты BASE gave it
                                                                  (no search, no LLM reranker): prompt changes only pay
                                                                  for the answer step and are compared on equal context
  python -m eval.score report RUN.jsonl [--acceptable EQUIV.jsonl] [--golden dev.jsonl] offline: status accuracy, citation F1, retrieval recall
  python -m eval.score retrieval FINAL.jsonl...                   retrieval only, no chat model: gold in top 8 / top 30
  python -m eval.score test                                       offline self-check
"""
import sqlite3
import sys
import threading
import time
import uuid
from collections import defaultdict
from pathlib import Path

from langchain_core.caches import BaseCache
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.load import dumps, loads
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration

from app import config
from eval import settings
from eval.models import Equivalent, FinalItem, RunRow, dump, load

CACHE = Path(__file__).parent / ".llm-cache.sqlite"


def _citation(chunk_id):
    return chunk_id.split("#")[0]


class TokenUsage(BaseCallbackHandler):
    """Sums chat-model token usage over every LLM call it is attached to."""

    def __init__(self):
        self.input = self.output = 0
        self.by_model: dict[str, list[int]] = {}

    def on_llm_end(self, response, **kwargs):
        for generation in (g for gens in response.generations for g in gens):
            message = getattr(generation, "message", None)
            usage = getattr(message, "usage_metadata", None) or {}
            model = (getattr(message, "response_metadata", None) or {}).get("model_name", config.CHAT_MODEL)
            tokens = self.by_model.setdefault(model, [0, 0])
            tokens[0] += usage.get("input_tokens", 0)
            tokens[1] += usage.get("output_tokens", 0)
            self.input += usage.get("input_tokens", 0)
            self.output += usage.get("output_tokens", 0)

    @staticmethod
    def price(model: str) -> tuple[float, float]:
        """Dated names like gpt-4.1-2025-04-14 match their base name; the longest match wins.
        A provider prefix (OpenRouter's google/gemini-3.8-flash) is ignored."""
        model = model.rsplit("/", 1)[-1]
        names = sorted((n for n in settings.MODEL_PRICES if model.startswith(n)), key=len, reverse=True)
        return settings.MODEL_PRICES[names[0]] if names else (settings.CHAT_PRICE_INPUT, settings.CHAT_PRICE_OUTPUT)

    @property
    def cost(self):
        return sum(i * self.price(m)[0] + o * self.price(m)[1] for m, (i, o) in self.by_model.items()) / 1e6


class SqliteCache(BaseCache):
    """LLM answers keyed by exact prompt and model settings. Temperature 0, so a repeated prompt needs no new call."""

    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)  # llm.batch calls from worker threads; the lock serialises use
        self.lock = threading.Lock()
        self.db.execute("CREATE TABLE IF NOT EXISTS llm (prompt TEXT, model TEXT, answer TEXT, PRIMARY KEY (prompt, model))")

    def lookup(self, prompt, llm_string):
        with self.lock:
            row = self.db.execute("SELECT answer FROM llm WHERE prompt = ? AND model = ?", (prompt, llm_string)).fetchone()
        if row is None:
            return None
        generations = loads(row[0], allowed_objects=[ChatGeneration, AIMessage])
        for g in generations:
            g.message.usage_metadata = None  # a cache hit is free, so TokenUsage counts only real calls
        return generations

    def update(self, prompt, llm_string, return_val):
        stored = [g.model_copy(deep=True) for g in return_val]
        for g in stored:
            parsed = g.message.additional_kwargs.get("parsed")
            if hasattr(parsed, "model_dump"):  # structured output: the parser also accepts a plain dict
                g.message.additional_kwargs["parsed"] = parsed.model_dump()
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO llm VALUES (?, ?, ?)", (prompt, llm_string, dumps(stored)))
            self.db.commit()

    def clear(self, **kwargs):
        self.db.execute("DELETE FROM llm")
        self.db.commit()


def _ask(graph, item, usage) -> RunRow:
    from langchain_core.messages import HumanMessage

    run_config = {"configurable": {"thread_id": str(uuid.uuid4())}, "callbacks": [usage]}
    start = time.time()
    for turn in item.turns:
        route, state = _trace(graph.stream({"messages": [HumanMessage(turn)]}, run_config, stream_mode=["updates", "values"]))
    docs = state.get("docs", [])
    return RunRow(
        id=item.id, type=item.type, expected_status=item.expected_status, gold=item.citations,
        status=state["status"],
        cited=sorted({_citation(c) for s in state.get("answer", []) for c in s["citation_ids"]}),
        retrieved=[_citation(d.metadata["id"]) for d in state.get("docs", [])],
        answer=state["messages"][-1].content, seconds=round(time.time() - start, 1),
        question=state.get("question"), route=route, candidates=state.get("candidates", []) if "retrieve" in route else [],
        best_similarity=max((d.metadata["best_similarity"] for d in docs), default=None) if "retrieve" in route else None,
        selected=[_citation(i) for i in state.get("selected") or []],
        pieces=[d.metadata["piece"] for d in docs if "#" in d.metadata.get("piece", "")])


def _trace(chunks):
    """Node names in run order and the final state, from graph.stream(stream_mode=["updates", "values"])."""
    route, state = [], {}
    for mode, chunk in chunks:
        if mode == "updates":
            route += list(chunk)
        else:
            state = chunk
    return route, state


class FixedContext:
    """Stands in for app.graph.find: a rewritten question seen in BASE gets BASE's пункты back. Others use real search, counted."""

    def __init__(self, base, real):
        self.rows = {r.question: r for r in load(base, RunRow) if r.question and r.retrieved}
        self.real, self.missed = real, 0

    def __call__(self, question):
        from app.retrieval import fetch_documents

        row = self.rows.get(question)
        if row is None:
            self.missed += 1
            return self.real(question)
        docs = [d.model_copy(update={"metadata": {**d.metadata, "best_similarity": row.best_similarity or 0}})
                for d in fetch_documents(row.retrieved[:config.TOP_K], row.pieces)]
        return docs, row.candidates


def run(out, *files, limit=None, fixed=None):
    """Items already in OUT are skipped, so an interrupted run resumes."""
    from langchain_core.globals import set_llm_cache
    from langgraph.checkpoint.memory import MemorySaver

    from app import graph as app_graph
    from app.graph import build

    set_llm_cache(SqliteCache(CACHE))
    if fixed:
        app_graph.find = FixedContext(fixed, app_graph.find)

    graph = build(MemorySaver())  # nothing written to the app's chat tables
    done = {r.id for r in load(out, RunRow)} if Path(out).exists() else set()
    items = [i for f in files for i in load(f, FinalItem)][:int(limit) if limit else None]
    todo = [i for i in items if i.id not in done]
    usage = TokenUsage()
    for item in todo:
        dump(out, [_ask(graph, item, usage)], mode="a")
    per_item = f", ${usage.cost / len(todo):.4f} per item" if todo else ""
    print(f"{len(todo)} items: {usage.input} input + {usage.output} output chat tokens = ${usage.cost:.4f}{per_item}"
          " (embeddings not counted, under $0.0001 per question)")
    if fixed:
        print(f"fixed context: {app_graph.find.missed} questions not in {fixed} used real search")


RETRIEVAL_TOP = (8, 30)  # answer step sees 8, reranker chooses from 30


def retrieval(*files):
    """Hybrid retrieval on the raw question (turns joined), no rewrite, rerank or chat model; query embeddings only."""
    from app.retrieval import HybridRetriever

    retriever = HybridRetriever(k=max(RETRIEVAL_TOP))
    items = [i for f in files for i in load(f, FinalItem) if i.citations]
    hits = {k: [0, 0] for k in RETRIEVAL_TOP}  # k: [items with a gold пункт, items with a gold document]
    for item in items:
        ids = [d.metadata["id"] for d in retriever.invoke(" ".join(item.turns))]
        for k in RETRIEVAL_TOP:
            hits[k][0] += bool(set(item.citations) & set(ids[:k]))
            hits[k][1] += bool({c.split("/")[0] for c in item.citations} & {i.split("/")[0] for i in ids[:k]})
    print(f"{config.EMBED_MODEL} ({config.EMBED_COLUMN}), {len(items)} items with gold citations")
    for k, (point, doc) in hits.items():
        print(f"  top {k}: gold пункт {point} ({point / len(items):.0%}), gold document {doc} ({doc / len(items):.0%})")


def f1(gold, cited, valid: dict[str, str | None] | None = None):
    """valid: hand-judged cited ids outside the gold; they count for precision, and for recall only when they stand for a gold id."""
    gold, cited, valid = set(gold), set(cited), valid or {}
    if not gold and not cited:
        return 1.0, 1.0, 1.0
    precision = len(cited & (gold | valid.keys())) / len(cited) if cited else 0.0
    recall = len(gold & (cited | {valid[c] for c in cited & valid.keys()})) / len(gold) if gold else 0.0
    return precision, recall, (2 * precision * recall / (precision + recall) if precision and recall else 0.0)


def accepted(path) -> dict[str, dict[str, str | None]]:
    """Per item: cited id to the gold id it stands for (None when it is extra-valid), from an equivalents file."""
    out = defaultdict(dict)
    for e in load(path, Equivalent):
        if e.label in ("same", "extra-valid"):
            out[e.item][e.cited] = e.gold
    return out


def _scores(row, valid=None):
    """(status right, precision, recall, F1, retrieval recall or None). Citation scores are 0 when the status is wrong."""
    right = row.status == row.expected_status
    precision, recall, f = f1(row.gold, row.cited, valid) if right else (0.0, 0.0, 0.0)
    retrieved = len(set(row.gold) & set(row.retrieved)) / len(row.gold) if row.gold else None
    return right, precision, recall, f, retrieved


def _line(name, scores):
    mean = lambda col: sum(s[col] for s in scores) / len(scores)
    retrieved = [s[4] for s in scores if s[4] is not None]
    retr = sum(retrieved) / len(retrieved) if retrieved else float("nan")
    return f"{name:<6}{len(scores):>4}{mean(0):>8.2f}{mean(1):>7.2f}{mean(2):>8.2f}{mean(3):>7.2f}{retr:>8.2f}"


def report(path, acceptable=None, golden=None):
    """With an equivalents file, a last line rescores counting hand-judged valid extra citations.
    With a golden file, rows are scored against its current citations (gold fixed after the run)."""
    rows, by_type = load(path, RunRow), defaultdict(list)
    if golden:
        gold = {item.id: item.citations for item in load(golden, FinalItem)}
        rows = [row.model_copy(update={"gold": gold.get(row.id, row.gold)}) for row in rows]
    for row in rows:
        by_type[row.type].append(_scores(row))
    print(f"{'type':<6}{'n':>4}{'status':>8}{'prec':>7}{'recall':>8}{'F1':>7}{'retr@8':>8}")
    for name in sorted(by_type):
        print(_line(name, by_type[name]))
    print(_line("all", [s for scores in by_type.values() for s in scores]))
    if acceptable:
        valid = accepted(acceptable)
        print(_line("valid", [_scores(row, valid.get(row.id)) for row in rows]))


def selftest():
    assert _trace([("values", {"a": 1}), ("updates", {"rewrite": {}}), ("values", {"a": 2}),
                   ("updates", {"retrieve": {}}), ("values", {"a": 3})]) == (["rewrite", "retrieve"], {"a": 3})
    assert f1(["a", "b"], ["a"]) == (1.0, 0.5, 2 / 3)
    assert f1([], []) == (1.0, 1.0, 1.0)
    assert f1(["a"], []) == (0.0, 0.0, 0.0)
    assert f1(["a", "b"], ["a", "x"], {"x": None}) == (1.0, 0.5, 2 / 3)
    assert f1(["a", "b"], ["y", "z"], {"y": "b"}) == (0.5, 0.5, 0.5)
    assert _citation("lex-1/main/p-2#3") == "lex-1/main/p-2"
    import tempfile

    cache = SqliteCache(Path(tempfile.mkdtemp()) / "c.sqlite")
    usage = {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12}
    from app.state import Ranking

    parsed = Ranking(ids=["lex-1/main/p-2"])
    cache.update("p", "m", [ChatGeneration(message=AIMessage("hi", usage_metadata=usage, additional_kwargs={"parsed": parsed}))])
    hit = cache.lookup("p", "m")
    assert hit[0].message.content == "hi" and hit[0].message.usage_metadata is None
    assert Ranking(**hit[0].message.additional_kwargs["parsed"]) == parsed
    assert cache.lookup("p", "other model") is None and cache.lookup("q", "m") is None
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    options = {}
    for name in ("--limit", "--fixed", "--acceptable", "--golden"):
        if name in args:
            at = args.index(name)
            options[name[2:]], args = args[at + 1], args[:at] + args[at + 2:]
    commands = {"run": lambda *a: run(*a, **options), "report": lambda *a: report(*a, **options), "retrieval": retrieval, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
