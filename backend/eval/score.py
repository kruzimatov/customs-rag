"""Run the RAG system on golden items and score it.

  python -m eval.score run OUT.jsonl FINAL.jsonl... [--limit N]   paid: OpenAI calls, prints measured cost
  python -m eval.score report RUN.jsonl                           offline: status accuracy, citation F1, retrieval recall
  python -m eval.score retrieval FINAL.jsonl...                   retrieval only, no chat model: gold in top 8 / top 30
  python -m eval.score test                                       offline self-check
"""
import sys
import time
import uuid
from collections import defaultdict
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler

from app import config
from eval.models import FinalItem, RunRow, dump, load


def _citation(chunk_id):
    return chunk_id.split("#")[0]


class TokenUsage(BaseCallbackHandler):
    """Sums chat-model token usage over every LLM call it is attached to."""

    def __init__(self):
        self.input = self.output = 0

    def on_llm_end(self, response, **kwargs):
        for generation in (g for gens in response.generations for g in gens):
            usage = getattr(getattr(generation, "message", None), "usage_metadata", None) or {}
            self.input += usage.get("input_tokens", 0)
            self.output += usage.get("output_tokens", 0)

    @property
    def cost(self):
        return (self.input * config.CHAT_PRICE_INPUT + self.output * config.CHAT_PRICE_OUTPUT) / 1e6


def _ask(graph, item, usage) -> RunRow:
    from langchain_core.messages import HumanMessage

    run_config = {"configurable": {"thread_id": str(uuid.uuid4())}, "callbacks": [usage]}
    start = time.time()
    for turn in item.turns:
        state = graph.invoke({"messages": [HumanMessage(turn)]}, run_config)
    return RunRow(
        id=item.id, type=item.type, expected_status=item.expected_status, gold=item.citations,
        status=state["status"],
        cited=sorted({_citation(c) for s in state.get("answer", []) for c in s["citation_ids"]}),
        retrieved=[_citation(d.metadata["id"]) for d in state.get("docs", [])],
        answer=state["messages"][-1].content, seconds=round(time.time() - start, 1))


def run(out, *files, limit=None):
    """Items already in OUT are skipped, so an interrupted run resumes."""
    from langgraph.checkpoint.memory import MemorySaver

    from app.graph import build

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


def f1(gold, cited):
    gold, cited = set(gold), set(cited)
    if not gold and not cited:
        return 1.0, 1.0, 1.0
    hit = len(gold & cited)
    precision = hit / len(cited) if cited else 0.0
    recall = hit / len(gold) if gold else 0.0
    return precision, recall, (2 * precision * recall / (precision + recall) if hit else 0.0)


def _scores(row):
    """(status right, precision, recall, F1, retrieval recall or None). Citation scores are 0 when the status is wrong."""
    right = row.status == row.expected_status
    precision, recall, f = f1(row.gold, row.cited) if right else (0.0, 0.0, 0.0)
    retrieved = len(set(row.gold) & set(row.retrieved)) / len(row.gold) if row.gold else None
    return right, precision, recall, f, retrieved


def _line(name, scores):
    mean = lambda col: sum(s[col] for s in scores) / len(scores)
    retrieved = [s[4] for s in scores if s[4] is not None]
    retr = sum(retrieved) / len(retrieved) if retrieved else float("nan")
    return f"{name:<6}{len(scores):>4}{mean(0):>8.2f}{mean(1):>7.2f}{mean(2):>8.2f}{mean(3):>7.2f}{retr:>8.2f}"


def report(path):
    by_type = defaultdict(list)
    for row in load(path, RunRow):
        by_type[row.type].append(_scores(row))
    print(f"{'type':<6}{'n':>4}{'status':>8}{'prec':>7}{'recall':>8}{'F1':>7}{'retr@8':>8}")
    for name in sorted(by_type):
        print(_line(name, by_type[name]))
    print(_line("all", [s for scores in by_type.values() for s in scores]))


def selftest():
    assert f1(["a", "b"], ["a"]) == (1.0, 0.5, 2 / 3)
    assert f1([], []) == (1.0, 1.0, 1.0)
    assert f1(["a"], []) == (0.0, 0.0, 0.0)
    assert _citation("lex-1/main/p-2#3") == "lex-1/main/p-2"
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    limit = None
    if "--limit" in args:
        at = args.index("--limit")
        limit, args = args[at + 1], args[:at] + args[at + 2:]
    commands = {"run": lambda *a: run(*a, limit=limit), "report": report, "retrieval": retrieval, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
