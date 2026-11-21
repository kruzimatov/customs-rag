"""Citations decided by code: attach shown пункты to answer segments by word 3-gram overlap. Offline, no API calls.

  python -m eval.cite_by_code run RUN.jsonl GOLDEN.jsonl [EQUIVALENTS.jsonl] [--t 0.2]   sweep (or one) threshold
  python -m eval.cite_by_code test                                                     offline self-check

Arms on the same saved answers: llm = the model's citations (today); code = every shown пункт with support >= t
(the best one when none passes); filter = the model's citations with support >= t (its best one when none passes).
"""
import re
import sys

from app.db import pool
from eval.models import FinalItem, RunRow, load
from eval.score import _scores, accepted
from eval.stats import estimate, paired

SEGMENT = re.compile(r"(.+?)\[([^\[\]]+)\]", re.S)
STEM = 5  # ponytail: prefix stem for Russian endings; a real stemmer if this misses forms
N = 3


def segments(answer: str) -> list[tuple[str, list[str]]]:
    return [(text.strip(), [c.strip() for c in ids.split(",")]) for text, ids in SEGMENT.findall(answer)]


def grams(text: str, n: int = N) -> set[tuple[str, ...]]:
    words = [w[:STEM] for w in re.findall(r"\w+", text.lower())]
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def support(segment: set, source: set) -> float:
    return len(segment & source) / len(segment) if segment else 0.0


def cite(row: RunRow, texts: dict[str, set], t: float, arm: str) -> list[str]:
    if row.status != "answered" or arm == "llm":
        return row.cited
    out = []
    for text, ids in segments(row.answer):
        seg = grams(text)
        pool_ids = [i for i in (row.retrieved if arm == "code" else ids) if i in texts]
        if not pool_ids:
            out += ids
            continue
        s = {i: support(seg, texts[i]) for i in pool_ids}
        out += [i for i in pool_ids if s[i] >= t] or [max(pool_ids, key=s.get)]
    return list(dict.fromkeys(out))


def source_grams(ids: set[str]) -> dict[str, set]:
    """Path plus full text per пункт; windowed long пункты (id#n) are joined."""
    parts: dict[str, list[str]] = {}
    with pool.connection() as conn:
        for cid, path, text in conn.execute(
            "SELECT split_part(id, '#', 1), path, text FROM chunks WHERE split_part(id, '#', 1) = ANY(%s) ORDER BY id",
            (list(ids),),
        ):
            parts.setdefault(cid, [path]).append(text)
    return {cid: grams(" ".join(p)) for cid, p in parts.items()}


def run(run_path: str, golden: str, equivalents: str | None, ts: list[float]):
    items = {i.id: i for i in load(golden, FinalItem)}
    rows = [r.model_copy(update={"gold": items[r.id].citations}) for r in load(run_path, RunRow) if r.id in items]
    texts = source_grams({i for r in rows for i in r.retrieved + r.cited})
    groups = [items[r.id].group for r in rows]
    valid = accepted(equivalents) if equivalents else {}
    f1 = lambda arm, t, v: [float(_scores(r.model_copy(update={"cited": cite(r, texts, t, arm)}), v and v.get(r.id))[3]) for r in rows]
    for name, v in (("strict", None), ("valid", valid)) if equivalents else (("strict", None),):
        base = f1("llm", 0, v)
        print(f"{name}: llm F1 {estimate(base, groups)}")
        for t in ts:
            for arm in ("code", "filter"):
                print(f"  t={t:<4} {arm:<6} diff vs llm {paired(f1(arm, t, v), base, groups)}")


def selftest():
    a = "Срок пять дней. [x/p-1] Пошлина платится. [x/p-2, x/p-3]"
    assert segments(a) == [("Срок пять дней.", ["x/p-1"]), ("Пошлина платится.", ["x/p-2", "x/p-3"])]
    assert grams("Таможенного органа решение") == grams("таможенный орган решения")
    texts = {"x/p-1": grams("срок подачи пять дней"), "x/p-2": grams("пошлина платится в бюджет"), "x/p-3": grams("иное")}
    row = RunRow(id="q", type="B", expected_status="answered", gold=[], status="answered", cited=["x/p-1", "x/p-2", "x/p-3"],
                 retrieved=list(texts), answer="Срок подачи пять дней. [x/p-1] Пошлина платится в бюджет. [x/p-2, x/p-3]", seconds=0)
    assert cite(row, texts, 0.5, "filter") == ["x/p-1", "x/p-2"]
    assert cite(row, texts, 0.5, "code") == ["x/p-1", "x/p-2"]
    assert cite(row, texts, 0.5, "llm") == row.cited
    print("ok")


if __name__ == "__main__":
    if sys.argv[1] == "test":
        selftest()
    else:
        opt = sys.argv.index("--t") if "--t" in sys.argv else None
        ts = [float(sys.argv[opt + 1])] if opt else [0.05, 0.1, 0.2, 0.3, 0.5]
        args = sys.argv[2:opt] if opt else sys.argv[2:]
        run(args[0], args[1], args[2] if len(args) > 2 else None, ts)
