"""Staged search: wide hybrid search, a second search inside the best acts, then a local cross-encoder sorts it all.

Hybrid = Postgres full-text (russian) + pgvector, merged with weighted Reciprocal Rank Fusion.
Keyword hits that contain every word rank above hits that contain some; rank is length-normalised (ts_rank_cd flag 1),
so long table pieces no longer bury short exact пункты.

Run: python -m app.retrieval "вопрос"   (one paid embedding call unless EMBED_PROVIDER=local)
"""
import math
import re
import sys
from functools import lru_cache

import numpy as np
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_openai import OpenAIEmbeddings
from psycopg import sql
from pydantic import BaseModel

from app import config
from app.db import pool
from app.rag import embed_gemini, embed_local, rerank

_COL = sql.Identifier(config.EMBED_COLUMN)

SEARCH = sql.SQL("""
WITH kw AS (
    SELECT id, row_number() OVER (ORDER BY all_words DESC, rank DESC) AS r
    FROM (SELECT c.id, c.tsv @@ a AS all_words, ts_rank_cd(c.tsv, q, 1) AS rank
          FROM chunks c JOIN documents d USING (lex_id), to_tsquery('russian', %(words)s) q, plainto_tsquery('russian', %(text)s) a
          WHERE c.tsv @@ q AND d.searchable AND (%(include_repealed)s OR d.status IS DISTINCT FROM 'repealed')
          ORDER BY all_words DESC, rank DESC LIMIT %(n)s) s
),
vec AS (
    SELECT id, dist, row_number() OVER (ORDER BY dist) AS r
    FROM (SELECT c.id, c.{col} <=> %(v)s AS dist
          FROM chunks c JOIN documents d USING (lex_id)
          WHERE d.searchable AND (%(include_repealed)s OR d.status IS DISTINCT FROM 'repealed')
          ORDER BY c.{col} <=> %(v)s LIMIT %(n)s) s
)
SELECT c.id, c.lex_id, c.path, c.text, 1 - vec.dist AS similarity
FROM kw FULL JOIN vec USING (id)
JOIN chunks c USING (id)
ORDER BY coalesce(%(wk)s / (%(rrf)s + kw.r), 0) + coalesce(%(wv)s / (%(rrf)s + vec.r), 0) DESC
""").format(col=_COL)

INSIDE = sql.SQL("""
SELECT c.id, c.lex_id, c.path, c.text, 1 - (c.{col} <=> %(v)s) AS similarity
FROM chunks c JOIN documents d USING (lex_id)
WHERE c.lex_id = %(lex)s AND d.searchable AND (%(include_repealed)s OR d.status IS DISTINCT FROM 'repealed')
ORDER BY c.{col} <=> %(v)s LIMIT %(n)s
""").format(col=_COL)


@lru_cache(maxsize=1)
def _openai() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=config.EMBED_MODEL, dimensions=config.EMBED_DIMENSIONS, request_timeout=config.EMBED_TIMEOUT)


def query_vector(question: str) -> np.ndarray:
    """The question's vector from the model that filled EMBED_COLUMN."""
    if config.EMBED_PROVIDER == "local":
        return embed_local.encode([config.EMBED_QUERY_PREFIX + question])[0]
    if config.EMBED_PROVIDER == "gemini":
        return embed_gemini.query(question)
    return np.array(_openai().embed_query(question))


class Hit(BaseModel):
    """One chunk row found by search. Pieces of a long пункт (id#1, id#2) share one citation."""

    id: str
    lex_id: str
    path: str
    text: str
    similarity: float | None = None  # None for keyword-only hits
    snippet: str | None = None  # the slice the cross-encoder rated best; None when it is off

    @property
    def citation(self) -> str:
        return self.id.split("#")[0]


def _or_query(question):
    # any word may match (OR); only word characters reach to_tsquery, so its syntax cannot be injected
    return " | ".join(w for w in re.findall(r"\w+", question) if len(w) > 1)  # empty: to_tsquery matches nothing


def _first_citations(hits: list[Hit], n: int) -> list[Hit]:
    """Rows of the first n distinct пункты, order kept."""
    keep = set(list(dict.fromkeys(h.citation for h in hits))[:n])
    return [h for h in hits if h.citation in keep]


def _hits(rows) -> list[Hit]:
    return [Hit(id=i, lex_id=lex, path=path, text=text, similarity=sim) for i, lex, path, text, sim in rows]


def search(question: str, vector: np.ndarray) -> list[Hit]:
    """Chunk rows, best first: the wide hybrid list, then the closest rows inside its best acts.

    The right act is often found while the right пункт is not, so each of the best acts is searched again alone.
    """
    params = {"words": _or_query(question), "text": question, "v": vector, "n": config.SEARCH_DEPTH,
              "rrf": config.RRF_K, "wk": config.KEYWORD_WEIGHT, "wv": config.VECTOR_WEIGHT,
              "include_repealed": config.RETRIEVE_REPEALED}
    with pool.connection() as conn:
        hits = _first_citations(_hits(conn.execute(SEARCH, params)), config.WIDE_POOL)
        acts = list(dict.fromkeys(h.lex_id for h in _first_citations(hits, config.RERANK_POOL)))[: config.INSIDE_ACTS]
        seen = {h.id for h in hits}
        for lex_id in acts:
            rows = conn.execute(INSIDE, {"lex": lex_id, "v": vector, "n": config.INSIDE_ACT_LIMIT,
                                         "include_repealed": config.RETRIEVE_REPEALED})
            hits += [h for h in _hits(rows) if h.id not in seen]
    return hits


