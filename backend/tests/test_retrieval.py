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
    monkeypatch.setattr(config, "RERANK_SEARCH_WEIGHT", 0)
    monkeypatch.setattr("app.rag.rerank.scores", lambda question, texts: [0.1, 0.9, 0.5, 0.2])
    assert [h.id for h in rank("q", HITS)] == ["b/p-1", "a/p-1#1", "c/p-2", "a/p-1#2"]


def test_rank_keeps_the_best_window_as_snippet(monkeypatch):
    monkeypatch.setattr(config, "RERANK_WINDOW_CHARS", 4)
    long = Hit(id="x/p-1", lex_id="x", path="path", text="aaaabbbbcccc")
    monkeypatch.setattr("app.rag.rerank.scores", lambda question, texts: [float("bbbb" in t) for t in texts])
    (hit,) = rank("q", [long])
    assert "bbbb" in hit.snippet and len(hit.snippet) == 4
    assert documents([hit], 1)[0].metadata["snippet"] == hit.snippet
    assert documents([long], 1)[0].metadata["snippet"] == long.text  # reranker off: whole text


def test_keyword_query_cannot_inject_syntax():
    assert _or_query("а ТН ВЭД?") == "ТН | ВЭД"
    assert _or_query("a & b | !c") == ""
    assert _or_query("?") == ""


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


def test_rank_blends_search_rank(monkeypatch):
    monkeypatch.setattr("app.rag.rerank.scores", lambda question, texts: [0.50, 0.49, 0.48, 0.9])
    monkeypatch.setattr(config, "RERANK_SEARCH_WEIGHT", 0)
    assert rank("q", HITS)[0].id == HITS[3].id  # cross-encoder alone: its favourite wins
    monkeypatch.setattr(config, "RERANK_SEARCH_WEIGHT", 5)
    assert rank("q", HITS)[0].id == HITS[0].id  # heavy search weight: search order wins


def test_neighbour_scores():
    from app.retrieval import _neighbour_scores

    cites = ["a/p-1", "a/p-2", "a/p-5", "b/p-2", "a/main"]
    assert _neighbour_scores(cites, [0.9, 0.1, 0.4, 0.8, 0.7], 2) == [0.1, 0.9, 0.0, 0.0, 0.0]
    assert _neighbour_scores(cites, [0.9, 0.1, 0.4, 0.8, 0.7], 4)[2] == 0.9


def test_neighbour_ids():
    from app.retrieval import neighbour_ids

    assert neighbour_ids(["a/p-1", "a/p-2", "b/main"], 1, {"a/p-3"}) == []
    assert neighbour_ids(["a/p-5"], 2, {"a/p-6"}) == ["a/p-3", "a/p-4", "a/p-7"]


def test_answer_prompt_variants():
    from app import prompts

    for rule in prompts.CITE_RULES.values():
        assert rule in prompts.ANSWER.format(cite_rule=rule, found_rule=prompts.FOUND_RULES["found"])


def test_fuse_hits_rrf_by_punkt():
    from app.retrieval import Hit, fuse_hits
    h = lambda i: Hit(id=i, lex_id="l", path="p", text=i)
    a = [h("x"), h("y#1"), h("y#2"), h("z")]
    b = [h("y#2"), h("w"), h("x")]
    fused = fuse_hits([a, b])
    assert [x.citation for x in fused][:2] == ["y", "x"]  # y: ranks 2 and 1, x: ranks 1 and 3
    assert [x.id for x in fused if x.citation == "y"] == ["y#2"]  # rows from the list that ranked y best
    assert {x.citation for x in fused} == {"x", "y", "z", "w"}


def test_round_robin_shares_slots():
    from langchain_core.documents import Document
    from app.retrieval import round_robin
    d = lambda i: Document(page_content=i, metadata={"id": i})
    out = round_robin([[d("a"), d("b"), d("c")], [d("b"), d("x")]], 3)
    assert [x.metadata["id"] for x in out] == ["a", "b", "x"]


def test_status_flips_count_both_directions():
    from eval.models import RunRow
    from eval.stages import status_flips, wrong_status
    row = lambda i, exp, got: RunRow(id=i, type="B", expected_status=exp, gold=[], status=got, cited=[], retrieved=[], answer="", seconds=0)
    base = [row("a", "answered", "answered"), row("b", "not_found", "answered"), row("c", "answered", "answered")]
    new = [row("a", "answered", "not_found"), row("b", "not_found", "not_found"), row("c", "answered", "answered")]
    assert status_flips(new, base) == {"broke": 1, "fixed": 1}
    assert wrong_status(new) == {"answered->not_found": 1}


def test_stage_noise_and_multi_act():
    from eval.models import RunRow
    from eval.stages import multi_act, noise
    r = RunRow(id="q", type="B", expected_status="answered", gold=["a/p-1", "b/p-2"], status="answered",
               cited=["a/p-1", "a/p-9"], retrieved=["a/p-1", "a/p-9", "c/p-1"], answer="", seconds=0)
    assert multi_act(r) and not multi_act(r.model_copy(update={"gold": ["a/p-1", "a/p-2"]}))
    assert noise([r], "top") == 2 and noise([r], "cited") == 1
