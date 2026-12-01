"""R77: gemini-embedding-001 (the lex.uz paper's best retriever) in place of OpenAI vectors. Paid Google API, owner approved 25 Nov.

  python -m eval.gemini_embed embed    chunks without a Gemini vector -> chunks.embedding_gemini (RETRIEVAL_DOCUMENT); resumes.
                                       Texts over the 2,048-token input limit are embedded in pieces and averaged (counted, logged).
  python -m eval.gemini_embed queries [val]  questions (last turn) -> eval/.query-vectors.json under "gemini-embedding-001:1536|q"
  python -m eval.gemini_embed rank [val]     same search + cross-encoder with the Gemini column -> eval/rank-SPLIT-gemini.jsonl
  python -m eval.gemini_embed base val       OpenAI arm on val (needs cached OpenAI query vectors) -> eval/rank-val-openai.jsonl
  python -m eval.gemini_embed report [val]   paired gold@5/@12/@30, Gemini vs OpenAI, clustered by group
  python -m eval.gemini_embed test     offline self-check

Same embed text as ingest (path + text). Keep rule, set before the run: gold@12 +0.02 or more with CI above 0.
"""
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

# R80: GEMINI_EMBED=2 uses gemini-embedding-2 (8,192-token input; ignores taskType, so the task goes in the text)
V2 = os.environ.get("GEMINI_EMBED") == "2"
MODEL, DIMS, COLUMN = ("gemini-embedding-2", 1536, "embedding_gemini2") if V2 else ("gemini-embedding-001", 1536, "embedding_gemini")
PREFIX = {"RETRIEVAL_QUERY": "task: search result | query: ", "RETRIEVAL_DOCUMENT": "title: none | text: "}  # ponytail: EmbeddingGemma-style prompts, not confirmed in Gemini docs
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}"
BATCH, TIMEOUT, RETRIES = 100, 60, 6
PIECE_CHARS = 13000 if V2 else 3500  # keeps a piece under the input limit (8,192 / 2,048 tokens) even at 1.7 chars/token
EVAL = Path(__file__).parent
BASE = {"dev": EVAL / "rank-dev-full.jsonl", "val": EVAL / "rank-val-openai.jsonl"}  # OpenAI arm per split


def ranks(split: str) -> Path:
    return EVAL / f"rank-{split}-gemini{'2' if V2 else ''}.jsonl"
log = logging.getLogger(__name__)


def _post(method: str, body: dict) -> dict:
    from dotenv import dotenv_values

    key = os.environ.get("GEMINI_API_KEY") or dotenv_values(".env")["GEMINI_API_KEY"]
    req = urllib.request.Request(f"{URL}:{method}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return json.load(r)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            code = getattr(e, "code", None)
            if code not in (None, 429, 500, 503) or attempt == RETRIES - 1:
                raise
            log.warning("Gemini %s failed (%s), retry %d", method, code or e, attempt + 1)
            time.sleep(2 ** attempt * 5)
    raise RuntimeError("unreachable")


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v)  # Gemini vectors below 3,072 dimensions are not normalised


def pieces(text: str, size: int = PIECE_CHARS) -> list[str]:
    """Line-boundary pieces of at most `size` characters (a longer line is cut)."""
    out, cur = [], ""
    for line in text.splitlines():
        for part in [line[i : i + size] for i in range(0, max(len(line), 1), size)]:
            if cur and len(cur) + 1 + len(part) > size:
                out.append(cur)
                cur = part
            else:
                cur = f"{cur}\n{part}" if cur else part
    return out + ([cur] if cur else [])


def embed(texts: list[str], task: str) -> list[np.ndarray]:
    """One normalised vector per text; texts longer than PIECE_CHARS are the mean of their pieces' vectors."""
    flat = [(n, p) for n, t in enumerate(texts) for p in pieces(t)]
    vecs: list[np.ndarray] = []
    for i in range(0, len(flat), BATCH):
        reqs = [{"model": f"models/{MODEL}", "content": {"parts": [{"text": PREFIX[task] + p if V2 else p}]},
                 "outputDimensionality": DIMS, **({} if V2 else {"taskType": task})} for _, p in flat[i : i + BATCH]]
        vecs += [unit(np.array(e["values"], dtype=np.float32)) for e in _post("batchEmbedContents", {"requests": reqs})["embeddings"]]
    out: list[list[np.ndarray]] = [[] for _ in texts]
    for (n, _), v in zip(flat, vecs):
        out[n].append(v)
    return [unit(np.mean(vs, axis=0)) for vs in out]


