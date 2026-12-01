from eval.act_quota import RankRow, Ranked
from eval.multi_act_diagnosis import diagnose


def test_diagnosis_buckets_missing_gold_acts_and_counts_slots():
    row = RankRow(
        id="x", group="g", type="C", gold=["lex-1/p-1", "lex-2/p-1"],
        ranked=[Ranked(id="lex-1/p-1", lex_id="1")] + [Ranked(id=f"lex-3/p-{n}", lex_id="3") for n in range(2, 31)] +
               [Ranked(id="lex-2/p-1", lex_id="2")],
    )
    result = diagnose([row])
    assert result.first_rank_13_30 == 0
    assert result.first_rank_31_plus == 1
    assert result.slot_taking_acts[0] == ("3", 11)
