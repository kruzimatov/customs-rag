from eval.in_act_pool_diagnosis import cause


def test_cause_prefers_neighbour_over_size():
    assert cause("lex-1/pril-2/p-10", ["lex-1/pril-2/p-8"], 100, 100) == (True, False, False, "neighbour_of_shown")


def test_cause_finds_different_annex_and_short_chunk():
    assert cause("lex-1/pril-2/p-10", ["lex-1/pril-3/p-1"], 40, 100) == (False, False, True, "different_annex")
    assert cause("lex-1/main/st-10", [], 40, 100) == (False, False, False, "very_short")
