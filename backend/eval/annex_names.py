"""R102: annex names in the heading path (dev, free apart from re-embedding about 2,000 chunks, cents).

  python -m eval.annex_names dev RUN.jsonl

2,117 of 17,207 chunks have a path whose annex label is a bare document type ("> ПОЛОЖЕНИЕ >"); the annex's name
("о порядке прохождения разрешительных процедур ...") sits only in its intro chunk. Here the label becomes
"ПОЛОЖЕНИЕ о порядке ..." (intro text after its first line, NAME_CHARS at most), and the changed chunks are
re-embedded (same text and prefix as ingest) and re-indexed for keywords in a TEMP table; the database is not changed.
Both arms are searched the same way in Python (exact cosine over all chunks, ts_rank_cd keyword list, RRF 1:3), so the
baseline is recomputed, not taken from the app's HNSW index. Question vector and R98 HyDE mix are both tried.
Diagnosis: 27 of 149 missing dev gold пункты are in nameless chunks, so the ceiling is small.
Keep rule, set before the run: gold@12 gain over the same-vector baseline, paired CI above 0, mean > 0 in both halves.
"""
import json
import re
import sys
import zlib
from pathlib import Path

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.bm25_grid import DEPTH, fuse
from eval.gemini_embed import embed
from eval.hyde_e2 import OUT as HYDE
from eval.models import FinalItem, load
from eval.split_fill import vectors
from eval.stats import paired

BARE = re.compile(r"> (ПОЛОЖЕНИЕ|ПОРЯДОК|ИНСТРУКЦИЯ|РЕГЛАМЕНТ|ПРАВИЛА|ТРЕБОВАНИЯ|ПЕРЕЧЕНЬ|МЕТОДИКА|УСТАВ)( >|$)")
NAME_CHARS = 300
CACHE = Path("eval/annex-vectors.json")
KW = """SELECT id FROM {t}, to_tsquery('russian', %(w)s) q, plainto_tsquery('russian', %(t)s) a WHERE tsv @@ q
        ORDER BY tsv @@ a DESC, ts_rank_cd(tsv, q, 1) DESC LIMIT %(n)s"""


def section(cid: str) -> str:
    return cid.split("#")[0].rsplit("/", 1)[0]


def named(path: str, intro: str | None) -> str | None:
    """The path with its bare annex label followed by the annex name, or None if nothing changes."""
    m = BARE.search(path)
    lines = (intro or "").splitlines()
    if not m or len(lines) < 2:
        return None
    name = " ".join(" ".join(lines[1:]).split())[:NAME_CHARS]
    return path[: m.start(1)] + f"{m[1]} {name}" + path[m.end(1):]


def dev(run: str) -> None:
    from app.db import pool
    from app.retrieval import _or_query
    from ingest.chunker import embed_text

    hg.use_rewrites(run)
    with pool.connection() as c:
        intros = dict(c.execute("SELECT regexp_replace(id, '/intro.*$', ''), text FROM chunks WHERE id ~ '/intro($|#)'").fetchall())
        rows = c.execute(f"SELECT id, path, text, {hg.config.EMBED_COLUMN}::text FROM chunks").fetchall()
        ids = [r[0] for r in rows]
        old = np.array([json.loads(r[3]) for r in rows], dtype=np.float32)
        new_path = {r[0]: p for r in rows if (p := named(r[1], intros.get(section(r[0]))))}
        cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
        todo = [r for r in rows if r[0] in new_path and r[0] not in cache]
        for r, v in zip(todo, embed([embed_text({"path": new_path[r[0]], "text": r[2]}) for r in todo], "RETRIEVAL_DOCUMENT") if todo else []):
            cache[r[0]] = v.tolist()
        if todo:
            CACHE.write_text(json.dumps(cache))
        print(f"{len(new_path)} chunks renamed, {len(todo)} embedded now")
        new = old.copy()
        for n, i in enumerate(ids):
            if i in cache:
                new[n] = cache[i]
        c.execute("CREATE TEMP TABLE kw AS SELECT id, tsv FROM chunks")
        c.cursor().executemany("UPDATE kw SET tsv = to_tsvector('russian', %s || ' ' || (SELECT text FROM chunks WHERE chunks.id = kw.id)) WHERE id = %s",
                      [(p, i) for i, p in new_path.items()])
        fake = json.loads(HYDE.read_text())
        items = [i for i in load("eval/golden/dev.jsonl", FinalItem) if i.citations and hg.text(i) and hg.text(i) in fake]
        qv = vectors([hg.text(i) for i in items] + [fake[hg.text(i)] for i in items])
        out = []
        for i in items:
            q = hg.text(i)
            kw = {t: [r[0] for r in c.execute(KW.format(t=t), {"w": _or_query(q), "t": q, "n": DEPTH})] for t in ("chunks", "kw")}
            v, h = qv[q], qv[fake[q]]
            gold = {g.split("#")[0] for g in i.citations}
            share = lambda r: len(gold & set(r[:12])) / len(gold)
            row = {"group": i.group}
            for name, x in (("question", v), ("mix", (v / np.linalg.norm(v) + h / np.linalg.norm(h)) / 2)):
                for arm, m, t in (("base", old, "chunks"), ("named", new, "kw")):
                    vec = [ids[j] for j in np.argsort(-(m @ x))[:DEPTH]]
                    row[name, arm] = share(fuse(kw[t], vec, 1.0))
            out.append(row)
    groups = [x["group"] for x in out]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    for name in ("question", "mix"):
        a, b = [x[name, "named"] for x in out], [x[name, "base"] for x in out]
        d = paired(a, b, groups)
        h = [np.mean([p - q for p, q, k in zip(a, b, half) if k == s]) for s in (0, 1)]
        print(f"{name} vector: base {np.mean(b):.3f}, named {np.mean(a):.3f}, {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
              f" halves {h[0]:+.3f} {h[1]:+.3f}")


def test() -> None:
    assert named("Акт > ПРИЛОЖЕНИЕ № 1 > ПОЛОЖЕНИЕ > I. Общие > п. 5", "ПОЛОЖЕНИЕ\nо порядке ввоза") == \
        "Акт > ПРИЛОЖЕНИЕ № 1 > ПОЛОЖЕНИЕ о порядке ввоза > I. Общие > п. 5"
    assert named("Таможенный кодекс > Глава 18", "x\ny") is None
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else dev(sys.argv[2])
