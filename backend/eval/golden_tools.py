"""Tools for building the golden dataset. No API calls: reads md_files/ and the local Postgres.

  python -m eval.golden_tools show 4587239           every пункт of a document with its citation ID
  python -m eval.golden_tools search WORDS...        top keyword hits over the whole corpus
  python -m eval.golden_tools candidates RAW.jsonl   writes RAW.candidates.md for the judge
  python -m eval.golden_tools check RAW.jsonl        model validation, IDs, wording overlap, duplicates
  python -m eval.golden_tools review RAW JUDGED      writes review/<batch>.html for the human check
  python -m eval.golden_tools finalize RAW JUDGED REVIEWED   applies reviewer decisions, writes final/<batch>.jsonl
  python -m eval.golden_tools plan OUT.jsonl A=61 B=41 ...   seed пункт and type per item, documents weighted by sqrt(size)
  python -m eval.golden_tools split [--reshuffle]    final/ into dev / val / test; once test exists, new items go to dev only
  python -m eval.golden_tools test                   self-check
"""
import hashlib
import html
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from pydantic import ValidationError

from app.db import pool
from app.retrieval import _or_query
from eval.models import (TYPE_NAMES, FinalItem, Item, PlanLine, Provenance, Punkt, Review, RunRow, Verdict, dump,
                         golden_dir, load)
from ingest.chunker import chunk_file

CORPUS = Path("md_files")
REVIEW_PAGE = Path(__file__).with_name("review_page.html")
WHOLE_DOC_MAX = 60  # larger documents: only the пункты around each seed
NEAR = 5
KEYWORD_TOP = 8
SEARCH_TOP = 10
HIT_MAX = 800
SNIPPET_MAX = 300
PATH_TAIL = 150
OVERLAP_MAX = 0.6
SIMILAR_MIN = 0.8
DOCS_PER_BATCH = 12
REUSE_MIN = 40  # free пункты a seeded document needs to be planned again
PLAN_SEED = 3
GOLDEN = Path(__file__).with_name("golden")
USED = GOLDEN / "experiment-used.txt"  # item IDs used to choose or tune the system
SPLIT_SIZES = {"test": 114, "val": 69}  # the rest is dev
SPLIT_SEED = 7

KEYWORD = """
SELECT id, path, text FROM chunks, {fn}('russian', %s) q
WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q, 1) DESC LIMIT %s
"""
TEXTS = "SELECT id, text FROM chunks WHERE split_part(id, '#', 1) = ANY(%s)"


def _citation(chunk_id):
    return chunk_id.split("#")[0]  # pieces of one long пункт share one citation


def _lex(citation):
    return citation.split("/")[0]


def document(lex_id) -> list[Punkt]:
    """Citable пункты of one document in reading order."""
    with pool.connection() as conn:
        row = conn.execute("SELECT file FROM documents WHERE lex_id = %s", (lex_id.removeprefix("lex-"),)).fetchone()
    if not row:
        sys.exit(f"unknown document {lex_id}")
    merged: dict[str, Punkt] = {}
    for chunk in chunk_file(CORPUS / row[0])[1]:
        cid = _citation(chunk["id"])
        if cid in merged:
            merged[cid].text += "\n" + chunk["text"]
        else:
            merged[cid] = Punkt(id=cid, path=chunk["path"], text=chunk["text"], inferred=chunk["inferred"])
    return list(merged.values())


def show(lex_id):
    lex_id = lex_id.removeprefix("lex-")
    with pool.connection() as conn:
        title, form, status, date, by = conn.execute(
            "SELECT title, form, status, entry_into_force, adopted_by FROM documents WHERE lex_id = %s",
            (lex_id,)).fetchone()
    print(f"# lex-{lex_id}: {title}\nform: {form}; status: {status}; in force from: {date}; adopted by: {by}\n")
    for p in document(lex_id):
        print(f"## {p.id}{' [inferred]' if p.inferred else ''}\n{p.path}\n{p.text}\n")


def keyword(conn, text, k):
    """All-words hits first, then any-word hits. Any-word ranking alone lets long tables bury short exact пункты."""
    hits = {}
    for fn, query in (("plainto_tsquery", text), ("to_tsquery", _or_query(text))):
        for cid, path, body in conn.execute(KEYWORD.format(fn=fn), (query, k)):
            hits.setdefault(_citation(cid), (path, body))
    return list(hits.items())[:k]


