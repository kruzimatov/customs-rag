"""Free cached-vector raw/rewrite fusion and exact-search diagnostic. Dev first."""
import json
import sys
import zlib
from contextlib import nullcontext
from pathlib import Path

import numpy as np
from pydantic import BaseModel

from eval import hybrid_grid as hg
from app import config, retrieval
from eval.models import FinalItem, RunRow, dump, load
from eval.stats import paired


class Result(BaseModel):
    id: str
    group: str
    multi: bool
    followup: bool
    gold: list[str]
    baseline: list[str]
    fused: list[str]
    exact: list[str]
    vector_overlap: float


def fuse(a: list[str], b: list[str], k: int) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in (a, b):
        for rank, cid in enumerate(ranking, 1):
            scores[cid] = scores.get(cid, 0) + 1 / (k + rank)
    return sorted(scores, key=lambda cid: (-scores[cid], cid))


class ConnectionPool:
    def __init__(self, conn):
        self.conn = conn

    def connection(self):
        return nullcontext(self.conn)


def report(rows: list[Result]) -> bool:
    passed = False
    for name, subset in (("all", rows), ("multi", [r for r in rows if r.multi]),
                         ("single", [r for r in rows if not r.multi])):
        if not subset:
            continue
        recall = lambda r, field: len(set(r.gold) & set(getattr(r, field)[:12])) / len(set(r.gold))
        groups = [r.group for r in subset]
        base = [recall(r, "baseline") for r in subset]
        new = [recall(r, "fused") for r in subset]
        d = paired(new, base, groups)
        complete = lambda field: sum(set(r.gold) <= set(getattr(r, field)[:12]) for r in subset) / len(subset)
        halves = [[n - b for r, n, b in zip(subset, new, base) if zlib.crc32(r.group.encode()) % 2 == h] for h in (0, 1)]
        means = [sum(v) / len(v) if v else 0 for v in halves]
        print(name, "n", len(subset), "baseline", sum(base)/len(base), "fused", sum(new)/len(new),
              "delta", str(d), "halves", means, "complete", complete("baseline"), complete("fused"))
        if name == "all":
            passed = d.ci[0] > 0 and min(means) > 0 and complete("fused") >= complete("baseline")
            print("exact minus live gold recall", paired([recall(r, "exact") for r in subset], base, groups))
            print("mean live/exact vector top-depth overlap", np.mean([r.vector_overlap for r in subset]))
    print("DEV SCREEN", "PASS" if passed else "FAIL")
    return passed


def run(split: str, output: str) -> None:
    if split not in ("dev", "val"):
        raise ValueError("Only dev/val supported")
    cache = json.loads(Path(hg.VECTORS).read_text())
    saved = {r.id: r for r in load(f"eval/score-{split}-e2-flash.jsonl", RunRow)}
    items = load(f"eval/golden/{split}.jsonl", FinalItem)
    original_pool = retrieval.pool
    rows: list[Result] = []
    skipped: dict[str, list[str]] = {}
    with original_pool.connection() as conn:
        scope = {lex for lex, in conn.execute("SELECT lex_id FROM documents WHERE searchable AND status <> 'repealed'")}
        retrieval.pool = ConnectionPool(conn)
        try:
            for item in items:
                reason = None
                q = saved[item.id].question if item.id in saved else None
                raw = item.turns[-1] if len(item.turns) == 1 else q
                if not item.citations:
                    reason = "no citation gold (F/G cannot be scored by retrieval recall)"
                elif any(g.split('/')[0].removeprefix('lex-') not in scope for g in item.citations):
                    reason = "excluded gold act"
                elif not q or any(f"{hg.KEY}|{t}" not in cache for t in (q, raw)):
                    reason = "missing cached query"
                if reason:
                    skipped.setdefault(reason, []).append(item.id)
                    continue
                v = np.array(cache[f"{hg.KEY}|{q}"])
                rv = np.array(cache[f"{hg.KEY}|{raw}"])
                with conn.transaction():
                    conn.execute("SET LOCAL statement_timeout = '60s'")
                    base = hg.ranked(q, v, hg.TODAY)
                    raw_hits = hg.ranked(raw, rv, hg.TODAY) if raw != q else base
                    vector_sql = f"SELECT c.id FROM chunks c JOIN documents d USING (lex_id) WHERE d.searchable AND d.status <> 'repealed' AND c.{config.EMBED_COLUMN} IS NOT NULL ORDER BY c.{config.EMBED_COLUMN} <=> %s LIMIT %s"
                    approx = [r[0] for r in conn.execute(vector_sql, (v, config.SEARCH_DEPTH))]
                    conn.execute("SET LOCAL enable_indexscan = off")
                    conn.execute("SET LOCAL enable_bitmapscan = off")
                    exact_vec = [r[0] for r in conn.execute(vector_sql, (v, config.SEARCH_DEPTH))]
                    exact = hg.ranked(q, v, hg.TODAY)
                rows.append(Result(id=item.id, group=item.group, multi=len({g.split('/')[0] for g in item.citations}) > 1,
                                   followup=len(item.turns)>1, gold=item.citations, baseline=base,
                                   fused=fuse(base, raw_hits, config.RRF_K) if raw != q else base, exact=exact,
                                   vector_overlap=len(set(approx)&set(exact_vec))/max(1,len(exact_vec))))
                if len(rows) % 20 == 0:
                    print("processed",len(rows),flush=True)
        finally:
            retrieval.pool = original_pool
    dump(output, rows)
    print("excluded rows", skipped)
    report(rows)


if __name__ == "__main__":
    run(*sys.argv[1:])
