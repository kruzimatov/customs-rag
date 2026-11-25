"""R72: per-act quota in the top 30, plus R70 forward links on top of the top 12. Offline: no OpenAI call.

  python -m eval.act_quota rank      dev items with gold: last turn, cached query vector, app search + cross-encoder (Modal)
                                     -> eval/rank-dev-full.jsonl; resumes; items without a cached vector are skipped and counted
  python -m eval.act_quota report    free: quota arms vs base at 30 and 12, then forward links vs next ranked пункты
  python -m eval.act_quota test      offline self-check

quota(A, q): the A acts with the best-ranked пункты each get their first q пункты inside the 30, displacing the
lowest-ranked others; the list keeps ranked order, so the top 12 is its first 12.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_core.documents import Document
from pydantic import BaseModel

from app import config
from eval.models import FinalItem, load
from eval.stats import estimate, paired

GOLDEN = Path(__file__).parent / "golden" / "dev.jsonl"
VECTORS = Path(__file__).parent / ".query-vectors.json"
RANKS = Path(__file__).parent / "rank-dev-full.jsonl"
POOL, TOP, LINKS = 30, 12, 2
WORKERS = 4  # parallel Modal reranker calls while building the rank cache
ARMS = [(a, q) for a in (2, 3, 5) for q in (4, 6, 8)]


class Ranked(BaseModel):
    id: str
    lex_id: str


class RankRow(BaseModel):
    id: str
    group: str
    type: str
    gold: list[str]
    ranked: list[Ranked]


def rank_all() -> None:
    import numpy as np

    from app.retrieval import rank, search

    done = {r.id for r in load(RANKS, RankRow)} if RANKS.exists() else set()
    cache = json.loads(VECTORS.read_text())
    key = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"
    items = [i for i in load(GOLDEN, FinalItem) if i.citations]
    missing = [i.id for i in items if f"{key}|{i.turns[-1]}" not in cache]
    print(f"{len(items)} dev items with gold; {len(missing)} without a cached vector, skipped: {missing}")
    todo = [i for i in items if i.id not in done and i.id not in missing]

    def one(i: FinalItem) -> RankRow:
        q = i.turns[-1]
        ranked: dict[str, Ranked] = {}
        for h in rank(q, search(q, np.array(cache[f"{key}|{q}"]))):  # a long пункт ranks at its best piece
            ranked.setdefault(h.citation, Ranked(id=h.citation, lex_id=h.lex_id))
        return RankRow(id=i.id, group=i.group, type=i.type, gold=[c.split("#")[0] for c in i.citations], ranked=list(ranked.values()))

    # ponytail: threads only so Modal runs several reranker containers at once; one writer keeps the file whole
    with RANKS.open("a", encoding="utf-8") as out, ThreadPoolExecutor(WORKERS) as ex:
        for row in ex.map(one, todo):
            out.write(row.model_dump_json() + "\n")
            out.flush()


def quota(ranked: list[Ranked], acts: int, per_act: int, k: int = POOL) -> list[str]:
    """First k пункты after giving the best `acts` acts at least `per_act` of their best пункты each; ranked order kept."""
    best = list(dict.fromkeys(r.lex_id for r in ranked))[:acts]
    must = sorted(n for lex in best for n in [n for n, r in enumerate(ranked) if r.lex_id == lex][:per_act])[:k]
    rest = [n for n in range(len(ranked)) if n not in set(must)][: k - len(must)]
    return [ranked[n].id for n in sorted(must + rest)]


def share(gold: list[str], ids: list[str]) -> float:
    return len(set(gold) & set(ids)) / len(gold)


def multi(row: RankRow) -> bool:
    return len({g.split("/")[0] for g in row.gold}) > 1


REFERENCE = re.compile(r"\b(пункт|подпункт|пп\.|п\.|стать)[а-яё]*\s+((?:\d+(?:\s*(?:,|и|-)\s*)?)+)", re.I)


def reference_ids(doc: Document) -> list[str]:
    """Copied from branch exp/stacked-decide (app/retrieval.py, commit 50054b8): IDs a пункт cites by number."""
    me = doc.metadata["id"]
    section, act = me.rsplit("/", 1)[0], me.split("/")[0]
    out: dict[str, None] = {}
    for kind, numbers in REFERENCE.findall(doc.page_content):
        for n in re.findall(r"\d+", numbers):
            ids = [f"{act}/main/st-{n}", f"{section}/st-{n}"] if kind.lower().startswith("стать") else [f"{section}/p-{n}"]
            out |= dict.fromkeys(i for i in ids if i != me)
    return list(out)


def texts(ids: set[str]) -> dict[str, str]:
    """Full text of each existing пункт (pieces joined in number order); local SQL only."""
    from app.db import pool

    q = """SELECT split_part(id, '#', 1) c, string_agg(text, ' ' ORDER BY coalesce(nullif(split_part(id, '#', 2), ''), '0')::int)
           FROM chunks WHERE split_part(id, '#', 1) = ANY(%s) GROUP BY c"""
    with pool.connection() as conn:
        return dict(conn.execute(q, (list(ids),)).fetchall())


def links(top: list[str], text: dict[str, str], exists: set[str], n: int = LINKS) -> list[str]:
    """Up to n existing пункты the top cites by number, in top order, not already in the top."""
    refs = [r for c in top if c in text for r in reference_ids(Document(page_content=text[c], metadata={"id": c}))]
    return [r for r in dict.fromkeys(refs) if r in exists and r not in top][:n]


def line(label: str, rows: list[RankRow], a: dict[str, float], b: dict[str, float] | None = None, vs: str = "vs base") -> None:
    ids = [r.id for r in rows]
    g = [r.group for r in rows]
    out = f"  {label:<16}{estimate([a[i] for i in ids], g)}"
    if b is not None:
        d = paired([a[i] for i in ids], [b[i] for i in ids], g)
        out += f"\n  {'':<16}{vs} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
    print(out)


def parts(rows: list[RankRow]) -> list[tuple[str, list[RankRow]]]:
    return [("all", rows), ("multi-act", [r for r in rows if multi(r)]), ("single-act", [r for r in rows if not multi(r)])]


def report() -> None:
    rows = load(RANKS, RankRow)
    lists = {(0, 0): {r.id: quota(r.ranked, 0, 0) for r in rows}} | {
        arm: {r.id: quota(r.ranked, *arm) for r in rows} for arm in ARMS}
    print(f"{len(rows)} items, {len({r.group for r in rows})} groups, {sum(map(multi, rows))} multi-act")
    print(f"ceiling (full ranked pool, mean {sum(len(r.ranked) for r in rows) / len(rows):.0f} пункты)")
    for name, part in parts(rows):
        line(name, part, {r.id: share(r.gold, [x.id for x in r.ranked]) for r in rows})
    gold = {r.id: r.gold for r in rows}
    score = lambda arm, k: {i: share(gold[i], ids[:k]) for i, ids in lists[arm].items()}
    kept = []
    for arm in lists:
        print(f"\n{'base' if arm == (0, 0) else f'quota A={arm[0]} q={arm[1]}'}")
        for k in (POOL, TOP):
            for name, part in parts(rows):
                line(f"@{k} {name}", part, score(arm, k), None if arm == (0, 0) else score((0, 0), k))
        if arm != (0, 0):
            ids, g = [r.id for r in rows], [r.group for r in rows]
            d30 = paired([score(arm, POOL)[i] for i in ids], [score((0, 0), POOL)[i] for i in ids], g)
            d12 = paired([score(arm, TOP)[i] for i in ids], [score((0, 0), TOP)[i] for i in ids], g)
            ok = d30.mean >= 0.02 and d30.ci[0] > 0 and d12.ci[0] > -0.01
            kept += [(d30.mean, arm)] if ok else []
            print(f"  keep rule: {'PASS' if ok else 'fail'}")
    best = max(kept)[1] if kept else max(ARMS, key=lambda arm: sum(score(arm, POOL).values()))
    print(f"\narms passing: {[a for _, a in kept]}; forward links on {best} ({'passing' if kept else 'best @30, none pass'}) and base")
    forward(rows, lists[(0, 0)], "base")
    forward(rows, lists[best], f"quota A={best[0]} q={best[1]}")


def forward(rows: list[RankRow], lists: dict[str, list[str]], label: str) -> None:
    top = {i: ids[:TOP] for i, ids in lists.items()}
    text = texts({c for t in top.values() for c in t})
    guesses = {i: [r for c in t if c in text for r in reference_ids(Document(page_content=text[c], metadata={"id": c}))]
               for i, t in top.items()}
    exists = set(texts({g for gs in guesses.values() for g in gs}))
    added = {i: links(t, text, exists) for i, t in top.items()}
    # next ranked пункты after the top 12 of this list, then of the full ranked list if the list runs out
    order = {r.id: list(dict.fromkeys(lists[r.id] + [x.id for x in r.ranked])) for r in rows}
    nxt = lambda r, n: [c for c in order[r.id] if c not in top[r.id]][:n]
    with_links = {r.id: share(r.gold, top[r.id] + added[r.id]) for r in rows}
    same_n = {r.id: share(r.gold, top[r.id] + nxt(r, len(added[r.id]))) for r in rows}
    next2 = {r.id: share(r.gold, top[r.id] + nxt(r, LINKS)) for r in rows}
    reached = sum(len((set(added[r.id]) & set(r.gold)) - set(top[r.id])) for r in rows)
    reached_multi = sum(len(set(added[r.id]) & set(r.gold)) for r in rows if multi(r))
    nongold = sum(len(set(added[r.id]) - set(r.gold)) for r in rows)
    print(f"\nforward links on {label}: {sum(map(len, added.values()))} added to {sum(bool(a) for a in added.values())} questions,"
          f" gold reached {reached} ({reached_multi} multi-act), non-gold added {nongold}")
    for name, part in parts(rows):
        print(f" {name}")
        line("12 + links", part, with_links)
        line("12 + same N", part, same_n)
        line("", part, with_links, same_n, "links minus same N")
        line("12 + next 2", part, next2)
        line("", part, with_links, next2, "links minus next 2")


def test() -> None:
    r = [Ranked(id=f"{lex}/p-{n}", lex_id=lex) for lex, n in
         [("a", 1), ("a", 2), ("b", 1), ("a", 3), ("c", 1), ("a", 4), ("b", 2), ("b", 3), ("c", 2)]]
    assert quota(r, 0, 0, 4) == ["a/p-1", "a/p-2", "b/p-1", "a/p-3"]
    assert quota(r, 2, 3, 6) == ["a/p-1", "a/p-2", "b/p-1", "a/p-3", "b/p-2", "b/p-3"]
    assert quota(r, 3, 2, 5) == ["a/p-1", "a/p-2", "b/p-1", "c/p-1", "b/p-2"]
    assert quota(r, 3, 9, 3) == ["a/p-1", "a/p-2", "b/p-1"]
    doc = Document(page_content="согласно пункту 5 и статьи 12, 14", metadata={"id": "lex-1/pril-1/p-3"})
    assert reference_ids(doc) == ["lex-1/pril-1/p-5", "lex-1/main/st-12", "lex-1/pril-1/st-12", "lex-1/main/st-14",
                                  "lex-1/pril-1/st-14"]
    assert links(["x/p-1", "x/p-2"], {"x/p-1": "пункт 2 и 7", "x/p-2": "пункт 9"}, {"x/p-7", "x/p-9"}) == ["x/p-7", "x/p-9"]
    print("ok")


if __name__ == "__main__":
    {"rank": rank_all, "report": report, "test": test}[sys.argv[1]]()
