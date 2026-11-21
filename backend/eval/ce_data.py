"""Training data for the cross-encoder: made-up questions about пункты outside the golden set, each with the wrong
пункты our own search ranks highest for it (hard negatives).

  python -m eval.ce_data make OUT.jsonl [N] --dry     sample N пункты (default CE_TRAIN_N) and print the cost, no call
  python -m eval.ce_data make OUT.jsonl [N]           paid: one chat call and one embedding per пункт; resumes from OUT
  python -m eval.ce_data test                         offline self-check

No golden пункт is trained on, as a source or as a negative: the citations and seeds of dev, val and test are read
only to be skipped.
"""
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import config
from eval import prompts, settings
from eval.models import TrainRow, dump, load

GOLDEN = Path(__file__).parent / "golden"
SPLITS = ("dev", "val", "test")


def golden_ids() -> set[str]:
    """Every gold and seed пункт of all splits. Only these two fields are used; questions are never looked at."""
    ids = set()
    for split in SPLITS:
        for line in open(GOLDEN / f"{split}.jsonl", encoding="utf-8"):
            if line.strip():
                row = json.loads(line)
                ids |= {c.split("#")[0] for c in row["citations"] + row["seed"]}
    return ids


def sample(rows: list[tuple[str, str, str]], skip: set[str], n: int, seed: int) -> list[tuple[str, str, str]]:
    """n random пункты (id, path, text) not in skip and long enough to ask about; a long пункт's first piece stands for it."""
    first: dict[str, tuple[str, str]] = {}
    for cid, path, text in rows:
        first.setdefault(cid.split("#")[0], (path, text))
    pool = sorted(c for c, (_, text) in first.items() if c not in skip and len(text) >= settings.CE_MIN_CHARS)
    return [(c, *first[c]) for c in random.Random(seed).sample(pool, min(n, len(pool)))]


def negatives(source: str, ranked: list[str], near: set[str], k: int) -> list[str]:
    """The first k ranked пункты that are neither the source nor its neighbours (a neighbour may answer it too)."""
    return [c for c in dict.fromkeys(ranked) if c != source and c not in near][:k]


def make(out, n=None, dry=False):
    from app.db import pool

    with pool.connection() as conn:
        rows = conn.execute("SELECT id, path, text FROM chunks ORDER BY id").fetchall()
    done = {r.source for r in load(out, TrainRow)} if Path(out).exists() else set()
    gold = golden_ids()  # skipped as sources and as negatives: training must not move any golden пункт's score
    todo = [p for p in sample(rows, gold, int(n or settings.CE_TRAIN_N), settings.CE_SEED) if p[0] not in done]
    if dry:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
        tokens = sum(len(enc.encode(f"{prompts.CE_QUESTION}\n{path}\n{text}")) for _, path, text in todo)
        cost = (tokens * settings.CHAT_PRICE_INPUT + len(todo) * settings.CE_QUESTION_OUT_TOKENS * settings.CHAT_PRICE_OUTPUT) / 1e6
        print(f"{len(todo)} пункты, {tokens} input tokens: at most ${cost:.2f} chat plus about $0.02 of question embeddings")
        return
    import numpy as np
    from langchain_core.globals import set_llm_cache
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    from app.retrieval import _openai, neighbour_ids, search, windows
    from eval.score import CACHE, SqliteCache, TokenUsage

    set_llm_cache(SqliteCache(CACHE))
    usage = TokenUsage()
    llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT,
                     max_tokens=settings.CE_QUESTION_OUT_TOKENS, callbacks=[usage])
    shown = lambda path, text: f"{path}\n{windows(text, config.RERANK_WINDOW_CHARS)[0]}"  # what rank() feeds the cross-encoder
    kept = 0
    for start in range(0, len(todo), settings.CE_BATCH):
        part = todo[start : start + settings.CE_BATCH]
        replies = llm.batch([[SystemMessage(prompts.CE_QUESTION), HumanMessage(f"{path}\n{text}")] for _, path, text in part],
                            config={"max_concurrency": 8})
        asked = [(p, r.content.strip()) for p, r in zip(part, replies) if r.content.strip() not in ("", "-")]
        vectors = _openai().embed_documents([q for _, q in asked]) if asked else []
        with ThreadPoolExecutor(4) as ex:  # the DB pool holds 5 connections
            found = list(ex.map(lambda qv: search(qv[0], np.array(qv[1])), zip([q for _, q in asked], vectors)))
        new = []
        for ((cid, path, text), q), hits in zip(asked, found):
            first = {}
            for h in hits:
                first.setdefault(h.citation, h)
            near = set(neighbour_ids([cid], settings.CE_NEIGHBOUR_SPAN, set()))
            neg = negatives(cid, list(first)[: config.RERANK_POOL], near | gold, settings.CE_NEGATIVES)
            if len(neg) == settings.CE_NEGATIVES:  # training stacks each question's candidates, so every row needs the same count
                new.append(TrainRow(source=cid, question=q, positive=shown(path, text), negative_ids=neg,
                                    negatives=[shown(first[c].path, first[c].text) for c in neg]))
        dump(out, new, mode="a")
        kept += len(new)
        print(f"{start + len(part)}/{len(todo)} пункты, {kept} rows kept, chat ${usage.cost:.3f}", flush=True)


def selftest():
    rows = [("a/p-1", "P", "x" * 200), ("a/p-2#1", "P", "y" * 200), ("a/p-2#2", "P", "z" * 200), ("a/p-3", "P", "short")]
    assert sample(rows, {"a/p-1"}, 5, 0) == [("a/p-2", "P", "y" * 200)]  # gold skipped, first piece kept, short dropped
    assert negatives("a/p-5", ["a/p-5", "a/p-6", "b/p-1", "b/p-1", "c/p-2", "d/p-1"], {"a/p-6"}, 2) == ["b/p-1", "c/p-2"]
    assert "return only: -" in prompts.CE_QUESTION
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    args = [a for a in args if a != "--dry"]
    commands = {"make": lambda *a: make(*a, dry="--dry" in sys.argv), "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