def rank(question: str, hits: list[Hit]) -> list[Hit]:
    """Hits sorted by the local cross-encoder; search order when it is switched off."""
    if not config.LOCAL_RERANK_MODEL or not hits:
        return hits
    pieces = [(n, f"{h.path}\n{w}") for n, h in enumerate(hits) for w in windows(h.text, config.RERANK_WINDOW_CHARS)]
    best: list[tuple[float, str]] = [(float("-inf"), "")] * len(hits)
    for (n, text), score in zip(pieces, rerank.scores(question, [text for _, text in pieces])):
        best[n] = max(best[n], (score, text), key=lambda pair: pair[0])
    by_score = sorted(range(len(hits)), key=lambda n: -best[n][0])
    # the cross-encoder's rank, pulled a little toward the search rank: two weak judges agree more often than one
    fused = {n: math.log1p(ce_rank) + config.RERANK_SEARCH_WEIGHT * math.log1p(n) for ce_rank, n in enumerate(by_score)}
    return [hits[n].model_copy(update={"snippet": best[n][1].split("\n", 1)[1]}) for n in sorted(by_score, key=fused.get)]


def windows(text: str, size: int) -> list[str]:
    """Overlapping slices (half-size step) so the cross-encoder, which reads about 512 tokens, sees all of a long text."""
    if size <= 0 or len(text) <= size:
        return [text]
    step = size // 2
    return [text[i : i + size] for i in range(0, len(text) - step, step)]


def documents(hits: list[Hit], k: int) -> list[Document]:
    """The first k пункты as documents; a пункт in several pieces is shown by its best piece."""
    best = max((h.similarity or 0 for h in hits), default=0)  # over all hits: keyword-only hits carry no similarity
    docs: dict[str, Document] = {}
    for h in hits:
        meta = {"id": h.citation, "piece": h.id, "lex_id": h.lex_id, "path": h.path, "similarity": h.similarity, "best_similarity": best,
                "snippet": h.snippet or h.text}  # what the LLM reranker reads
        docs.setdefault(h.citation, Document(page_content=h.text, metadata=meta))
    return list(docs.values())[:k]


# pieces of a long пункт in number order (id#2 before id#10); exact piece IDs from a saved run come first
BY_ID = """SELECT id, lex_id, path, text, NULL FROM chunks WHERE split_part(id, '#', 1) = ANY(%(ids)s)
           ORDER BY id = ANY(%(pieces)s) DESC, split_part(id, '#', 1), coalesce(nullif(split_part(id, '#', 2), ''), '0')::int"""


PIECES = """SELECT id, text FROM chunks WHERE split_part(id, '#', 1) = %(id)s
            ORDER BY coalesce(nullif(split_part(id, '#', 2), ''), '0')::int"""


def pieces(citation: str) -> list[tuple[str, str]]:
    """Every piece of one пункт as (piece ID, text) in number order; one row when the пункт was not split."""
    with pool.connection() as conn:
        return conn.execute(PIECES, {"id": citation}).fetchall()


def neighbour_ids(citations: list[str], span: int, skip: set[str]) -> list[str]:
    """IDs within `span` пункт numbers of each citation, in order, without the ones in `skip`."""
    out: dict[str, None] = {}
    for c in citations:
        if m := re.match(r"(.*?)(\d+)$", c):
            out |= {f"{m[1]}{int(m[2]) + d}": None for d in range(-span, span + 1) if d and int(m[2]) + d > 0}
    return [i for i in out if i not in skip and i not in citations]


def fetch_documents(ids: list[str], pieces: list[str] = ()) -> list[Document]:
    """The given пункты as documents, in the given order. IDs that do not exist are simply not returned.
    A long пункт is shown by its piece listed in `pieces` (the one a saved run showed), else by its first piece."""
    if not ids:
        return []
    with pool.connection() as conn:
        found = documents(_hits(conn.execute(BY_ID, {"ids": ids, "pieces": list(pieces)})), len(ids))
    order = {c: n for n, c in enumerate(ids)}
    return sorted(found, key=lambda d: order[d.metadata["id"]])


def candidates(question: str, k: int) -> list[Document]:
    """The full search for one question: hybrid search, inside-act search, cross-encoder; the first k пункты."""
    return documents(rank(question, search(question, query_vector(question))), k)


class HybridRetriever(BaseRetriever):
    k: int = config.RERANK_POOL

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        return candidates(query, self.k)


if __name__ == "__main__":
    for d in HybridRetriever().invoke(sys.argv[1]):
        sim = d.metadata["similarity"]
        print(f"sim={sim if sim is None else round(sim, 3)}  {d.metadata['id']}")
        print("   ", d.metadata["path"][-100:])
