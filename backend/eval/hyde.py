"""HyDE check: does searching with a made-up пункт in legal wording bring more gold into the top 30? Search only, no answers.

  python -m eval.hyde run RUN.jsonl OUT.json [--dry] --embed   RUN gives the rewritten questions the app searches with;
                                                               paid unless --dry: one short chat call and two embeddings
                                                               per question. Use RERANK_BACKEND=modal to spare the Mac.
  python -m eval.hyde report OUT.json                          offline: gold in pool and top 30 per arm, paired vs base
  python -m eval.hyde test                                     offline self-check

Arms (keyword side always gets the question): base = question vector, hyde = made-up пункт vector, mix = both, normalised.
"""
import json
import sys
from pathlib import Path

import numpy as np

from app import config
from eval import prompts, settings
from eval.models import FinalItem, RunRow, load
from eval.stats import estimate, paired

GOLDEN = Path(__file__).parent / "golden" / "dev.jsonl"
ARMS = ("base", "hyde", "mix")


def mix(q: np.ndarray, h: np.ndarray) -> np.ndarray:
    v = q / np.linalg.norm(q) + h / np.linalg.norm(h)
    return v / np.linalg.norm(v)


def recall(gold: list[str], ids: list[str]) -> float:
    return len(set(gold) & set(ids)) / len(gold)


def run(run_path, out, dry=False):
    """Questions already in OUT are skipped, so an interrupted run resumes."""
    gold = {i.id: i.citations for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text()) if Path(out).exists() else {}
    rows = [r for r in load(run_path, RunRow) if gold.get(r.id) and r.id not in done]
    if dry:
        import tiktoken

        tokens = sum(len(tiktoken.get_encoding("o200k_base").encode(prompts.HYDE + r.question)) for r in rows)
        cost = (tokens * settings.CHAT_PRICE_INPUT + len(rows) * settings.HYDE_OUT_TOKENS * settings.CHAT_PRICE_OUTPUT) / 1e6
        print(f"{len(rows)} questions, {tokens} input tokens, at most {len(rows) * settings.HYDE_OUT_TOKENS} output: at most ${cost:.2f}"
              " plus under $0.01 of embeddings")
        return
    from langchain_core.globals import set_llm_cache
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    from app.retrieval import documents, rank, search
    from eval.score import CACHE, SqliteCache, TokenUsage
    from eval.tune_retrieval import _vectors

    set_llm_cache(SqliteCache(CACHE))
    usage = TokenUsage()
    llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT,
                     max_tokens=settings.HYDE_OUT_TOKENS, callbacks=[usage])
    passages = {r.id: llm.invoke([SystemMessage(prompts.HYDE), HumanMessage(r.question)]).content for r in rows}
    vectors = _vectors([r.question for r in rows] + list(passages.values()))
    for r in rows:
        q, h = vectors[r.question], vectors[passages[r.id]]
        arms = {}
        for name, v in zip(ARMS, (q, h, mix(q, h))):
            hits = search(r.question, v)
            arms[name] = {"pool": list(dict.fromkeys(x.citation for x in hits)),
                          "top30": [d.metadata["id"] for d in documents(rank(r.question, hits), config.RERANK_POOL)]}
        done[r.id] = {"passage": passages[r.id], **arms}
        Path(out).write_text(json.dumps(done, ensure_ascii=False))
    print(f"{len(rows)} questions: {usage.input} input + {usage.output} output chat tokens = ${usage.cost:.4f}")


def report(out):
    items = {i.id: i for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text())
    ids = sorted(done)
    groups = [items[i].group for i in ids]
    for stage in ("pool", "top30"):
        base = [recall(items[i].citations, done[i]["base"][stage]) for i in ids]
        for arm in ARMS:
            new = [recall(items[i].citations, done[i][arm][stage]) for i in ids]
            line = f"{stage:<6}{arm:<5}{estimate(new, groups)}"
            print(line + (f"\n           vs base: {paired(new, base, groups)}" if arm != "base" else ""))


def selftest():
    v = mix(np.array([3.0, 0.0]), np.array([0.0, 1.0]))
    assert np.allclose(v, [2 ** -0.5, 2 ** -0.5])
    assert recall(["a", "b"], ["b", "c"]) == 0.5
    assert "Return only" in prompts.HYDE
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    args = [a for a in args if a not in ("--dry", "--embed")]
    commands = {"run": lambda *a: run(*a, dry="--dry" in sys.argv), "report": report, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
