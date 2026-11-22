"""Decomposition check: does searching each part of a question separately bring missed acts and gold into the top 30?
Search only, no answers.

  python -m eval.decompose run RUN.jsonl OUT.json [--dry] --embed   RUN gives the rewritten questions the app searches with;
                                                                    paid unless --dry: one short chat call and one embedding
                                                                    per sub-question. Use RERANK_BACKEND=modal to spare the Mac.
  python -m eval.decompose report OUT.json                          offline: gold in top 12 / top 30, paired vs base,
                                                                    and gold acts with no пункт in the top 30
  python -m eval.decompose test                                     offline self-check

Arms: base = today's search and cross-encoder on the question; decomp = the same per sub-question, merged round-robin
so every part gets slots. Both keep 30, so the answer step would see no more context.
"""
import json
import re
import sys
from pathlib import Path

from app import config
from eval import prompts, settings
from eval.models import FinalItem, RunRow, load
from eval.stats import estimate, paired

GOLDEN = Path(__file__).parent / "golden" / "dev.jsonl"
ARMS = ("base", "decomp")


def parts(text: str, question: str) -> list[str]:
    """Sub-questions from the model's lines; the question itself when nothing usable came back."""
    lines = [re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", line).strip() for line in text.splitlines()]
    lines = list(dict.fromkeys(line for line in lines if len(line) > 3))[:settings.DECOMPOSE_MAX]
    return lines or [question]


def round_robin(lists: list[list[str]], k: int) -> list[str]:
    """First of each list, then second of each, ..., skipping repeats, until k IDs."""
    out: list[str] = []
    for row in range(max(map(len, lists), default=0)):
        for ids in lists:
            if row < len(ids) and ids[row] not in out:
                out.append(ids[row])
    return out[:k]


def recall(gold: list[str], ids: list[str]) -> float:
    return len(set(gold) & set(ids)) / len(gold)


def missed_acts(gold: list[str], ids: list[str]) -> int:
    act = lambda c: c.split("/")[0]
    return len({act(g) for g in gold} - {act(i) for i in ids})


def run(run_path, out, dry=False):
    """Questions already in OUT are skipped, so an interrupted run resumes."""
    gold = {i.id: i.citations for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text()) if Path(out).exists() else {}
    rows = [r for r in load(run_path, RunRow) if gold.get(r.id) and r.question and r.id not in done]
    system = prompts.DECOMPOSE.format(n=settings.DECOMPOSE_MAX)
    if dry:
        import tiktoken

        tokens = sum(len(tiktoken.get_encoding("o200k_base").encode(system + r.question)) for r in rows)
        cost = (tokens * settings.CHAT_PRICE_INPUT + len(rows) * settings.DECOMPOSE_OUT_TOKENS * settings.CHAT_PRICE_OUTPUT) / 1e6
        print(f"{len(rows)} questions, {tokens} input tokens, at most {len(rows) * settings.DECOMPOSE_OUT_TOKENS} output:"
              f" at most ${cost:.2f} plus under $0.01 of embeddings")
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
                     max_tokens=settings.DECOMPOSE_OUT_TOKENS, callbacks=[usage])
    subs = {r.id: parts(llm.invoke([SystemMessage(system), HumanMessage(r.question)]).content, r.question) for r in rows}
    vectors = _vectors([r.question for r in rows] + [s for r in rows for s in subs[r.id]])
    top = lambda q: [d.metadata["id"] for d in documents(rank(q, search(q, vectors[q])), config.RERANK_POOL)]
    for r in rows:
        base = top(r.question)
        decomp = base if subs[r.id] == [r.question] else round_robin([top(s) for s in subs[r.id]], config.RERANK_POOL)
        done[r.id] = {"parts": subs[r.id], "base": base, "decomp": decomp}
        Path(out).write_text(json.dumps(done, ensure_ascii=False))
    print(f"{len(rows)} questions: {usage.input} input + {usage.output} output chat tokens = ${usage.cost:.4f}")


def report(out):
    items = {i.id: i for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text())
    ids = sorted(i for i in done if items[i].citations)
    groups = [items[i].group for i in ids]
    split = sum(len(done[i]["parts"]) > 1 for i in ids)
    print(f"{len(ids)} questions with gold, {split} split into 2+ parts")
    for k in (config.TOP_K, config.RERANK_POOL):
        base = [recall(items[i].citations, done[i]["base"][:k]) for i in ids]
        new = [recall(items[i].citations, done[i]["decomp"][:k]) for i in ids]
        print(f"top{k:<3} base   {estimate(base, groups)}\n       decomp {estimate(new, groups)}\n       vs base: {paired(new, base, groups)}")
    for arm in ARMS:
        print(f"gold acts with no пункт in the top 30, {arm}: {sum(missed_acts(items[i].citations, done[i][arm]) for i in ids)}")


def selftest():
    assert parts("1. Какой сбор?\n- Какой срок?\n\n", "q") == ["Какой сбор?", "Какой срок?"]
    assert parts("", "q") == ["q"]
    assert round_robin([["a", "b", "c"], ["b", "d"]], 3) == ["a", "b", "d"]
    assert missed_acts(["lex-1/p-1", "lex-2/p-3"], ["lex-1/p-9"]) == 1
    assert "{n}" in prompts.DECOMPOSE
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    args = [a for a in args if a not in ("--dry", "--embed")]
    commands = {"run": lambda *a: run(*a, dry="--dry" in sys.argv), "report": report, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
