from eval.expert_review import judge, labels

PASSAGES = [
    {"item": "q", "passage": "P1", "gold": True, "cited_by_bot": True},
    {"item": "q", "passage": "P2", "gold": True, "cited_by_bot": False},
    {"item": "q", "passage": "P3", "gold": False, "cited_by_bot": True},
    {"item": "q", "passage": "P4", "gold": False, "cited_by_bot": True},
    {"item": "q", "passage": "P5", "gold": False, "cited_by_bot": False},
]


def test_labels_are_read_from_free_text():
    assert labels("нужны p1, P3 и P12") == {"P1", "P3", "P12"}
    assert labels("") == set()


def test_findings_separate_bot_errors_alternatives_and_gold_errors():
    answer = {"item": "q", "necessary": "P1, P5", "valid_alternatives": "P3", "system_failure": "пропустил нужный текст"}
    f = judge(answer, PASSAGES)
    assert f["bot_missed"] == ["P5"]
    assert f["valid_alternative"] == ["P3"]
    assert f["bot_wrong_citation"] == ["P4"]
    assert f["gold_too_narrow"] == ["P5"]
    assert f["gold_too_wide"] == ["P2"]


def test_uncertain_or_short_evidence_stays_open():
    assert judge({"item": "q", "necessary": "P1", "uncertain_or_disputed": "спорно"}, PASSAGES) == {"item": "q", "open": True}
    assert judge({"item": "q", "insufficient_evidence": "недостаточно данных"}, PASSAGES)["open"]


def test_a_question_left_blank_is_not_counted():
    assert judge({"item": "q", "necessary": "", "system_failure": ""}, PASSAGES) == {"item": "q", "open": False, "unanswered": True}