def search(*words):
    with pool.connection() as conn:
        for cid, (path, text) in keyword(conn, " ".join(words), SEARCH_TOP):
            print(f"## {cid}\n{path[-PATH_TAIL:]}\n{text[:SNIPPET_MAX]}\n")


def _texts(conn, ids):
    pieces = {}
    for cid, text in conn.execute(TEXTS, (list(ids),)):
        pieces.setdefault(_citation(cid), []).append(text)
    return {cid: " ".join(parts) for cid, parts in pieces.items()}


def _block(cid, path, text):
    return f"## {cid}\n{path[-PATH_TAIL:]}\n{text}\n\n"


def _cut(text):
    return text if len(text) <= HIT_MAX else text[:HIT_MAX] + " [...]"


def _seed_window(points, seeds):
    """The whole document if small, else the пункты around each seed."""
    if len(points) <= WHOLE_DOC_MAX:
        return points
    ids = [p.id for p in points]
    keep = {j for s in seeds if s in ids for j in range(ids.index(s) - NEAR, ids.index(s) + NEAR + 1)}
    return [points[j] for j in sorted(keep) if 0 <= j < len(points)]


def _hits(item, exclude):
    hits = {}
    with pool.connection() as conn:
        for text in (" ".join(item.turns), item.reference_answer):
            for cid, (path, body) in keyword(conn, text, KEYWORD_TOP):
                if cid not in exclude:
                    hits.setdefault(cid, (path, _cut(body)))
    return hits


def candidates(raw):
    """Seed-document пункты once, in full, at the top; then per item its keyword hits, cut."""
    docs, shared, sections, hit_count = {}, {}, [], 0
    for item in load(raw, Item):
        own = []
        for lex in sorted({_lex(s) for s in item.seed}):
            for p in _seed_window(docs.setdefault(lex, document(lex)), item.seed):
                shared[p.id] = p
                own.append(p.id)
        hits = _hits(item, set(own))
        hit_count += len(hits)
        sections.append(f"# {item.id}\n\nSeed-document пункты (text at the top): {', '.join(own) or 'none'}\n\n"
                        + "".join(_block(cid, *v) for cid, v in hits.items()))
    dest = Path(raw).with_suffix(".candidates.md")
    top = "".join(_block(p.id, p.path, p.text) for p in shared.values())
    dest.write_text("# Seed documents\n\n" + top + "".join(sections), encoding="utf-8")
    print(f"{dest}: {len(sections)} items, {len(shared)} seed-document пункты, {hit_count} keyword hits")


def _words(text):
    # ponytail: 5-letter prefix as a crude Russian stem; swap for a real stemmer if overlap misfires
    return {w[:5] for w in re.findall(r"\w+", text.lower()) if len(w) > 3}


def overlap(question, source):
    words = _words(question)
    return len(words & _words(source)) / len(words) if words else 0.0


def similar(a, b):
    a, b = _words(a), _words(b)
    return bool(a | b) and len(a & b) / len(a | b) >= SIMILAR_MIN


def _validate_lines(raw):
    """Items that pass the model, and the count of lines that do not (printed)."""
    items, bad = [], 0
    for n, line in enumerate(open(raw, encoding="utf-8"), 1):
        if not line.strip():
            continue
        try:
            items.append(Item.model_validate_json(line))
        except ValidationError as err:
            bad += 1
            print(f"line {n}  " + "; ".join(f"{'.'.join(map(str, e['loc'])) or 'item'}: {e['msg']}" for e in err.errors()))
    return items, bad


