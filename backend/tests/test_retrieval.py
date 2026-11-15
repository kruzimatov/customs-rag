import numpy as np

from app import config, retrieval
from app.retrieval import Hit, _first_citations, _or_query, documents, rank


def hit(chunk_id: str, similarity: float | None = None) -> Hit:
    return Hit(id=chunk_id, lex_id=chunk_id.split("/")[0], path="p", text=chunk_id, similarity=similarity)


HITS = [hit("a/p-1#2", 0.4), hit("b/p-1"), hit("a/p-1#1", 0.7), hit("c/p-2", 0.2)]


def test_pieces_share_one_citation():
    assert HITS[0].citation == "a/p-1" and hit("b/p-1").citation == "b/p-1"


def test_first_citations_keeps_every_piece_of_a_kept_punkt():
    assert [h.id for h in _first_citations(HITS, 2)] == ["a/p-1#2", "b/p-1", "a/p-1#1"]


def test_documents_dedupe_before_the_cut():
    docs = documents(HITS, 2)
    assert [d.metadata["id"] for d in docs] == ["a/p-1", "b/p-1"]
    assert docs[0].page_content == "a/p-1#2"  # the best-placed piece stands for the пункт


def test_best_similarity_covers_all_hits():
    docs = documents(HITS, 2)
    assert docs[1].metadata["similarity"] is None  # keyword-only hit
    assert {d.metadata["best_similarity"] for d in docs} == {0.7}


def test_empty_search():
    assert documents([], 8) == [] and rank("q", []) == []


def test_rank_keeps_search_order_when_the_reranker_is_off(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_RERANK_MODEL", "")
    assert rank("q", HITS) == HITS


def test_rank_sorts_by_reranker_score(monkeypatch):
    monkeypatch.setattr("app.rag.rerank_local.scores", lambda question, texts: [0.1, 0.9, 0.5, 0.2])
    assert [h.id for h in rank("q", HITS)] == ["b/p-1", "a/p-1#1", "c/p-2", "a/p-1#2"]


def test_keyword_query_cannot_inject_syntax():
    assert _or_query("а ТН ВЭД?") == "ТН | ВЭД"
    assert _or_query("a & b | !c") == "''"
    assert _or_query("?") == "''"


def test_query_vector_uses_local_model_when_configured(monkeypatch):
    monkeypatch.setattr(retrieval.config, "EMBED_PROVIDER", "local")
    monkeypatch.setattr(retrieval.embed_local, "encode", lambda texts: np.array([[0.6, 0.8]] * len(texts)))
    assert retrieval.query_vector("вопрос").tolist() == [0.6, 0.8]


def test_windows_cover_long_text():
    from app.retrieval import windows

    assert windows("abc", 0) == ["abc"] and windows("abc", 10) == ["abc"]
    text = "".join(str(i % 10) for i in range(6000))
    parts = windows(text, 1500)
    assert all(len(p) <= 1500 for p in parts) and parts[0] == text[:1500] and text.endswith(parts[-1])
    assert len(parts) == 7
