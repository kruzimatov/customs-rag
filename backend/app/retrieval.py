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
from app.rag import embed_local, rerank

_COL = sql.Identifier(config.EMBED_COLUMN)

SEARCH = sql.SQL("""
WITH kw AS (
    SELECT id, row_number() OVER (ORDER BY all_words DESC, rank DESC) AS r
    FROM (SELECT id, tsv @@ a AS all_words, ts_rank_cd(tsv, q, 1) AS rank
          FROM chunks, to_tsquery('russian', %(words)s) q, plainto_tsquery('russian', %(text)s) a
          WHERE tsv @@ q
          ORDER BY all_words DESC, rank DESC LIMIT %(n)s) s
),
vec AS (
    SELECT id, dist, row_number() OVER (ORDER BY dist) AS r
    FROM (SELECT id, {col} <=> %(v)s AS dist
          FROM chunks
          ORDER BY {col} <=> %(v)s LIMIT %(n)s) s
)
SELECT c.id, c.lex_id, c.path, c.text, 1 - vec.dist AS similarity
FROM kw FULL JOIN vec USING (id)
JOIN chunks c USING (id)
ORDER BY coalesce(%(wk)s / (%(rrf)s + kw.r), 0) + coalesce(%(wv)s / (%(rrf)s + vec.r), 0) DESC
""").format(col=_COL)

INSIDE = sql.SQL("""
SELECT id, lex_id, path, text, 1 - ({col} <=> %(v)s) AS similarity
FROM chunks WHERE lex_id = %(lex)s
ORDER BY {col} <=> %(v)s LIMIT %(n)s
""").format(col=_COL)


@lru_cache(maxsize=1)
def _openai() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=config.EMBED_MODEL, dimensions=config.EMBED_DIMENSIONS, request_timeout=config.EMBED_TIMEOUT)


def query_vector(question: str) -> np.ndarray:
    """The question's vector from the model that filled EMBED_COLUMN."""
    if config.EMBED_PROVIDER == "local":
        return embed_local.encode([question])[0]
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
              "rrf": config.RRF_K, "wk": config.KEYWORD_WEIGHT, "wv": config.VECTOR_WEIGHT}
    with pool.connection() as conn:
        hits = _first_citations(_hits(conn.execute(SEARCH, params)), config.WIDE_POOL)
        acts = list(dict.fromkeys(h.lex_id for h in _first_citations(hits, config.RERANK_POOL)))[: config.INSIDE_ACTS]
        seen = {h.id for h in hits}
        for lex_id in acts:
            rows = conn.execute(INSIDE, {"lex": lex_id, "v": vector, "n": config.INSIDE_ACT_LIMIT})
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
    near = _neighbour_scores([h.citation for h in hits], [score for score, _ in best], config.RERANK_NEIGHBOUR_SPAN)
    fused = {n: math.log1p(ce_rank) + config.RERANK_SEARCH_WEIGHT * math.log1p(n) - config.RERANK_NEIGHBOUR_WEIGHT * near[n]
             for ce_rank, n in enumerate(by_score)}
    return [hits[n].model_copy(update={"snippet": best[n][1].split("\n", 1)[1]}) for n in sorted(by_score, key=fused.get)]


def _neighbour_scores(citations: list[str], scores: list[float], span: int) -> list[float]:
    """For each пункт, the best score among other пункты within `span` numbers of it in the same section, else 0.

    Rules are written as runs of neighbouring пункты, so a strong hit makes the ones next to it more likely to matter.
    """
    numbered = [re.match(r"(.*?)(\d+)$", c) for c in citations]
    by_section: dict[str, dict[int, float]] = {}
    for m, score in zip(numbered, scores):
        if m:
            section = by_section.setdefault(m[1], {})
            section[int(m[2])] = max(score, section.get(int(m[2]), 0.0))
    return [max((by_section[m[1]].get(int(m[2]) + d, 0.0) for d in range(-span, span + 1) if d), default=0.0) if m else 0.0
            for m in numbered]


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


def neighbour_documents(citations: list[str], span: int, skip: set[str]) -> list[Document]:
    """The пункты next to the given ones, for the answer context."""
    return fetch_documents(neighbour_ids(citations, span, skip))


def fuse_hits(lists: list[list[Hit]], k: int = config.RRF_K) -> list[Hit]:
    """Reciprocal rank fusion of several hit lists by пункт; each пункт keeps its rows from the list that ranked it best."""
    score: dict[str, float] = {}
    rows: dict[str, tuple[int, list[Hit]]] = {}
    for hits in lists:
        order = list(dict.fromkeys(h.citation for h in hits))
        for r, c in enumerate(order):
            score[c] = score.get(c, 0.0) + 1 / (k + r + 1)
            if c not in rows or r < rows[c][0]:
                rows[c] = (r, [h for h in hits if h.citation == c])
    return [h for c in sorted(score, key=lambda c: -score[c]) for h in rows[c][1]]


def search_both(question: str, user: str | None) -> list[Hit]:
    """Search with the rewrite and, when SEARCH_USER_WORDS is on and they differ, with the user's own words too."""
    hits = search(question, query_vector(question))
    if config.SEARCH_USER_WORDS and user and user.strip() != question.strip():
        hits = fuse_hits([hits, search(user, query_vector(user))])
    return hits


def round_robin(lists: list[list[Document]], k: int) -> list[Document]:
    """First of each list, then second of each, ..., skipping repeated пункты, until k: one strong topic cannot take every slot."""
    out: dict[str, Document] = {}
    for row in range(max(map(len, lists), default=0)):
        for docs in lists:
            if row < len(docs):
                out.setdefault(docs[row].metadata["id"], docs[row])
    return list(out.values())[:k]


class HybridRetriever(BaseRetriever):
    k: int = config.RERANK_POOL

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        hits = search(query, query_vector(query))
        return documents(rank(query, hits), self.k)


if __name__ == "__main__":
    for d in HybridRetriever().invoke(sys.argv[1]):
        sim = d.metadata["similarity"]
        print(f"sim={sim if sim is None else round(sim, 3)}  {d.metadata['id']}")
        print("   ", d.metadata["path"][-100:])
