"""Read a filled expert-review sheet against its key (R165) and sort each finding. Free, no model calls.

  python -m eval.expert_review SHEET.jsonl KEY.jsonl

Per question, from the expert's passage labels (P1, P2, …) and the key's passage roles:
- bot error: a passage the expert calls necessary that the bot did not cite (bot_missed), or a bot citation the
  expert accepts neither as necessary nor as an alternative (bot_wrong_citation); answer status is read by hand
  from the expert's «answerable» field and failure type;
- valid alternative: a bot citation outside the gold that the expert accepts as necessary or as an alternative;
- gold too narrow: necessary passages missing from the gold; gold too wide: gold passages the expert calls neither;
- open: the expert marked the question uncertain, disputed or short of evidence; nothing else is counted for it;
- unanswered: the expert filled in nothing for the question; it is left out of every count.
The selection came from failure categories, so the counts describe mechanisms, not overall accuracy.
"""
import json
import re
import sys
from collections import Counter

LABEL = re.compile(r"\bP\d+\b", re.I)


def labels(text: str) -> set[str]:
    return {m.upper() for m in LABEL.findall(text or "")}


def judge(answer: dict, passages: list[dict]) -> dict:
    """Findings for one question: answer is a sheet line, passages are its key rows (passage, gold, cited_by_bot)."""
    if not any((answer.get(f) or "").strip() for f in ("justified_answer", "necessary", "valid_alternatives",
                                                         "uncertain_or_disputed", "insufficient_evidence")):
        return {"item": answer["item"], "open": False, "unanswered": True}
    if any((answer.get(f) or "").strip() for f in ("uncertain_or_disputed", "insufficient_evidence")):
        return {"item": answer["item"], "open": True}
    necessary, alternative = labels(answer.get("necessary")), labels(answer.get("valid_alternatives"))
    gold = {p["passage"] for p in passages if p["gold"]}
    cited = {p["passage"] for p in passages if p["cited_by_bot"]}
    accepted = necessary | alternative
    return {"item": answer["item"], "open": False,
            "bot_missed": sorted(necessary - cited),
            "valid_alternative": sorted((cited - gold) & accepted),
            "bot_wrong_citation": sorted(cited - accepted),
            "gold_too_narrow": sorted(necessary - gold),
            "gold_too_wide": sorted(gold - accepted),
            "failure_type": (answer.get("system_failure") or "").strip(),
            "saved_before_opening": (answer.get("saved_before_opening_bot_answer") or "").strip()}


def main(sheet_path: str, key_path: str) -> None:
    key = [json.loads(line) for line in open(key_path, encoding="utf-8")]
    passages = {}
    for row in key:
        if "passage" in row:
            passages.setdefault(row["item"], []).append(row)
    found = [judge(a, passages.get(a["item"], [])) for a in map(json.loads, open(sheet_path, encoding="utf-8"))]
    blank = [f for f in found if f.get("unanswered")]
    done = [f for f in found if not f["open"] and not f.get("unanswered")]
    print(f"questions {len(found)}: unanswered {len(blank)}, open {sum(f['open'] for f in found)}, judged {len(done)}")
    for field in ("bot_missed", "bot_wrong_citation", "valid_alternative", "gold_too_narrow", "gold_too_wide"):
        print(f"  {field}: {sum(len(f[field]) for f in done)} passages in {sum(bool(f[field]) for f in done)} questions")
    print("  failure types:", dict(Counter(f["failure_type"] or "(blank)" for f in done)))
    print("  answers 1-5 saved before opening the bot's answer:", sum(f["saved_before_opening"].lower() in ("да", "yes") for f in done), "of", len(done))
    json.dump(found, open(sheet_path.replace(".jsonl", ".judged.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:3])
