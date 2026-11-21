"""Context embedding check: does embedding each пункт with the end of the previous пункт bring more gold into the top 12?
Only the vector changes; the stored text, the keyword index and the citation stay the пункт alone. Search only, no answers.

The column to fill or search is EMBED_COLUMN, so one command serves every arm. Local model only, never a paid call:
  ENV="EMBED_PROVIDER=local EMBED_MODEL=BAAI/bge-m3 EMBED_DIMENSIONS=1024 RERANK_BACKEND=modal"
  env $ENV EMBED_COLUMN=embedding_bge_ctx python -m eval.context_embed embed      fill the new column (empty rows only)
  env $ENV EMBED_COLUMN=embedding_bge     python -m eval.context_embed run RUN.jsonl OUT.json   base arm
  env $ENV EMBED_COLUMN=embedding_bge_ctx python -m eval.context_embed run RUN.jsonl OUT.json   context arm
  python -m eval.context_embed run RUN.jsonl OUT.json ARM         any other change (e.g. LOCAL_RERANK_MODEL), saved as ARM
  python -m eval.context_embed report OUT.json [BASE_ARM]        offline: gold in top 12 / 30, paired vs base, neighbour misses
  python -m eval.context_embed test                              offline self-check
"""
import json
import re
import sys
from pathlib import Path

from psycopg import sql

from app import config
from eval import settings
from eval.models import FinalItem, RunRow, load
from eval.stats import estimate, paired

GOLDEN = Path(__file__).parent / "golden" / "dev.jsonl"


def previous(citation: str) -> str | None:
    """The пункт numbered one lower in the same section, if the number allows."""
    m = re.match(r"(.*?)(\d+)$", citation)
    return f"{m[1]}{int(m[2]) - 1}" if m and int(m[2]) > 1 else None


def context_texts(rows: list[tuple[str, str, str]]) -> list[str]:
    """Path, end of the previous пункт, then the пункт; the пункт comes last but the cut keeps the model's limit in reach."""
    text = {cid.split("#")[0]: t for cid, _, t in rows}
    out = []
    for cid, path, t in rows:
        prev = text.get(previous(cid.split("#")[0]) or "")
        out.append(f"{path}\n…{prev[-settings.CONTEXT_PREV_CHARS:]}\n{t}" if prev else f"{path}\n{t}")
    return out


def embed():
    if config.EMBED_PROVIDER != "local":
        sys.exit("local model only: set EMBED_PROVIDER=local")
    from app.db import pool
    from app.rag import embed_local
    from ingest.load import _save

    col = sql.Identifier(config.EMBED_COLUMN)
    with pool.connection() as conn:
        conn.execute(sql.SQL("ALTER TABLE chunks ADD COLUMN IF NOT EXISTS {} vector({})").format(col, sql.Literal(config.EMBED_DIMENSIONS)))
        conn.commit()  # ALTER locks the whole table until committed; the app must keep reading while vectors are made
        rows = conn.execute("SELECT id, path, text FROM chunks ORDER BY id").fetchall()
        todo = {r[0] for r in conn.execute(sql.SQL("SELECT id FROM chunks WHERE {} IS NULL").format(col))}
        keep = [(r, t) for r, t in zip(rows, context_texts(rows)) if r[0] in todo]  # context needs every row, only empty ones are written
        print(f"{len(keep)} of {len(rows)} chunks to embed into {config.EMBED_COLUMN}")
        _save(conn, col, [r for r, _ in keep], [t for _, t in keep], embed_local.encode)


def run(run_path, out, arm=None):
    """Saves the top 30 per question under the arm name (default: the column); questions already done for it are skipped."""
    from app.retrieval import documents, rank, search
    from eval.tune_retrieval import _vectors

    arm = arm or config.EMBED_COLUMN
    gold = {i.id: i.citations for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text()) if Path(out).exists() else {}
    rows = [r for r in load(run_path, RunRow) if gold.get(r.id) and r.question and arm not in done.get(r.id, {})]
    vectors = _vectors([r.question for r in rows])
    for r in rows:
        top = documents(rank(r.question, search(r.question, vectors[r.question])), config.RERANK_POOL)
        done.setdefault(r.id, {})[arm] = [d.metadata["id"] for d in top]
        Path(out).write_text(json.dumps(done, ensure_ascii=False))
    print(f"{len(rows)} questions searched as {arm}")


def recall(gold: list[str], ids: list[str]) -> float:
    return len(set(gold) & set(ids)) / len(gold)


def neighbour_misses(gold: list[str], ids: list[str], span: int = 2) -> int:
    """Gold пункты not shown but within `span` numbers of a shown one."""
    from app.retrieval import neighbour_ids

    return len(set(neighbour_ids(ids, span, set())) & (set(gold) - set(ids)))


def report(out, base="embedding_bge"):
    items = {i.id: i for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text())
    arms = sorted({a for v in done.values() for a in v})
    ids = sorted(i for i in done if set(arms) <= done[i].keys())
    groups = [items[i].group for i in ids]
    print(f"{len(ids)} questions with every arm: {', '.join(arms)}")
    for k in (config.TOP_K, config.RERANK_POOL):
        old = [recall(items[i].citations, done[i][base][:k]) for i in ids]
        for arm in arms:
            new = [recall(items[i].citations, done[i][arm][:k]) for i in ids]
            print(f"top{k:<3} {arm:<20} {estimate(new, groups)}" + (f"\n       vs {base}: {paired(new, old, groups)}" if arm != base else ""))
    for arm in arms:
        print(f"gold next to a shown пункт but not in the top {config.TOP_K}, {arm}: "
              f"{sum(neighbour_misses(items[i].citations, done[i][arm][:config.TOP_K]) for i in ids)}")


def selftest():
    assert previous("lex-1/pril-1/p-8") == "lex-1/pril-1/p-7" and previous("lex-1/main/p-1") is None
    assert previous("lex-1/main/intro") is None
    rows = [("lex-1/m/p-1", "Акт > гл. 1", "первый"), ("lex-1/m/p-2#1", "Акт > гл. 1", "второй")]
    assert context_texts(rows) == ["Акт > гл. 1\nпервый", "Акт > гл. 1\n…первый\nвторой"]
    assert recall(["a", "b"], ["b"]) == 0.5
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    commands = {"embed": embed, "run": run, "report": report, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
