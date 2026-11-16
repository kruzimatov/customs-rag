"""Tune hybrid retrieval on dev without an LLM: how much gold reaches the reranker pool (top 30) and the top 8.

  python -m eval.tune_retrieval FINAL.jsonl...   question vectors are embedded once and kept in eval/.query-vectors.json
                                                 (about $0.003 for dev); every later run is free, plain SQL on local Postgres
  python -m eval.tune_retrieval split FINAL.jsonl...    print the question parts and their embedding size, no API call
  python -m eval.tune_retrieval --parts FINAL.jsonl...  also search with each question part
  python -m eval.tune_retrieval app FINAL.jsonl...      the app's own staged search and local reranker against the old
                                                        1:1 pool, with error bars (free; about 12 s per question)
  --embed                                         allow paid embedding of questions or parts not yet cached

Each question fetches long keyword and vector lists once; every setting is then fused in Python, the same way
app/retrieval.py does it (RRF over chunk rows, pieces of one пункт share one citation).
"""
import json
import re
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
SYNONYMS = json.loads((Path(__file__).parent / "synonyms.json").read_text())  # start of a user word -> legal terms
DEPTH = 200  # rows fetched per side; the widest setting tried
TOP = config.TOP_K  # пункты the answer step sees
KW = """SELECT id FROM chunks, to_tsquery('russian', %(words)s) q, plainto_tsquery('russian', %(text)s) a
        WHERE tsv @@ q ORDER BY tsv @@ a DESC, ts_rank_cd(tsv, q, 1) DESC LIMIT %(n)s"""
VEC = f"SELECT id FROM chunks ORDER BY {config.EMBED_COLUMN} <=> %(v)s LIMIT %(n)s"


ASK = r"(?:кто|чем|как\w*|сколько|где|когда|куда|можно|нужно|надо|должн\w*|в какой|до какого)\b"


def parts(q):
    """Clauses of a multi-part question, each with the question's statements in front. [] for a one-part question."""
    sents = re.split(r"(?<=[.!?])\s+", q.strip())
    ctx = " ".join(s for s in sents if not s.endswith("?"))
    clauses = [c.strip(" ,") for s in sents if s.endswith("?")
               for c in ([s] if re.search(r"\bесли\b", s, re.I)  # "А если X, что будет?" is one question
                         else re.split(rf",\s*и\s+|,\s*(?:а\s+)?(?={ASK})|\s+и\s+(?={ASK})", s, flags=re.I))]
    clauses = [c for c in clauses if len(c.split()) >= 2]
    return [f"{ctx} {c}".strip() for c in clauses] if len(clauses) > 1 else []


def expand(question):
    """The OR keyword query plus the legal terms for the user's own words (фура -> транспортное средство)."""
    words = {w.lower() for w in re.findall(r"\w+", question)}
    extra = dict.fromkeys(t for start, t in SYNONYMS.items() if any(w.startswith(start) for w in words))
    return " | ".join(p for p in [_or_query(question), *(f"({t})" for t in extra)] if p)


def _vectors(questions):
    cache = json.loads(VECTORS.read_text()) if VECTORS.exists() else {}
    key = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"
    todo = [q for q in questions if f"{key}|{q}" not in cache]
    if todo and config.EMBED_PROVIDER == "local":
        from app.rag import embed_local

        cache.update({f"{key}|{q}": v.tolist() for q, v in zip(todo, embed_local.encode(todo))})
        VECTORS.write_text(json.dumps(cache))
        todo = []
    if todo and "--embed" not in sys.argv:  # never a paid call by accident
        sys.exit(f"{len(todo)} questions have no cached vector; rerun with --embed to embed them (paid)")
    if todo:
        from langchain_openai import OpenAIEmbeddings

        emb = OpenAIEmbeddings(model=config.EMBED_MODEL, dimensions=config.EMBED_DIMENSIONS)
        cache.update({f"{key}|{q}": v for q, v in zip(todo, emb.embed_documents(todo))})
        VECTORS.write_text(json.dumps(cache))
        print(f"embedded {len(todo)} new questions")
    return {q: np.array(cache[f"{key}|{q}"]) for q in questions}


def fuse(kw, vec, n=50, k=60, wk=1.0, wv=1.0, cap=None, docs=None, top=30, part_lists=(), wp=0.0):
    """Citation IDs in final order. cap: most пункты per document. docs: keep only the best few documents.
    part_lists: one vector list per question part, each with weight wp."""
    score = defaultdict(float)
    for w, rows in ((wk, kw[:n]), (wv, vec[:n]), *((wp, p[:n]) for p in part_lists)):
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
SETTINGS |= {"keyword only + synonyms": {"wv": 0, "syn": 1}, "1:1 + synonyms": {"syn": 1},
             "1:3 n=100 + synonyms": {"wv": 3, "n": 100, "syn": 1}, "1:2 n=100 + synonyms": {"wv": 2, "n": 100, "syn": 1}}
