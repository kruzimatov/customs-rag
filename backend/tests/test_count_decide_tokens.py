from eval.count_decide_tokens import CONDITIONAL


def test_conditional_examples_are_invented_and_keep_the_base_prompt():
    assert "жираф" in CONDITIONAL.lower()
    assert "refrigerated" in CONDITIONAL.lower()
    assert all(word not in CONDITIONAL.lower() for word in ("ядерн", "игруш", "пломб", "шкур", "картоф"))
