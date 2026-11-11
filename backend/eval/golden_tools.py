"""Tools for building the golden dataset. No API calls: reads md_files/ and the local Postgres.

  python -m eval.golden_tools show 4587239           every пункт of a document with its citation ID
  python -m eval.golden_tools candidates RAW.jsonl   writes RAW.candidates.md for the judge
  python -m eval.golden_tools check RAW.jsonl        format, IDs, wording overlap, duplicates
  python -m eval.golden_tools review RAW JUDGED      writes review/<batch>.md for the human check
  python -m eval.golden_tools test                   self-check
"""
import json
import re
import sys
from pathlib import Path

from app.db import pool
from app.retrieval import _or_query
from ingest.chunker import chunk_file

CORPUS = Path("md_files")
WHOLE_DOC_MAX = 60  # larger documents: only the пункты around each seed
NEAR = 5
KEYWORD_TOP = 8
HIT_MAX = 800
OVERLAP_MAX = 0.6
SIMILAR_MIN = 0.8
STATUS = {**dict.fromkeys("ABCDEH", "answered"), "F": "not_found", "G": "clarification_needed"}
FIELDS = ("id", "type", "persona", "noise", "turns", "expected_status", "reference_answer", "citations", "seed")

KEYWORD = """
SELECT id, path, text FROM chunks, to_tsquery('russian', %s) q
WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q, 1) DESC LIMIT %s
"""


def _load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def _citation(chunk_id):
    return chunk_id.split("#")[0]  # pieces of one long пункт share one citation


def document(lex_id):
    """Citable пункты of one document in reading order: [(citation, path, text, inferred)]."""
    lex_id = lex_id.removeprefix("lex-")
    with pool.connection() as conn:
        row = conn.execute("SELECT file FROM documents WHERE lex_id = %s", (lex_id,)).fetchone()
    if not row:
        sys.exit(f"unknown document {lex_id}")
    merged = {}
    for c in chunk_file(CORPUS / row[0])[1]:
        cid = _citation(c["id"])
        if cid in merged:
            merged[cid][1] += "\n" + c["text"]
        else:
            merged[cid] = [c["path"], c["text"], c["inferred"]]
    return [(cid, *rest) for cid, rest in merged.items()]


def show(lex_id):
    for cid, path, text, inferred in document(lex_id):
        print(f"## {cid}{' [inferred]' if inferred else ''}\n{path}\n{text}\n")


def _cut(text):
    return text if len(text) <= HIT_MAX else text[:HIT_MAX] + " [...]"


def _block(cid, path, text):
    return f"## {cid}\n{path[-150:]}\n{text}\n\n"


def candidates(raw):
    """Seed-document пункты once, in full, at the top; then per item its keyword hits, cut."""
    docs, shared, items = {}, {}, []
    for it in _load(raw):
        own = []
        for lex in sorted({s.split("/")[0] for s in it["seed"]}):
            pts = docs.setdefault(lex, document(lex))
            ids = [p[0] for p in pts]
            keep = range(len(pts)) if len(pts) <= WHOLE_DOC_MAX else sorted(
                {j for s in it["seed"] if s in ids
                 for j in range(max(0, ids.index(s) - NEAR), min(len(pts), ids.index(s) + NEAR + 1))})
            for j in keep:
                shared[pts[j][0]] = pts[j][1:3]
                own.append(pts[j][0])
        hits = {}
        with pool.connection() as conn:
            for text in (" ".join(it["turns"]), it["reference_answer"]):
                for cid, path, t in conn.execute(KEYWORD, (_or_query(text), KEYWORD_TOP)):
                    if _citation(cid) not in own:
                        hits.setdefault(_citation(cid), (path, _cut(t)))
        items.append(f"# {it['id']}\n\nSeed-document пункты (text at the top): {', '.join(own) or 'none'}\n\n"
                     + "".join(_block(cid, *v) for cid, v in hits.items()))
    dest = Path(raw).with_suffix(".candidates.md")
    dest.write_text("# Seed documents\n\n" + "".join(_block(cid, *v) for cid, v in shared.items()) + "".join(items),
                    encoding="utf-8")
    print(f"{dest}: {len(items)} items, {len(shared)} seed-document пункты, "
          f"{sum(i.count(chr(10) + '## ') for i in items)} keyword hits")


def _words(text):
    # ponytail: 5-letter prefix as a crude Russian stem; swap for a real stemmer if overlap misfires
    return {w[:5] for w in re.findall(r"\w+", text.lower()) if len(w) > 3}


def overlap(question, source):
    q = _words(question)
    return len(q & _words(source)) / len(q) if q else 0.0


