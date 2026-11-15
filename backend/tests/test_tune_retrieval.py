from eval.tune_retrieval import expand, fuse, parts

KW, VEC = ["a/p-1", "b/p-1#1", "b/p-1#2"], ["b/p-1#1", "c/p-2", "a/p-1"]


def test_fuse_merges_pieces_into_citations():
    assert fuse(KW, VEC)[0] in ("a/p-1", "b/p-1") and len(fuse(KW, VEC)) == 3


def test_fuse_weights():
    assert fuse(KW, VEC, wk=0) == ["b/p-1", "c/p-2", "a/p-1"]


def test_fuse_cap_per_document_and_top_documents():
    assert fuse(["a/p-1", "a/p-2", "a/p-3", "b/p-1"], [], cap=2) == ["a/p-1", "a/p-2", "b/p-1"]
    assert fuse(["a/p-1", "b/p-1", "c/p-1"], [], docs=2) == ["a/p-1", "b/p-1"]


def test_fuse_question_parts():
    assert fuse([], ["a/p-1"], part_lists=[["b/p-1"], ["b/p-1"]], wp=1) == ["b/p-1", "a/p-1"]


def test_expand_adds_legal_terms():
    assert expand("Фура и ГТД") == ("Фура | ГТД | (автотранспортное | транспортное <-> средство)"
                                    " | (таможенная <-> декларация)")


def test_one_part_questions_are_not_split():
    assert parts("Где оформить груз?") == [] and parts("Нет в списке тех, что разрешено?") == []


def test_multi_part_questions_are_split_with_their_context():
    assert parts("Можно везти газ? А если повезу, что будет с газом?") == [
        "Можно везти газ?", "А если повезу, что будет с газом?"]
    assert parts("Везём ртуть. Нужно ли разрешение, кто его даёт, и поедем мы сами?") == [
        "Везём ртуть. Нужно ли разрешение", "Везём ртуть. кто его даёт", "Везём ртуть. поедем мы сами?"]