def check(raw):
    """Model validation per line, then IDs, wording overlap with the seed, near-duplicates."""
    items, bad = _validate_lines(raw)
    others = [" ".join(i.turns) for f in Path(raw).parent.glob("*.jsonl") if f != Path(raw) for i in load(f, Item)]
    with pool.connection() as conn:
        texts = _texts(conn, {c for i in items for c in i.citations + i.seed})
    seen = []
    for item in items:
        question = " ".join(item.turns)
        problems = [f"unknown ID {c}" for c in item.citations + item.seed if c not in texts]
        copied = overlap(question, " ".join(texts.get(s, "") for s in item.seed))
        if copied > OVERLAP_MAX:
            problems.append(f"copies the law ({copied:.0%})")
        if any(similar(question, other) for other in seen + others):
            problems.append("near-duplicate question")
        seen.append(question)
        bad += bool(problems)
        print(f"{item.id}  {item.type}  overlap {copied:.0%}  {'; '.join(problems) or 'ok'}")
    print(f"{len(items)} items, {bad} with problems")
    return bad


def _card(item, verdict, texts):
    e = html.escape
    head = (f'<section class="item" id="{e(item.id)}"><div class="meta">{e(item.id)} · type {item.type} '
            f'({TYPE_NAMES[item.type]}) · {item.persona} {", ".join(item.noise)}</div>'
            + "".join(f'<div class="q">{e(t)}</div>' for t in item.turns)
            + f'<p><b>Expected:</b> {item.expected_status}<br><b>Answer:</b> {e(item.reference_answer)}</p>')
    if verdict:
        changes = " ".join([f"+{c}" for c in verdict.added] + [f"-{c}" for c in verdict.removed])
        judge = (f'<p><b>Judge:</b> <span class="{verdict.verdict}">{verdict.verdict}</span> '
                 f'{", ".join(verdict.failed)} {e(verdict.reason)}'
                 f'{"<br><b>Citation changes:</b> " + e(changes) if changes else ""}</p>'
                 + "".join(f'<details><summary>{e(c)}</summary><pre>{e(texts.get(c, "(not found)"))}</pre></details>'
                           for c in verdict.citations))
    else:
        judge = "<p><b>Judge:</b> missing</p>"
    return (head + judge + '<button data-m="agree">Agree</button> <button data-m="disagree">Disagree</button>'
            '<input placeholder="Why (optional)" aria-label="Note"></section>')


def review(raw, judged):
    """HTML sheet for the human check: item, judge verdict, cited text, agree/disagree buttons."""
    verdicts = {v.id: v for v in load(judged, Verdict)}
    items = load(raw, Item)
    with pool.connection() as conn:
        texts = _texts(conn, {c for v in verdicts.values() for c in v.citations})
    page = REVIEW_PAGE.read_text(encoding="utf-8")
    for key, value in (("{batch}", html.escape(Path(raw).stem)), ("{n}", str(len(items))),
                       ("{items}", "\n".join(_card(i, verdicts.get(i.id), texts) for i in items))):
        page = page.replace(key, value)
    dest = golden_dir(raw) / "review" / f"{Path(raw).stem}.html"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(page, encoding="utf-8")
    print(dest)


def _final(item, verdict, decision):
    fixed = Item.model_validate({**item.model_dump(), "citations": verdict.citations,
                                 **decision.changes.model_dump(exclude_none=True)})
    return FinalItem(**fixed.model_dump(),
                     group="+".join(sorted({_lex(c) for c in fixed.citations or fixed.seed})),
                     provenance=Provenance(judge=verdict.verdict, judge_failed=verdict.failed,
                                           reviewer=decision.decision, reviewer_reason=decision.reason))


def finalize(raw, judged, reviewed):
    """Apply the reviewer's decisions; write final/<batch>.jsonl; print judge-reviewer agreement."""
    verdicts = {v.id: v for v in load(judged, Verdict)}
    decisions = {r.id: r for r in load(reviewed, Review)}
    items = load(raw, Item)
    out = [_final(i, verdicts[i.id], decisions[i.id]) for i in items if decisions[i.id].decision != "drop"]
    cited = {c for i in out for c in i.citations}
    with pool.connection() as conn:
        unknown = cited - set(_texts(conn, cited))
    if unknown:
        sys.exit(f"unknown citation IDs, nothing written: {sorted(unknown)}")
    dest = golden_dir(raw) / "final" / Path(raw).name
    dest.parent.mkdir(exist_ok=True)
    dump(dest, out)
    count = {k: sum(r.decision == k for r in decisions.values()) for k in ("keep", "fix", "drop")}
    agree = sum(r.judge_agrees for r in decisions.values())
    print(f"{dest}: kept {count['keep']}, fixed {count['fix']}, dropped {count['drop']}; "
          f"judge agreement {agree}/{len(decisions)} = {agree / len(decisions):.0%}")