def similar(a, b):
    a, b = _words(a), _words(b)
    return bool(a | b) and len(a & b) / len(a | b) >= SIMILAR_MIN


def check(raw):
    items = _load(raw)
    others = [" ".join(it["turns"]) for f in Path(raw).parent.glob("*.jsonl")
              if f != Path(raw) for it in _load(f)]
    ids = {c for it in items for c in it.get("citations", []) + it.get("seed", [])}
    with pool.connection() as conn:
        texts = {}
        for cid, text in conn.execute("SELECT id, text FROM chunks WHERE split_part(id, '#', 1) = ANY(%s)", (list(ids),)):
            texts[_citation(cid)] = texts.get(_citation(cid), "") + " " + text
    bad, done = 0, []
    for it in items:
        missing = [f for f in FIELDS if f not in it]
        if missing:
            print(f"{it.get('id')}  missing {', '.join(missing)}")
            bad += 1
            continue
        t, q = it["type"], " ".join(it["turns"])
        errs = [f"unknown ID {c}" for c in it["citations"] + it["seed"] if c not in texts]
        if t not in STATUS:
            errs.append(f"type {t}")
        elif it["expected_status"] != STATUS[t]:
            errs.append("status does not match type")
        if t in ("F", "G") and it["citations"]:
            errs.append("F/G must have no citations")
        if t in STATUS and t not in ("F", "G") and not it["citations"]:
            errs.append("no citations")
        if (t == "H") != (len(it["turns"]) == 2):
            errs.append("turns: H needs 2, others 1")
        ov = overlap(q, " ".join(texts.get(s, "") for s in it["seed"]))
        if ov > OVERLAP_MAX:
            errs.append(f"copies the law ({ov:.0%})")
        if any(similar(q, o) for o in done + others):
            errs.append("near-duplicate question")
        done.append(q)
        bad += bool(errs)
        print(f"{it['id']}  {t}  overlap {ov:.0%}  {'; '.join(errs) or 'ok'}")
    print(f"{len(items)} items, {bad} with problems")
    return bad


def review(raw, judged):
    """Markdown sheet for the human check: item, judge verdict, cited text."""
    verdicts = {v["id"]: v for v in _load(judged)}
    items = _load(raw)
    ids = {c for v in verdicts.values() for c in v["citations"]}
    with pool.connection() as conn:
        texts = {}
        for cid, text in conn.execute("SELECT id, text FROM chunks WHERE split_part(id, '#', 1) = ANY(%s)", (list(ids),)):
            texts[_citation(cid)] = texts.get(_citation(cid), "") + text
    out = [f"# Review {Path(raw).stem}\n\nUnder each item write `agree` or `disagree: <why>`.\n"]
    for it in items:
        v = verdicts.get(it["id"], {"verdict": "missing", "failed": [], "reason": "", "citations": [], "added": [], "removed": []})
        turns = "\n".join(f"> {t}" for t in it["turns"])
        changes = "".join(f" +{c}" for c in v["added"]) + "".join(f" -{c}" for c in v["removed"])
        cited = "".join(f"\n**{c}**\n\n{texts.get(c, '(not found)')[:1500]}\n" for c in v["citations"])
        out.append(f"\n---\n\n## {it['id']}  type {it['type']}  {it['persona']}  {', '.join(it['noise'])}\n\n{turns}\n\n"
                   f"Expected: `{it['expected_status']}`. Answer: {it['reference_answer']}\n\n"
                   f"Judge: **{v['verdict']}** {', '.join(v['failed'])} {v['reason']}"
                   f"{'  Citation changes:' + changes if changes else ''}\n{cited}\nYour mark: \n")
    dest = Path(raw).parent.parent / "review" / f"{Path(raw).stem}.md"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text("".join(out), encoding="utf-8")
    print(dest)


def selftest():
    assert overlap("груз из Казахстана", "Груз из Казахстана перевозится") == 1.0
    assert overlap("сколько стоит штраф", "транзитная перевозка") == 0.0
    assert similar("Как оформить транзит фуры?", "как оформить транзит фуры")
    assert not similar("Как оформить транзит фуры?", "Какой штраф за просрочку декларации?")
    assert document("4587239")[1][0] == "lex-4587239/main/p-1"
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    if cmd == "show":
        show(*args)
    elif cmd == "candidates":
        candidates(*args)
    elif cmd == "check":
        sys.exit(1 if check(*args) else 0)
    elif cmd == "review":
        review(*args)
    elif cmd == "test":
        selftest()
    else:
        print(__doc__)
