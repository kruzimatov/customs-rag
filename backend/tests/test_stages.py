import pytest

from eval.models import RunRow
from eval.stages import recall, stage_scores

ROW = {"type": "A", "expected_status": "answered", "status": "answered", "answer": "", "seconds": 0.0}
HIT = RunRow(id="a", gold=["x", "y"], candidates=["x", "y", "z"], retrieved=["x", "z"], cited=["x"], **ROW)
MISS = RunRow(id="b", gold=["x"], retrieved=["z"], cited=["z"], **ROW)


def test_recall():
    assert recall(["x", "y"], ["y", "z", "y"]) == 0.5


def test_gold_is_followed_through_the_stages():
    scores = stage_scores([HIT, MISS])
    assert scores["pool"] == {"a": 1.0, "b": 0.0}
    assert scores["top"] == {"a": 0.5, "b": 0.0}
    assert scores["cited"] == {"a": 0.5, "b": 0.0}
    assert scores["f1"] == {"a": pytest.approx(2 / 3), "b": 0.0}


def test_run_without_pool_trace_skips_the_pool_stage():
    assert "pool" not in stage_scores([MISS])


def test_items_without_gold_count_only_in_f1():
    refused = RunRow(id="f", gold=[], retrieved=["z"], cited=[], **(ROW | {"type": "F", "expected_status": "not_found",
                                                                         "status": "not_found"}))
    scores = stage_scores([HIT, refused])
    assert "f" not in scores["top"] and scores["f1"]["f"] == 1.0
