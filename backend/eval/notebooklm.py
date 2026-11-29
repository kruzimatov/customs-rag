"""NotebookLM outside baseline: upload files, a question sheet, and scoring by hand-pasted answers.

NotebookLM has no API, so the person asks the questions in the NotebookLM web app and pastes each answer into the sheet.
A different model family answering from the same documents: where it and our system both disagree with gold,
the gold item is the first to audit.

  python -m eval.notebooklm sources OUT_DIR [--max-words N]        upload files, each пункт prefixed with its ID
  python -m eval.notebooklm sheet GOLDEN.jsonl OUT.csv [--n 70]      stratified question sheet (CSV and .xlsx)
  python -m eval.notebooklm score SHEET GOLDEN.jsonl IDS.txt --system NAME=RUN.jsonl ...
                                                                     offline: status accuracy and citation F1 side by side
  python -m eval.notebooklm test                                     offline self-check

No API calls. sources and sheet need only the standard library; score uses eval.score's own F1 rule.
"""
import csv
import json
import random
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree

from ingest.chunker import chunk_file

MAX_WORDS = 200_000  # NotebookLM allows 500,000 words per source; stay well under
SHEET_N = 70
MIN_PER_TYPE = 5  # small types (G, H) still get enough items to read
SEED = 24

INSTRUCTION = """Отвечай только по загруженным источникам, не используй собственные знания.
В источниках каждый пункт начинается с идентификатора в квадратных скобках, например [lex-1234567/main/st-5/p-2].

Формат ответа:
1) Первая строка: СТАТУС: ОТВЕТ, или СТАТУС: НЕ НАЙДЕНО, или СТАТУС: УТОЧНЕНИЕ.
2) Затем ответ. После каждого предложения в квадратных скобках укажи идентификаторы пунктов, на которых оно основано, точно так, как они написаны в источнике.

Если в источниках нет ответа на вопрос, напиши СТАТУС: НЕ НАЙДЕНО и не ссылайся на пункты.
Если вопрос неоднозначен и ответ зависит от обстоятельств, которые не указаны, напиши СТАТУС: УТОЧНЕНИЕ и задай один уточняющий вопрос."""
FOLLOW_UP = "(Те же правила: строка СТАТУС и идентификаторы пунктов после каждого предложения.)"

COLUMNS = ["no", "id", "type", "prompt_1", "prompt_2", "answer", "status_override", "notes"]
STATUS_WORDS = {"ОТВЕТ": "answered", "НЕ НАЙДЕНО": "not_found", "УТОЧНЕНИЕ": "clarification_needed"}
STATUS_LINE = re.compile(r"СТАТУС\s*[:：]?\s*\**\s*(ОТВЕТ|НЕ\s+НАЙДЕНО|УТОЧНЕНИЕ)", re.I)
CITED_ID = re.compile(r"lex--?\d+(?:/[^\s\[\]【】,;()<>\"'«»]+)+")


# ---------- sources ----------

def _blocks(chunks):
    """Merge long-пункт pieces (id#1, id#2...) back into one block under the citable ID."""
    out = []
    for c in chunks:
        cid, piece = (c["id"].split("#") + [""])[:2]
        text = c["text"]
        if piece and out and out[-1][0] == cid:
            out[-1][2].append(text.split("\n", 1)[1] if "\n" in text else "")  # a piece repeats the first line
        else:
            out.append((cid, c["path"], [text]))
    return [(cid, path, "\n".join(t for t in texts if t)) for cid, path, texts in out]


def doc_text(doc, chunks) -> str:
    """One document: a header, then every пункт as [ID] + text, with a context line when the place changes."""
    lines = [f"######## ДОКУМЕНТ lex-{doc['lex_id']}: {doc['title']}",
             f"Статус: {doc['status']}; вступил в силу: {doc['entry_into_force'] or '?'}; источник: {doc['source_url']}", ""]
    last = None
    for cid, path, text in _blocks(chunks):
        labels = path.split(" > ")[1:]  # the first label is the document title, already in the header
        if labels and labels[-1].startswith("п. "):
            labels = labels[:-1]
        if labels != last:
            if labels:
                lines.append("== " + " > ".join(labels))
            last = labels
        lines += [f"[{cid}]", text, ""]
    return "\n".join(lines) + "\n"