SETTINGS |= {f"1:3 n=100 + parts w{w}": {"wv": 3, "n": 100, "wp": w} for w in (1, 2, 3)}


def _fuse(lists, s):
    kw, vec, part_lists, kw_syn = lists
    s = dict(s)
    return fuse(kw_syn if s.pop("syn", 0) else kw, vec, part_lists=part_lists, **s)


def _recall(gold, ids):
    return len(set(gold) & set(ids)) / len(gold)


def split(*files):
    import tiktoken

    qs = [" ".join(i.turns) for f in files for i in load(f, FinalItem) if i.citations]
    ps = [p for q in qs for p in parts(q)]
    for q in qs[:15]:
        print(q, *(f"   -> {p}" for p in parts(q)), sep="\n")
    tokens = sum(len(tiktoken.get_encoding("cl100k_base").encode(p)) for p in ps)
    print(f"\n{sum(bool(parts(q)) for q in qs)} of {len(qs)} questions split, {len(ps)} parts, {tokens} tokens"
          f" = ${tokens * 0.13 / 1e6:.4f} at $0.13 per 1M (text-embedding-3-large list price)")


def main(*files):
    with_parts = "--parts" in files
    files = [f for f in files if f not in ("--parts", "--embed")]
    items = [i for f in files for i in load(f, FinalItem) if i.citations]
    vectors = _vectors([" ".join(i.turns) for i in items])
    if with_parts:
        vectors |= _vectors([p for i in items for p in parts(" ".join(i.turns))])
    lists = {}
    with psycopg.connect(config.DATABASE_URL) as conn:
        register_vector(conn)
        conn.execute(f"SET hnsw.ef_search = {DEPTH * 2}")
        for i in items:
            q = " ".join(i.turns)
            p = {"words": _or_query(q), "text": q, "v": vectors[q], "n": DEPTH}
            pl = [[r[0] for r in conn.execute(VEC, {"v": vectors[x], "n": DEPTH})] for x in parts(q)] if with_parts else []
            lists[i.id] = ([r[0] for r in conn.execute(KW, p)], [r[0] for r in conn.execute(VEC, p)], pl,
                           [r[0] for r in conn.execute(KW, p | {"words": expand(q)})])
    groups = {"all": items, "B+C+E": [i for i in items if i.type in "BCE"], "C": [i for i in items if i.type == "C"]}
    print(f"{len(items)} dev items with gold; macro recall of gold пункты")
    print(f"{'setting':<24}" + "".join(f"{g + ' @30':>11}{g + ' @8':>10}" for g in groups))
    for name, s in SETTINGS.items():
        if "wp" in s and not with_parts:
            continue
        line = f"{name:<24}"
        for g in groups.values():
            pools = [(i.citations, _fuse(lists[i.id], s)) for i in g]
            line += f"{np.mean([_recall(c, p) for c, p in pools]):>11.3f}{np.mean([_recall(c, p[:8]) for c, p in pools]):>10.3f}"
        print(line)


def app_check(*files, save=None):
    """Gold recall of the app's real search code (app.retrieval) on cached question vectors, paired with the old pool.
    save: JSON file for the app's пункт IDs per item, to pair two settings later."""
    from app.retrieval import documents, rank, search
    from eval.stats import estimate, paired

    items = [i for f in files for i in load(f, FinalItem) if i.citations]
    vectors = _vectors([" ".join(i.turns) for i in items])
    old, new = [], []
    with psycopg.connect(config.DATABASE_URL) as conn:
        register_vector(conn)
        conn.execute(f"SET hnsw.ef_search = {DEPTH * 2}")
        for i in items:
            q = " ".join(i.turns)
            p = {"words": _or_query(q), "text": q, "v": vectors[q], "n": DEPTH}
            old.append(fuse([r[0] for r in conn.execute(KW, p)], [r[0] for r in conn.execute(VEC, p)]))
            new.append([d.metadata["id"] for d in documents(rank(q, search(q, vectors[q])), config.RERANK_POOL)])
    if save:
        Path(save).write_text(json.dumps({i.id: ids for i, ids in zip(items, new)}, ensure_ascii=False))
    groups = [i.group for i in items]
    print(f"{len(items)} items with gold; local reranker: {config.LOCAL_RERANK_MODEL or 'off'}")
    for k in (config.RERANK_POOL, TOP):
        a = [_recall(i.citations, ids[:k]) for i, ids in zip(items, new)]
        b = [_recall(i.citations, ids[:k]) for i, ids in zip(items, old)]
        print(f"gold recall @{k}\n  app pipeline  {estimate(a, groups)}\n  old 1:1 pool  {estimate(b, groups)}"
              f"\n  difference    {paired(a, b, groups)}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["split"]:
        split(*sys.argv[2:])
    elif sys.argv[1:2] == ["app"]:
        args = sys.argv[2:]
        save = args.pop(args.index("--save") + 1) if "--save" in args else None
        app_check(*[a for a in args if a != "--save"], save=save)
    else:
        main(*sys.argv[1:])