def _ended(golden):
    """Documents in the first column of the 'Ended or replaced' table of known_issues.md."""
    issues = (golden / "prompts" / "known_issues.md").read_text(encoding="utf-8")
    table = issues.split("## Ended")[1].split("## Conflicts")[0]
    return set(re.findall(r"lex-\d+", "".join(re.findall(r"^\| ([^|]*)\|", table, re.M))))


def _open_documents(golden, reuse=False):
    """Not repealed, not ended: {lex_id: citable пункт IDs}.
    Default: documents not seeded yet. reuse: seeded documents, only пункты no item seeds or cites, REUSE_MIN or more."""
    items = [i for f in golden.glob("raw/*.jsonl") for i in load(f, Item)]
    used = {_lex(s) for i in items for s in i.seed}
    taken = {c for i in items for c in i.seed + i.citations}
    taken |= {c for f in golden.glob("final/*.jsonl") for i in load(f, FinalItem) for c in i.citations}
    with pool.connection() as conn:
        ids = {f"lex-{r[0]}" for r in conn.execute("SELECT lex_id FROM documents WHERE status <> 'repealed'")}
    pick = (ids & used) if reuse else (ids - used)
    docs = {d: [p.id for p in document(d) if not p.inferred and p.id not in taken] for d in sorted(pick - _ended(golden))}
    return {d: points for d, points in docs.items() if len(points) >= (REUSE_MIN if reuse else 1)}


def _seed_counts(docs, total):
    """Seeds per document in proportion to sqrt(пункт count), rounded by largest remainder."""
    weight = {d: math.sqrt(len(points)) for d, points in docs.items()}
    share = {d: total * w / sum(weight.values()) for d, w in weight.items()}
    count = {d: int(s) for d, s in share.items()}
    for d in sorted(share, key=lambda d: share[d] - count[d], reverse=True)[:total - sum(count.values())]:
        count[d] += 1
    return count


def _assign_types(seeds, types, docs):
    """Shuffle types over seeds; B and E only on documents with several пункты."""
    multi = [i for i, (d, _) in enumerate(seeds) if len(docs[d]) > 1]
    for i, (d, _) in enumerate(seeds):
        if types[i] in "BE" and len(docs[d]) == 1:
            j = next(j for j in multi if types[j] not in "BE")
            types[i], types[j] = types[j], types[i]
    return types