def sources(out_dir, folder="md_files", max_words=MAX_WORDS):
    """Pack whole documents into as few files as fit max_words each; also write every citable ID to ids.txt."""
    out, ids, files, cur, words = Path(out_dir), [], [], [], 0
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(Path(folder).glob("*.md")):
        doc, chunks = chunk_file(f)
        text = doc_text(doc, chunks)
        ids += [cid for cid, _, _ in _blocks(chunks)]
        n = len(text.split())
        if cur and words + n > max_words:
            files.append(cur)
            cur, words = [], 0
        cur.append(text)
        words += n
    files.append(cur)
    head = ("Нормативные документы Республики Узбекистан (lex.uz). Каждый пункт начинается с идентификатора "
            "в квадратных скобках, например [lex-1234567/main/st-5/p-2]. Ссылайтесь на пункты по этим идентификаторам.\n\n")
    for k, texts in enumerate(files, 1):
        (out / f"sources-{k:02d}.txt").write_text(head + "\n".join(texts), encoding="utf-8")
    (out / "ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    (out / "instruction.txt").write_text(INSTRUCTION + "\n", encoding="utf-8")
    sizes = [len("\n".join(t).split()) for t in files]
    print(f"{len(files)} files, words per file max {max(sizes)}, total {sum(sizes)}, citable ids {len(ids)}")


# ---------- sheet ----------

def quotas(counts: dict[str, int], n: int) -> dict[str, int]:
    """Proportional to type size, at least MIN_PER_TYPE (or all of a smaller type), summing to n."""
    total = sum(counts.values())
    q = {t: min(c, max(MIN_PER_TYPE, round(c * n / total))) for t, c in counts.items()}
    while sum(q.values()) > n:
        t = max((t for t in q if q[t] > MIN_PER_TYPE), key=lambda t: q[t])
        q[t] -= 1
    while sum(q.values()) < n:
        t = max((t for t in q if q[t] < counts[t]), key=lambda t: counts[t] - q[t])
        q[t] += 1
    return q


def sheet(golden, out_csv, n=SHEET_N, seed=SEED):
    items = [json.loads(line) for line in open(golden, encoding="utf-8") if line.strip()]
    by_type = defaultdict(list)
    for item in items:
        by_type[item["type"]].append(item)
    rng, chosen = random.Random(seed), []
    for t, k in sorted(quotas({t: len(v) for t, v in by_type.items()}, n).items()):
        chosen += rng.sample(sorted(by_type[t], key=lambda i: i["id"]), k)
    rng.shuffle(chosen)  # types mixed, so fatigue late in the session does not land on one type
    rows = []
    for no, item in enumerate(chosen, 1):
        turns = item["turns"]
        rows.append({"no": no, "id": item["id"], "type": item["type"],
                     "prompt_1": f"{INSTRUCTION}\n\nВопрос: {turns[0]}",
                     "prompt_2": f"{turns[1]}\n\n{FOLLOW_UP}" if len(turns) > 1 else "",
                     "answer": "", "status_override": "", "notes": ""})
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    _xlsx(rows, Path(out_csv).with_suffix(".xlsx"))
    print(f"{len(rows)} questions: {dict(sorted(Counter(r['type'] for r in rows).items()))}  -> {out_csv}")


def _xlsx(rows, path):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
    except ImportError:
        print("openpyxl not installed: CSV only")
        return
    wb = Workbook()
    ws = wb.active
    ws.title = "questions"
    ws.append(COLUMNS)
    for r in rows:
        ws.append([r[c] for c in COLUMNS])
    for col, width in zip("ABCDEFGH", [5, 10, 6, 60, 40, 70, 16, 30]):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "D2"
    wb.save(path)


# ---------- score ----------

def parse(answer: str, override: str = "") -> tuple[str, list[str], bool]:
    """(status, cited ids, status was guessed). An override cell wins; else the СТАТУС line; else a guess."""
    text = answer.replace("\\", "")
    cited = list(dict.fromkeys(m.rstrip(".:").split("#")[0] for m in CITED_ID.findall(text)))
    if override.strip():
        return override.strip(), cited, False
    m = STATUS_LINE.search(text)
    if m:
        return STATUS_WORDS[re.sub(r"\s+", " ", m.group(1).upper())], cited, False
    low = text.lower()
    if not cited and ("не найден" in low or "нет информации" in low or "не содерж" in low):
        return "not_found", cited, True
    if not cited and text.rstrip().endswith("?"):
        return "clarification_needed", cited, True
    return "answered", cited, True


def _read_sheet(path) -> list[dict]:
    if str(path).endswith(".xlsx"):
        try:
            from openpyxl import load_workbook
        except ImportError:
            return _read_xlsx_stdlib(path)
        ws = load_workbook(path, read_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        return [{k: ("" if v is None else str(v)) for k, v in zip(rows[0], r)} for r in rows[1:]]
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_xlsx_stdlib(path) -> list[dict]:
    """Read the first XLSX sheet without an optional dependency, for hand-filled exports."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as book:
        shared = ["".join(t.text or "" for t in item.iter(ns + "t"))
                  for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml")).findall(ns + "si")]
        root = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in root.findall(".//" + ns + "row"):
        values = {}
        for cell in row.findall(ns + "c"):
            column = re.match(r"[A-Z]+", cell.attrib["r"]).group()
            value = cell.find(ns + "v")
            text = "" if value is None else value.text or ""
            values[column] = shared[int(text)] if cell.attrib.get("t") == "s" and text else text
        rows.append(values)
    columns = [rows[0].get(chr(code), "") for code in range(ord("A"), ord("I"))]
    return [{key: row.get(chr(ord("A") + i), "") for i, key in enumerate(columns)} for row in rows[1:]]


def score(sheet_path, golden, ids_path, systems: list[str], out_dir=None):
    from eval.models import FinalItem, RunRow, load
    from eval.score import _scores
    from eval.stats import estimate, paired

    gold = {i.id: i for i in load(golden, FinalItem)}
    known = set(Path(ids_path).read_text(encoding="utf-8").split())
    nlm, guessed, invalid = {}, [], Counter()
    for r in _read_sheet(sheet_path):
        if not r.get("answer", "").strip():
            continue
        item = gold[r["id"]]
        status, cited, guess = parse(r["answer"], r.get("status_override", ""))
        guessed += [r["id"]] if guess else []
        invalid[r["id"]] = sum(c not in known for c in cited)
        nlm[r["id"]] = RunRow(id=item.id, type=item.type, expected_status=item.expected_status, gold=item.citations,
                              status=status, cited=cited, retrieved=[], answer=r["answer"], seconds=0)
    runs = {"NotebookLM": nlm}
    for spec in systems:
        name, path = spec.split("=", 1)
        rows = {row.id: row for row in load(path, RunRow)}
        runs[name] = {i: rows[i].model_copy(update={"gold": gold[i].citations}) for i in nlm if i in rows}
    ids = [i for i in nlm if all(i in run for run in runs.values())]
    if not ids:
        sys.exit("no answered rows in the sheet")
    s = {name: {i: _scores(run[i]) for i in ids} for name, run in runs.items()}
    _table(ids, gold, s)
    groups = [gold[i].group for i in ids]
    for name in list(runs)[1:]:
        for col, label in ((0, "status"), (3, "F1")):
            d = paired([float(s["NotebookLM"][i][col]) for i in ids], [float(s[name][i][col]) for i in ids], groups)
            print(f"NotebookLM - {name} {label}: {d}")
    print(f"answers on {len(ids)} questions; status guessed (no СТАТУС line) {len(guessed)} {guessed[:8]}; "
          f"cited ids not in the documents {sum(invalid.values())} in {sum(1 for v in invalid.values() if v)} answers")
    _audit(ids, gold, runs, s, invalid, Path(out_dir or Path(sheet_path).parent))


def _table(ids, gold, s):
    names = list(s)
    print(f"{'type':<5}{'n':>4}" + "".join(f"{n[:18]:>22}" for n in names))
    print(f"{'':<9}" + "".join(f"{'status   P    R    F1':>22}" for _ in names))
    for t in sorted({gold[i].type for i in ids}) + ["all"]:
        sel = [i for i in ids if t == "all" or gold[i].type == t]
        cells = []
        for n in names:
            m = [sum(s[n][i][c] for i in sel) / len(sel) for c in range(4)]
            cells.append(f"{m[0]:>8.2f}{m[1]:>5.2f}{m[2]:>5.2f}{m[3]:>5.2f}")
        print(f"{t:<5}{len(sel):>4}" + "".join(f"{c:>22}" for c in cells))


def _audit(ids, gold, runs, s, invalid, out: Path):
    """Per question, best audit candidates first: every run disagrees with gold, and runs agree on ids outside gold."""
    out.mkdir(parents=True, exist_ok=True)
    names, rows = list(runs), []
    for i in ids:
        g = set(gold[i].citations)
        outside = set.intersection(*(set(runs[n][i].cited) - g for n in names))
        wrong_status = all(not s[n][i][0] for n in names)
        f1s = [s[n][i][3] for n in names]
        rows.append({"id": i, "type": gold[i].type, "expected_status": gold[i].expected_status,
                     "all_status_wrong": int(wrong_status), "max_f1": round(max(f1s), 3),
                     "shared_ids_outside_gold": " ".join(sorted(outside)), "gold": " ".join(gold[i].citations),
                     **{f"{n}_status": runs[n][i].status for n in names},
                     **{f"{n}_f1": round(s[n][i][3], 3) for n in names},
                     **{f"{n}_cited": " ".join(runs[n][i].cited) for n in names},
                     "nlm_invalid_ids": invalid[i]})
    rows.sort(key=lambda r: (-r["all_status_wrong"], -bool(r["shared_ids_outside_gold"]), r["max_f1"]))
    path = out / "notebooklm-audit.csv"
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n_audit = sum(1 for r in rows if r["all_status_wrong"] or r["shared_ids_outside_gold"] or r["max_f1"] < 0.5)
    print(f"audit list: {path} ({n_audit} questions where every run misses gold or runs share a non-gold id)")


# ---------- check ----------

def selftest():
    a = "СТАТУС: ОТВЕТ\nСрок десять дней [lex-1234567/main/st-5/p-2, lex--7654321/pril-1/p-3]. Ещё [lex-1234567/pril-2/p-1#2]."
    assert parse(a) == ("answered", ["lex-1234567/main/st-5/p-2", "lex--7654321/pril-1/p-3", "lex-1234567/pril-2/p-1"], False)
    assert parse("**СТАТУС:** НЕ  НАЙДЕНО\nВ источниках этого нет.")[0] == "not_found"
    assert parse("Статус: уточнение\nО каком товаре идёт речь?")[0] == "clarification_needed"
    assert parse("В источниках нет информации об этом.") == ("not_found", [], True)
    assert parse("anything [lex-1/main/st-2¹/p-1]", "answered") == ("answered", ["lex-1/main/st-2¹/p-1"], False)
    assert parse("escaped \\[lex-1/main/p-1\\]")[1] == ["lex-1/main/p-1"]
    q = quotas({"A": 31, "B": 17, "F": 15, "C": 14, "D": 12, "E": 10, "H": 8, "G": 7}, 70)
    assert sum(q.values()) == 70 and min(q.values()) >= MIN_PER_TYPE, q
    chunks = [{"id": "lex-1/main/p-1#1", "path": "T > Глава 1 > п. 1", "text": "1. Head\nrow a"},
              {"id": "lex-1/main/p-1#2", "path": "T > Глава 1 > п. 1", "text": "1. Head\nrow b"},
              {"id": "lex-1/main/p-2", "path": "T > Глава 1 > п. 2", "text": "2. Next"}]
    assert _blocks(chunks) == [("lex-1/main/p-1", "T > Глава 1 > п. 1", "1. Head\nrow a\nrow b"),
                               ("lex-1/main/p-2", "T > Глава 1 > п. 2", "2. Next")]
    doc = {"lex_id": "1", "title": "T", "status": "in_force", "entry_into_force": None, "source_url": None}
    assert doc_text(doc, chunks).count("== Глава 1") == 1
    print("notebooklm selftest ok")


def _opt(args, name, default, cast=str):
    return cast(args[args.index(name) + 1]) if name in args else default


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "sources":
        sources(args[0], max_words=_opt(args, "--max-words", MAX_WORDS, int))
    elif cmd == "sheet":
        sheet(args[0], args[1], n=_opt(args, "--n", SHEET_N, int))
    elif cmd == "score":
        systems = [args[k + 1] for k, a in enumerate(args) if a == "--system"]
        score(args[0], args[1], args[2], systems, _opt(args, "--out", None))
    elif cmd == "test":
        selftest()
