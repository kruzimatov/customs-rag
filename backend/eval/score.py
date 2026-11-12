"""Run the RAG system on golden items and score it.

  python -m eval.score run OUT.jsonl FINAL.jsonl... [--limit N]   paid: OpenAI calls, prints measured cost
  python -m eval.score report RUN.jsonl                           offline: status accuracy, citation F1, retrieval recall
  python -m eval.score test                                       offline self-check
"""
import json
import sys
import time
import uuid
from collections import defaultdict

PRICE = {"input": 0.40, "output": 1.60}  # gpt-4.1-mini, USD per 1M tokens


def _citation(chunk_id):
    return chunk_id.split("#")[0]


def run(out, *files, limit=None):
    from langchain_core.callbacks import BaseCallbackHandler
    from langchain_core.messages import HumanMessage
    from langgraph.checkpoint.memory import MemorySaver

    from app.graph import build

    class Usage(BaseCallbackHandler):
        input = output = 0

        def on_llm_end(self, response, **kwargs):
            for gen in response.generations:
                for g in gen:
                    u = getattr(getattr(g, "message", None), "usage_metadata", None) or {}
                    Usage.input += u.get("input_tokens", 0)
                    Usage.output += u.get("output_tokens", 0)

    graph = build(MemorySaver())  # nothing written to the app's chat tables
    items = [json.loads(line) for f in files for line in open(f, encoding="utf-8") if line.strip()]
    items = items[:int(limit)] if limit else items
    done = set()
    try:
        done = {json.loads(line)["id"] for line in open(out, encoding="utf-8")}
    except FileNotFoundError:
        pass
    with open(out, "a", encoding="utf-8") as f:
        for it in items:
            if it["id"] in done:
                continue
            config = {"configurable": {"thread_id": str(uuid.uuid4())}, "callbacks": [Usage()]}
            start = time.time()
            for turn in it["turns"]:
                r = graph.invoke({"messages": [HumanMessage(turn)]}, config)
            cited = sorted({_citation(c) for s in r.get("answer", []) for c in s["citation_ids"]})
            f.write(json.dumps({
                "id": it["id"], "type": it["type"], "expected_status": it["expected_status"],
                "gold": it["citations"], "status": r["status"], "cited": cited,
                "retrieved": [_citation(d.metadata["id"]) for d in r.get("docs", [])],
                "answer": r["messages"][-1].content, "seconds": round(time.time() - start, 1),
            }, ensure_ascii=False) + "\n")
            f.flush()
    cost = (Usage.input * PRICE["input"] + Usage.output * PRICE["output"]) / 1e6
    n = len([i for i in items if i["id"] not in done])
    print(f"{n} items: {Usage.input} input + {Usage.output} output chat tokens = ${cost:.4f}"
          f"{f', ${cost / n:.4f} per item' if n else ''} (embeddings not counted, under $0.0001 per question)")


def f1(gold, cited):
    gold, cited = set(gold), set(cited)
    if not gold and not cited:
        return 1.0, 1.0, 1.0
    hit = len(gold & cited)
    p = hit / len(cited) if cited else 0.0
    r = hit / len(gold) if gold else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def report(path):
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    by_type = defaultdict(list)
    for x in rows:
        p, r, f = f1(x["gold"], x["cited"]) if x["status"] == x["expected_status"] else (0.0, 0.0, 0.0)
        recall = len(set(x["gold"]) & set(x["retrieved"])) / len(x["gold"]) if x["gold"] else None
        by_type[x["type"]].append((x["status"] == x["expected_status"], p, r, f, recall))
    print(f"{'type':<6}{'n':>4}{'status':>8}{'prec':>7}{'recall':>8}{'F1':>7}{'retr@8':>8}")
    for t in sorted(by_type) + ["all"]:
        v = [s for k in sorted(by_type) for s in by_type[k]] if t == "all" else by_type[t]
        rec = [s[4] for s in v if s[4] is not None]
        mean = lambda i: sum(s[i] for s in v) / len(v)
        print(f"{t:<6}{len(v):>4}{mean(0):>8.2f}{mean(1):>7.2f}{mean(2):>8.2f}{mean(3):>7.2f}"
              f"{(sum(rec) / len(rec) if rec else float('nan')):>8.2f}")


def selftest():
    assert f1(["a", "b"], ["a"]) == (1.0, 0.5, 2 / 3)
    assert f1([], []) == (1.0, 1.0, 1.0)
    assert f1(["a"], []) == (0.0, 0.0, 0.0)
    assert _citation("lex-1/main/p-2#3") == "lex-1/main/p-2"
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    limit = args.pop(args.index("--limit") + 1) if "--limit" in args else None
    args = [a for a in args if a != "--limit"]
    if cmd == "run":
        run(*args, limit=limit)
    elif cmd == "report":
        report(*args)
    elif cmd == "test":
        selftest()
    else:
        print(__doc__)
