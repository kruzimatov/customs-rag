"""Tune hybrid retrieval on dev without an LLM: how much gold reaches the reranker pool (top 30) and the top 8.

  python -m eval.tune_retrieval FINAL.jsonl...   question vectors are embedded once and kept in eval/.query-vectors.json
                                                 (about $0.003 for dev); every later run is free, plain SQL on local Postgres

Each question fetches long keyword and vector lists once; every setting is then fused in Python, the same way
app/retrieval.py does it (RRF over chunk rows, pieces of one пункт share one citation).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from app import config
from app.retrieval import _or_query
from eval.models import FinalItem, load

VECTORS = Path(__file__).parent / ".query-vectors.json"
DEPTH = 200  # rows fetched per side; the widest setting tried
KW = """SELECT id FROM chunks, to_tsquery('russian', %(words)s) q, plainto_tsquery('russian', %(text)s) a
        WHERE tsv @@ q ORDER BY tsv @@ a DESC, ts_rank_cd(tsv, q, 1) DESC LIMIT %(n)s"""
VEC = f"SELECT id FROM chunks ORDER BY {config.EMBED_COLUMN} <=> %(v)s LIMIT %(n)s"


def _vectors(questions):
    cache = json.loads(VECTORS.read_text()) if VECTORS.exists() else {}
    key = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"
    todo = [q for q in questions if f"{key}|{q}" not in cache]
    if todo:
        from langchain_openai import OpenAIEmbeddings

        emb = OpenAIEmbeddings(model=config.EMBED_MODEL, dimensions=config.EMBED_DIMENSIONS)
        cache.update({f"{key}|{q}": v for q, v in zip(todo, emb.embed_documents(todo))})
        VECTORS.write_text(json.dumps(cache))
        print(f"embedded {len(todo)} new questions")
    return {q: np.array(cache[f"{key}|{q}"]) for q in questions}


def fuse(kw, vec, n=50, k=60, wk=1.0, wv=1.0, cap=None, docs=None, top=30):
    """Citation IDs in final order. cap: most пункты per document. docs: keep only the best few documents."""
    score = defaultdict(float)
    for w, rows in ((wk, kw[:n]), (wv, vec[:n])):
        for r, cid in enumerate(rows, 1):
            score[cid] += w / (k + r)
    ranked = list(dict.fromkeys(c.split("#")[0] for c in sorted(score, key=score.get, reverse=True)))
    if docs:
        best = defaultdict(float)
        for c in sorted(score, key=score.get, reverse=True):
            best[c.split("/")[0]] = max(best[c.split("/")[0]], score[c])
        keep = set(sorted(best, key=best.get, reverse=True)[:docs])
        ranked = [c for c in ranked if c.split("/")[0] in keep]
    if cap:
        per, out = defaultdict(int), []
        for c in ranked:
            per[c.split("/")[0]] += 1
            if per[c.split("/")[0]] <= cap:
                out.append(c)
        ranked = out
    return ranked[:top]


SETTINGS = {"today (n50 k60 1:1)": {}}
SETTINGS |= {f"k={k}": {"k": k} for k in (10, 30, 100)}
SETTINGS |= {f"n={n}": {"n": n} for n in (100, 200)}
SETTINGS |= {f"weights kw:vec {a}:{b}": {"wk": a, "wv": b} for a, b in ((1, 2), (2, 1), (1, 0), (0, 1))}
SETTINGS |= {f"cap {c} per doc": {"cap": c} for c in (3, 5)}
SETTINGS |= {f"top {d} docs only": {"docs": d} for d in (5, 8)}
SETTINGS |= {f"weights 1:{b}": {"wv": b} for b in (3, 4, 6)}
SETTINGS |= {f"1:{b} k=10": {"wv": b, "k": 10} for b in (2, 3)}
SETTINGS |= {f"1:{b} n=100": {"wv": b, "n": 100} for b in (2, 3)}
SETTINGS |= {"1:3 top 8 docs": {"wv": 3, "docs": 8}}


def _recall(gold, ids):
    return len(set(gold) & set(ids)) / len(gold)


def main(*files):
    items = [i for f in files for i in load(f, FinalItem) if i.citations]
    vectors = _vectors([" ".join(i.turns) for i in items])
    lists = {}
    with psycopg.connect(config.DATABASE_URL) as conn:
        register_vector(conn)
        conn.execute(f"SET hnsw.ef_search = {DEPTH * 2}")
        for i in items:
            q = " ".join(i.turns)
            p = {"words": _or_query(q), "text": q, "v": vectors[q], "n": DEPTH}
            lists[i.id] = ([r[0] for r in conn.execute(KW, p)], [r[0] for r in conn.execute(VEC, p)])
    groups = {"all": items, "B+C+E": [i for i in items if i.type in "BCE"], "C": [i for i in items if i.type == "C"]}
    print(f"{len(items)} dev items with gold; macro recall of gold пункты")
    print(f"{'setting':<24}" + "".join(f"{g + ' @30':>11}{g + ' @8':>10}" for g in groups))
    for name, s in SETTINGS.items():
        line = f"{name:<24}"
        for g in groups.values():
            pools = [(i.citations, fuse(*lists[i.id], **s)) for i in g]
            line += f"{np.mean([_recall(c, p) for c, p in pools]):>11.3f}{np.mean([_recall(c, p[:8]) for c, p in pools]):>10.3f}"
        print(line)


def selftest():
    kw, vec = ["a/p-1", "b/p-1#1", "b/p-1#2"], ["b/p-1#1", "c/p-2", "a/p-1"]
    assert fuse(kw, vec)[0] in ("a/p-1", "b/p-1") and len(fuse(kw, vec)) == 3
    assert fuse(kw, vec, wk=0) == ["b/p-1", "c/p-2", "a/p-1"]
    assert fuse(["a/p-1", "a/p-2", "a/p-3", "b/p-1"], [], cap=2) == ["a/p-1", "a/p-2", "b/p-1"]
    assert fuse(["a/p-1", "b/p-1", "c/p-1"], [], docs=2) == ["a/p-1", "b/p-1"]
    print("ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["test"] else main(*sys.argv[1:])
