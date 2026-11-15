import math

from eval.stats import estimate, paired


def test_independent_items():
    e = estimate([0, 1, 0, 1], ["a", "b", "c", "d"])
    assert e.mean == 0.5 and e.groups == 4
    assert math.isclose(e.se, 0.25)


def test_items_of_one_group_widen_the_error():
    e = estimate([0, 0, 1, 1], ["a", "a", "b", "b"])
    assert e.groups == 2
    assert math.isclose(e.se, math.sqrt(2) / 4)


def test_identical_runs_have_no_difference():
    d = paired([0.2, 0.9], [0.2, 0.9], ["a", "b"])
    assert d.mean == 0 and d.se == 0 and d.ci == (0, 0)


def test_paired_difference_and_interval():
    d = paired([1, 1, 1], [0, 0, 1], ["a", "a", "b"])
    assert math.isclose(d.mean, 2 / 3)
    assert d.ci[0] < d.mean < d.ci[1]


def test_text_form():
    assert str(estimate([0, 1], ["a", "b"])) == "0.500 ±0.354 (95% CI -0.193 to 1.193; n=2, 2 groups)"
