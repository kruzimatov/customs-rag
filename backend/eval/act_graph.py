"""R97: act reference graph from the text (regex, free). Edges: a пункт cites another act by date and number
("от 12 октября 2022 года № ПП-393"), or cites a Customs Code article ("статьи 116 Таможенного кодекса").

  python -m eval.act_graph stats              edge counts
  python -m eval.act_graph reach RUN.jsonl    multi-act dev: are missing gold acts linked to the acts in the top 12?
  python -m eval.act_graph test
"""
import json
import re
import sys
from collections import defaultdict

CODE = "lex-2876352"
MONTHS = {m: i for i, m in enumerate(["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
                                       "сентября", "октября", "ноября", "декабря"], 1)}
REF = re.compile(r"от (\d{1,2}) (" + "|".join(MONTHS) + r") (\d{4}) (?:года|г\.)\s*(?:№|N)\s*([А-ЯA-Zа-я\-]*\d+)")
OWN = re.compile(r"(\d{2})\.(\d{2})\.(\d{4}),\s*(?:№|N)\s*([А-ЯA-Zа-я\-]*\d+)")
CODE_ART = re.compile(r"стать\w* (\d+)(?:[^.;]{0,40}?)Таможенного кодекса")


def key(day, month, year, number) -> tuple[int, int, int, str]:
    return int(year), int(month), int(day), re.sub(r"\D", "", number)


def own_keys(adopted_by: str) -> list[tuple]:
    return [key(d, m, y, n) for d, m, y, n in OWN.findall(adopted_by or "")]


def refs(text: str) -> list[tuple]:
    return [key(d, MONTHS[m], y, n) for d, m, y, n in REF.findall(text)]


def build(conn) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """act -> acts it cites, and пункт -> Customs Code articles it cites."""
    acts = {}
    for lex, by in conn.execute("SELECT lex_id, adopted_by FROM documents"):
        for k in own_keys(by):
            acts[k] = f"lex-{lex}"
    out, code = defaultdict(set), defaultdict(set)
    for cid, text in conn.execute("SELECT split_part(id, '#', 1), text FROM chunks"):
        src = cid.split("/")[0]
        for k in refs(text):
            if k in acts and acts[k] != src:
                out[src].add(acts[k])
        if src != CODE:
            for n in CODE_ART.findall(text):
                code[cid].add(f"{CODE}/main/st-{n}")
                out[src].add(CODE)
    return out, code


def reach(run: str) -> None:
    import numpy as np

    from eval import hybrid_grid as hg  # sets the embedding-2 config before app modules load
    from app.db import pool
    from eval.models import FinalItem, load

    hg.use_rewrites(run)
    cache = json.load(open(hg.VECTORS))
    with pool.connection() as conn:
        out, code = build(conn)
    inc = defaultdict(set)
    for a, bs in out.items():
        for b in bs:
            inc[b].add(a)
    n = cited = citing = either = arts = 0
    for i in load("eval/golden/dev.jsonl", FinalItem):
        q = hg.text(i)
        if not i.citations or not q:
            continue
        gold = {g.split("#")[0] for g in i.citations}
        if len({g.split("/")[0] for g in gold}) < 2:
            continue
        top = hg.ranked(q, np.array(cache[f"{hg.KEY}|{q}"]), hg.TODAY)[:12]
        shown = {t.split("/")[0] for t in top}
        for a in {g.split("/")[0] for g in gold} - shown:
            n += 1
            c1, c2 = any(a in out[s] for s in shown), any(s in out[a] for s in shown)
            cited += c1; citing += c2; either += c1 or c2
        arts += len(gold & {x for t in top for x in code.get(t, ())} - set(top))
    print(f"missing gold acts on multi-act dev: {n}; cited by a shown act {cited}; citing a shown act {citing}; either {either}")
    print(f"missing gold Code articles cited by a shown пункт: {arts}")


def stats() -> None:
    from app.db import pool

    with pool.connection() as conn:
        out, code = build(conn)
        n_acts = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    print(f"acts {n_acts}; acts citing others {len(out)}; act edges {sum(map(len, out.values()))};"
          f" пункты citing Code articles {len(code)}; Code article edges {sum(map(len, code.values()))}")


def test() -> None:
    assert refs("постановлением от 12 октября 2022 года № ПП-393 утвержден") == [(2022, 10, 12, "393")]
    assert own_keys("Президент, 12.10.2022, № 393") == [(2022, 10, 12, "393")]
    assert CODE_ART.findall("согласно статье 116 Таможенного кодекса") == ["116"]
    print("ok")


if __name__ == "__main__" and sys.argv[1] != "dev":
    {"stats": lambda: stats(), "reach": lambda: reach(sys.argv[2]), "test": test}[sys.argv[1]]()


def expand(top: list[str], ranked: list[str], linked: dict[str, set[str]], acts: int, per: int) -> list[str]:
    """Acts linked (either way) to acts in top, not in top: the first `acts` by their best rank, `per` best пункты each."""
    shown = {t.split("/")[0] for t in top}
    cand = set().union(*(linked.get(s, set()) for s in shown)) - shown
    order = [a for a in dict.fromkeys(r.split("/")[0] for r in ranked[len(top):]) if a in cand][:acts]
    return [r for a in order for r in [x for x in ranked[len(top):] if x.split("/")[0] == a][:per]]


def dev(run: str) -> None:
    import zlib

    import numpy as np

    from eval import hybrid_grid as hg
    from app.db import pool
    from eval.models import FinalItem, load
    from eval.stats import paired

    hg.use_rewrites(run)
    cache = json.load(open(hg.VECTORS))
    with pool.connection() as conn:
        out, _ = build(conn)
    linked = defaultdict(set)
    for a, bs in out.items():
        for b in bs:
            linked[a].add(b); linked[b].add(a)
    arms = [(1, 1), (1, 2), (2, 1), (2, 2), (3, 1)]
    rows = []
    for i in load("eval/golden/dev.jsonl", FinalItem):
        q = hg.text(i)
        if not i.citations or not q:
            continue
        r = hg.ranked(q, np.array(cache[f"{hg.KEY}|{q}"]), hg.TODAY)
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda ids: len(gold & set(ids)) / len(gold)
        row = {"group": i.group, "multi": len({g.split("/")[0] for g in gold}) > 1}
        for arm in arms:
            add = expand(r[:12], r, linked, *arm)
            row[arm] = (share(r[:12] + add), share(r[: 12 + len(add)]), len(add), len(gold & set(add)))
        rows.append(row)
    groups = [x["group"] for x in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    m = [x for x in rows if x["multi"]]
    for arm in arms:
        d = paired([x[arm][0] for x in rows], [x[arm][1] for x in rows], groups)
        dm = paired([x[arm][0] for x in m], [x[arm][1] for x in m], [x["group"] for x in m])
        h = [np.mean([x[arm][0] - x[arm][1] for x, k in zip(rows, half) if k == s]) for s in (0, 1)]
        print(f"acts {arm[0]} per {arm[1]}: {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {h[0]:+.3f} {h[1]:+.3f}"
              f" | multi-act {dm.mean:+.3f} (CI {dm.ci[0]:+.3f} to {dm.ci[1]:+.3f}) | added {np.mean([x[arm][2] for x in rows]):.1f}/q,"
              f" gold added {sum(x[arm][3] for x in rows)}")


if __name__ == "__main__" and sys.argv[1] == "dev":
    dev(sys.argv[2])