def plan(out, *quotas):
    """Spread new seeds over open documents; one plan line per item, DOCS_PER_BATCH documents per batch.
    --reuse: unused пункты of seeded large documents."""
    reuse = "--reuse" in quotas
    quotas = [q for q in quotas if q != "--reuse"]
    docs = _open_documents(golden_dir(out), reuse)
    types = [t for q in quotas for t in q.split("=")[0] * int(q.split("=")[1])]
    rng = random.Random(PLAN_SEED)
    count = _seed_counts(docs, len(types))
    seeds = [(d, s) for d in docs for s in rng.sample(docs[d], min(count[d], len(docs[d])))]
    rng.shuffle(types)
    types = _assign_types(seeds, types, docs)
    seeded = list(dict.fromkeys(d for d, _ in seeds))
    rows = [PlanLine(batch=1 + seeded.index(d) // DOCS_PER_BATCH, lex_id=d, seed=s, type=types[i])
            for i, (d, s) in enumerate(seeds)]
    dump(out, rows)
    print(f"{out}: {len(rows)} items, {len(seeded)} documents, {rows[-1].batch if rows else 0} batches")


def _split(items, used, sizes, seed=SPLIT_SEED):
    """{split: items}. Whole groups go to one side; a group with a used item goes to dev.
    Other groups, larger first, go to the side with room whose type shares they help most; the rest to dev."""
    groups = {}
    for i in items:
        groups.setdefault(i.group, []).append(i)
    dirty = {i.group for i in items if i.id in used}
    share = Counter(i.type for i in items)
    want = {s: {t: n * c / len(items) for t, c in share.items()} for s, n in sizes.items()}
    out = {s: [] for s in [*sizes, "dev"]}
    free = sorted(set(groups) - dirty)
    random.Random(seed).shuffle(free)
    for g in sorted(dirty) + sorted(free, key=lambda g: -len(groups[g])):
        room = [s for s in sizes if len(out[s]) + len(groups[g]) <= sizes[s]] if g not in dirty else []
        gain = lambda s: sum(want[s][i.type] - sum(x.type == i.type for x in out[s]) for i in groups[g])
        out[max(room, key=gain) if room else "dev"] += groups[g]
    return out


def _add_new(parts, items):
    """Frozen split: final items not yet in any split go to dev; val and test never change."""
    known = {i.id for rows in parts.values() for i in rows}
    return {**parts, "dev": parts["dev"] + [i for i in items if i.id not in known]}


def split(*flags):
    """Writes golden/{dev,val,test}.jsonl from final/, prints counts per type and the test file hash.
    Once test.jsonl exists only dev is extended; --reshuffle re-splits everything."""
    items = [i for f in sorted(GOLDEN.glob("final/*.jsonl")) for i in load(f, FinalItem)]
    test, sha = GOLDEN / "test.jsonl", GOLDEN / "test.sha256"
    if test.exists() and "--reshuffle" not in flags:
        if hashlib.sha256(test.read_bytes()).hexdigest() != (sha.read_text().strip() if sha.exists() else None):
            sys.exit(f"{test} does not match {sha}: restore it, or run split --reshuffle on purpose")
        parts = _add_new({s: load(GOLDEN / f"{s}.jsonl", FinalItem) for s in [*SPLIT_SIZES, "dev"]}, items)
        dump(GOLDEN / "dev.jsonl", parts["dev"])
    else:
        used = {line.strip() for line in open(USED, encoding="utf-8") if line.strip() and not line.startswith("#")}
        used |= {r.id for f in Path("eval").glob("score-*.jsonl") for r in load(f, RunRow)}
        parts = _split(items, used, SPLIT_SIZES)
        for name, rows in parts.items():
            dump(GOLDEN / f"{name}.jsonl", rows)
        sha.write_text(hashlib.sha256(test.read_bytes()).hexdigest() + "\n")
    for name, rows in parts.items():
        print(f"{name:5} {len(rows):4}  " + "  ".join(f"{t} {n}" for t, n in sorted(Counter(i.type for i in rows).items())))
    print("test sha256", sha.read_text().strip())


def selftest():
    assert overlap("груз из Казахстана", "Груз из Казахстана перевозится") == 1.0
    assert overlap("сколько стоит штраф", "транзитная перевозка") == 0.0
    assert similar("Как оформить транзит фуры?", "как оформить транзит фуры")
    assert not similar("Как оформить транзит фуры?", "Какой штраф за просрочку декларации?")
    assert document("4587239")[1].id == "lex-4587239/main/p-1"
    assert _seed_counts({"a": [1] * 100, "b": [1] * 25, "c": [1]}, 16) == {"a": 10, "b": 5, "c": 1}
    toy = [SimpleNamespace(id=f"x{n}", group=g, type=t) for n, (g, t) in enumerate("aA aB bA cA cA dB eA fB".split())]
    parts = {s: {i.id for i in rows} for s, rows in _split(toy, {"x0"}, {"test": 3, "val": 2}).items()}
    assert {"x0", "x1"} <= parts["dev"] and len(parts["test"]) <= 3 and len(parts["val"]) <= 2
    assert any({"x3", "x4"} <= ids for ids in parts.values())  # group c stays whole
    frozen = _add_new({"test": toy[:1], "val": [], "dev": toy[1:2]}, toy[:3])
    assert [i.id for i in frozen["dev"]] == ["x1", "x2"] and frozen["test"] == toy[:1]
    print("ok")


COMMANDS = {"show": show, "search": search, "candidates": candidates, "check": lambda raw: sys.exit(1 if check(raw) else 0),
            "review": review, "finalize": finalize, "plan": plan, "split": split, "test": selftest}

if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    COMMANDS[cmd](*args) if cmd in COMMANDS else print(__doc__)