def embed_corpus() -> None:
    from psycopg import sql

    from app.db import pool
    from ingest.chunker import embed_text

    col = sql.Identifier(COLUMN)
    with pool.connection() as conn:
        conn.execute(sql.SQL("ALTER TABLE chunks ADD COLUMN IF NOT EXISTS {} vector({})").format(col, sql.Literal(DIMS)))
        rows = conn.execute(sql.SQL("SELECT id, path, text FROM chunks WHERE {} IS NULL ORDER BY id").format(col)).fetchall()
        texts = [embed_text({"path": p, "text": t}) for _, p, t in rows]
        split = sum(len(pieces(t)) > 1 for t in texts)
        print(f"{len(rows)} chunks to embed with {MODEL} into {COLUMN}; {split} embedded in pieces and averaged")
        step = BATCH * 5
        for i in range(0, len(rows), step):
            vecs = embed(texts[i : i + step], "RETRIEVAL_DOCUMENT")
            with conn.cursor() as cur:
                cur.executemany(sql.SQL("UPDATE chunks SET {} = %s WHERE id = %s").format(col),
                                [(str(v.tolist()), r[0]) for v, r in zip(vecs, rows[i : i + step])])
            conn.commit()
            print(f"embedded {min(i + step, len(rows))}/{len(rows)}", flush=True)
        conn.execute(sql.SQL("CREATE INDEX IF NOT EXISTS {} ON chunks USING hnsw ({} vector_cosine_ops)").format(
            sql.Identifier(f"chunks_{COLUMN}_idx"), col))


def embed_queries(split: str = "dev") -> None:
    from eval.act_quota import VECTORS
    from eval.models import FinalItem, load

    cache = json.loads(VECTORS.read_text())
    todo = sorted({q for i in load(EVAL / "golden" / f"{split}.jsonl", FinalItem) if i.citations for q in [i.turns[-1]]} - {
        k.split("|", 1)[1] for k in cache if k.startswith(f"{MODEL}:{DIMS}|")})
    for q, v in zip(todo, embed(todo, "RETRIEVAL_QUERY")):
        cache[f"{MODEL}:{DIMS}|{q}"] = v.tolist()
    VECTORS.write_text(json.dumps(cache))
    print(f"{len(todo)} {split} questions embedded")


def rank(split: str = "dev", gemini: bool = True) -> None:
    if gemini:
        os.environ |= {"EMBED_MODEL": MODEL, "EMBED_DIMENSIONS": str(DIMS), "EMBED_COLUMN": COLUMN}
    from eval import act_quota

    act_quota.GOLDEN = EVAL / "golden" / f"{split}.jsonl"  # rank_all reads its module globals at call time
    act_quota.RANKS = ranks(split) if gemini else BASE[split]
    act_quota.rank_all()


def report(split: str = "dev") -> None:
    from eval.act_quota import RankRow, parts, share
    from eval.models import load
    from eval.stats import estimate, paired

    base = {r.id: r for r in load(BASE[split], RankRow)}
    new = {r.id: r for r in load(ranks(split), RankRow) if r.id in base}
    rows = [base[i] for i in new]
    print(f"{len(rows)} {split} questions in both, {len({r.group for r in rows})} groups")
    for k in (5, 12, 30):
        for name, part in parts(rows):
            g = [r.group for r in part]
            a = [share(r.gold, [x.id for x in new[r.id].ranked[:k]]) for r in part]
            b = [share(r.gold, [x.id for x in r.ranked[:k]]) for r in part]
            d = paired(a, b, g)
            print(f"  gold@{k:<2} {name:<11} gemini {estimate(a, g)}\n  {'':<20}openai {estimate(b, g)}"
                  f"\n  {'':<20}gemini - openai {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})")
        hit = lambda rs, r: any(c in r.gold for c in [x.id for x in rs.ranked[:k]])
        print(f"  any gold in top {k}: gemini {np.mean([hit(new[r.id], r) for r in rows]):.3f}, "
              f"openai {np.mean([hit(r, r) for r in rows]):.3f}")


def test() -> None:
    assert pieces("a\nb\nc", 3) == ["a\nb", "c"]
    assert pieces("x" * 7, 3) == ["xxx", "xxx", "x"]
    assert pieces("short") == ["short"]
    v = unit(np.array([3.0, 4.0]))
    assert abs(float(np.linalg.norm(v)) - 1) < 1e-6
    print("ok")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    {"embed": embed_corpus, "queries": embed_queries, "rank": rank, "base": lambda s: rank(s, gemini=False), "report": report,
     "test": test}[sys.argv[1]](*sys.argv[2:])
