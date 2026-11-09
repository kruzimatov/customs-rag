"""Hybrid search: Postgres full-text (russian) + pgvector, merged with Reciprocal Rank Fusion.

Run: python -m app.retrieval "вопрос"   (one paid embedding call)
"""
import re
import sys

import numpy as np
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_openai import OpenAIEmbeddings

from app import config
from app.db import pool

CANDIDATES = 50
RRF_K = 60

SEARCH = """
WITH kw AS (
    SELECT id, row_number() OVER (ORDER BY rank DESC) AS r
    FROM (SELECT id, ts_rank_cd(tsv, q) AS rank
          FROM chunks, to_tsquery('russian', %(words)s) q
          WHERE tsv @@ q
          ORDER BY rank DESC LIMIT %(n)s) s
),
vec AS (
    SELECT id, dist, row_number() OVER (ORDER BY dist) AS r
    FROM (SELECT id, embedding <=> %(v)s AS dist
          FROM chunks
          ORDER BY embedding <=> %(v)s LIMIT %(n)s) s
)
SELECT c.id, c.lex_id, c.path, c.text,
       coalesce(1.0 / (%(rrf)s + kw.r), 0) + coalesce(1.0 / (%(rrf)s + vec.r), 0) AS score,
       1 - vec.dist AS similarity
FROM kw FULL JOIN vec USING (id)
JOIN chunks c USING (id)
ORDER BY score DESC
LIMIT %(n)s
"""

_embeddings = OpenAIEmbeddings(model=config.EMBED_MODEL)


def _or_query(question):
    # any word may match (OR); only word characters reach to_tsquery, so its syntax cannot be injected
    return " | ".join(w for w in re.findall(r"\w+", question) if len(w) > 1) or "''"


class HybridRetriever(BaseRetriever):
    k: int = 8

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        params = {
            "words": _or_query(query),
            "v": np.array(_embeddings.embed_query(query)),
            "n": CANDIDATES,
            "rrf": RRF_K,
        }
        with pool.connection() as conn:
            rows = conn.execute(SEARCH, params).fetchall()
        docs, seen = [], set()
        for cid, lex_id, path, text, score, similarity in rows:
            citation = cid.split("#")[0]  # pieces of one long пункт share one citation
            if citation in seen:
                continue
            seen.add(citation)
            meta = {"id": citation, "lex_id": lex_id, "path": path, "score": float(score), "similarity": similarity}
            docs.append(Document(page_content=text, metadata=meta))
            if len(docs) == self.k:
                break
        return docs


if __name__ == "__main__":
    for d in HybridRetriever().invoke(sys.argv[1]):
        sim = d.metadata["similarity"]
        print(f"{d.metadata['score']:.4f}  sim={sim if sim is None else round(sim, 3)}  {d.metadata['id']}")
        print("   ", d.metadata["path"][-100:])
