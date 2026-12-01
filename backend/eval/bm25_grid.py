"""R88: BM25 keyword list in place of ts_rank_cd, on the embedding-2 rewrite search with no cross-encoder (dev, free).

  python -m eval.bm25_grid dev       BM25 arms vs today's keyword list, both fused the same way, paired by group
  python -m eval.bm25_grid test      offline check of the BM25 scorer

R25 (16 Nov): BM25 lifted the keyword list (gold in its top 200 0.47 to 0.70) and the fused pool (+0.041), but the
cross-encoder erased it; "worth a retry if the reranker stage changes". R80 removed the cross-encoder from the Gemini
plan, so the fused list now reaches the answer step directly. BM25 here uses the lexemes Postgres already stores
(chunks.tsv) and the query's to_tsvector('russian'); k1 1.2, b 0.75; any query lexeme matches (OR), as the app does.
Both arms fuse chunk rows with the same weighted RRF as app.retrieval.SEARCH (k 60), 200 rows per side.
Keep rule, set before the run: gold@12 gain over today with paired CI above 0 and mean > 0 in both dev halves.
"""
import math
import re
import sys
import zlib
from collections import Counter, defaultdict

import numpy as np

from eval import hybrid_grid as hg
from eval.models import FinalItem, load
from eval.stats import paired

DEPTH, RRF_K, K1, B = 200, 60, 1.2, 0.75
ARMS = {"today ts_rank_cd 1:3": ("ts", 1.0), "bm25 1:3": ("bm25", 1.0), "bm25 2:3": ("bm25", 2.0)}  # (keyword list, weight); vector 3
KS = (5, 12, 30)


def lexemes(tsv: str) -> Counter:
    """'пошлин':2,7 'товар':5 -> {пошлин: 2, товар: 1}; a lexeme without positions counts once."""
    return Counter({m[1]: len(m[2].split(",")) if m[2] else 1 for m in re.finditer(r"'((?:[^']|'')+)'(?::([\d,A-D]+))?", tsv)})


class BM25:
    def __init__(self, docs: dict[str, Counter]):
        self.docs = docs
        self.avg = np.mean([sum(c.values()) for c in docs.values()])
        df = Counter(t for c in docs.values() for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.index = defaultdict(list)
        for i, c in docs.items():
            for t in c:
                self.index[t].append(i)

    def top(self, query: list[str], n: int) -> list[str]:
        score = defaultdict(float)
        for t in set(query):
            for i in self.index.get(t, []):
                tf, length = self.docs[i][t], sum(self.docs[i].values())
                score[i] += self.idf[t] * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / self.avg))
        return sorted(score, key=score.get, reverse=True)[:n]


def fuse(kw: list[str], vec: list[str], wk: float, wv: float = 3.0) -> list[str]:
    score = defaultdict(float)
    for w, rows in ((wk, kw), (wv, vec)):
        for r, i in enumerate(rows, 1):
            score[i] += w / (RRF_K + r)
    return list(dict.fromkeys(i.split("#")[0] for i in sorted(score, key=score.get, reverse=True)))


def dev() -> None:
    import json

    from app.db import pool
    from app.retrieval import _or_query

    hg.use_rewrites("eval/score-dev-decide-strict-mini.jsonl")
    cache = json.load(open(hg.VECTORS))
    with pool.connection() as c:
        bm = BM25({i: lexemes(t) for i, t in c.execute("SELECT id, tsv::text FROM chunks")})
        rows = []
        for i in load("eval/golden/dev.jsonl", FinalItem):
            q = hg.text(i)
            if not i.citations or not q:
                continue
            v = np.array(cache[f"{hg.KEY}|{q}"])
            ts = [r[0] for r in c.execute(
                """SELECT id FROM chunks, to_tsquery('russian', %(w)s) q, plainto_tsquery('russian', %(t)s) a WHERE tsv @@ q
                   ORDER BY tsv @@ a DESC, ts_rank_cd(tsv, q, 1) DESC LIMIT %(n)s""", {"w": _or_query(q), "t": q, "n": DEPTH})]
            vec = [r[0] for r in c.execute(f"SELECT id FROM chunks ORDER BY {hg.config.EMBED_COLUMN} <=> %s LIMIT %s", (v, DEPTH))]
            qlex = list(lexemes(c.execute("SELECT to_tsvector('russian', %s)::text", (q,)).fetchone()[0]))
            lists = {"ts": ts, "bm25": bm.top(qlex, DEPTH)}
            gold = {g.split("#")[0] for g in i.citations}
            kw_share = {name: len(gold & {x.split("#")[0] for x in l}) / len(gold) for name, l in lists.items()}
            rows.append({"group": i.group, "kw": kw_share, **{a: (lambda r: {k: len(gold & set(r[:k])) / len(gold) for k in KS})(
                fuse(lists[src], vec, w)) for a, (src, w) in ARMS.items()}})
    groups = [r["group"] for r in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    base = "today ts_rank_cd 1:3"
    print(f"dev n={len(rows)}; keyword list alone, gold in top {DEPTH}: ts_rank_cd {np.mean([r['kw']['ts'] for r in rows]):.3f},"
          f" bm25 {np.mean([r['kw']['bm25'] for r in rows]):.3f}")
    for a in ARMS:
        d = paired([r[a][12] for r in rows], [r[base][12] for r in rows], groups)
        halves = [np.mean([r[a][12] - r[base][12] for r, h in zip(rows, half) if h == s]) for s in (0, 1)]
        print(f"{a:<22} @5 {np.mean([r[a][5] for r in rows]):.3f} @12 {np.mean([r[a][12] for r in rows]):.3f}"
              f" @30 {np.mean([r[a][30] for r in rows]):.3f} | @12 vs today {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
              f" halves {halves[0]:+.3f} {halves[1]:+.3f}")


def test() -> None:
    assert lexemes("'пошлин':2,7 'товар':5 'x'") == Counter({"пошлин": 2, "товар": 1, "x": 1})
    bm = BM25({"a": Counter({"ввоз": 1, "товар": 1}), "b": Counter({"товар": 3}), "c": Counter({"пошлин": 1})})
    assert bm.top(["ввоз"], 3) == ["a"] and bm.top(["товар", "ввоз"], 3)[0] == "a"
    assert fuse(["x", "y"], ["y", "z"], 1.0)[0] == "y"
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else dev()
