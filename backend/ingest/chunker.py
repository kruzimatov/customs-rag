"""Split lex.uz Markdown files into citable chunks, one per пункт.

Run: python -m ingest.chunker md_files
"""
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

MAX_CHARS = 6000

STATUS = {
    "действующий": "in_force",
    "амалда": "in_force",
    "amalda": "in_force",
    "утративший силу": "repealed",
    "ўз кучини йўқотган": "repealed",
    "o‘z kuchini yo‘qotgan": "repealed",
}

HEADING = re.compile(r"^#{1,6}\s+(.+)$")
STATYA = re.compile(r"^статья\s+(\d+)(?:\s*(?:\^(\d+)|([¹²³⁴⁵⁶⁷⁸⁹⁰]+)))?", re.I)
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
PRIL = re.compile(r"^(\d+-)?приложение", re.I)
PUNKT = re.compile(r"^(\d+)([.)])\s")
STRUCTURE = re.compile(r"^(раздел|глава|часть|параграф|подраздел|[IVXLC]+\.|\d+[-.])", re.I)
CAPS = re.compile(r"[А-ЯЁ]{4,}\b")  # an annex name is written in capitals: ПОЛОЖЕНИЕ о порядке ...


def _text(lines):
    return "\n".join(line for line in lines if line.strip())


def parse_header(lines):
    fields, key, i = {}, None, 1
    while i < len(lines) and lines[i].lstrip().startswith("- "):
        m = re.match(r"- \*\*(.+?):\*\*\s*(.*)", lines[i])
        if m:
            key = m.group(1)
            fields[key] = m.group(2).strip()
        elif key:
            fields[key] = "; ".join(filter(None, [fields[key], lines[i].strip()[2:]]))
        i += 1
    urls = re.findall(r"https?://[^\s)\]]+", fields.get("Source", ""))
    date = re.search(r"\d\d\.\d\d\.\d{4}", fields.get("Entry into force", ""))
    doc = {
        "lex_id": fields["Lex ID"].strip(),
        "title": lines[0].lstrip("# ").strip(),
        "form": fields.get("Document form", "").strip(" ,") or None,
        "status": STATUS.get(fields.get("Status", "").strip().lower(), "unknown"),
        "entry_into_force": datetime.strptime(date.group(), "%d.%m.%Y").date() if date else None,
        "adopted_by": fields.get("Adopted by") or None,
        "source_url": urls[-1] if urls else None,
    }
    return doc, i


def _wrap(line, limit=MAX_CHARS):
    """Cut one over-long line (e.g. a huge table cell) at sentence ends."""
    while len(line) > limit:
        cut = max(line.rfind(". ", 0, limit), line.rfind("; ", 0, limit))
        cut = cut + 1 if cut > 0 else limit
        yield line[:cut]
        line = line[cut:].lstrip()
    yield line


def _split_long(cid, lines):
    """Pack a too-long chunk into pieces at line boundaries.

    Each piece repeats the chunk's first line and, inside a table, the table header.
    Piece IDs are cid#1, cid#2...; the citation is still cid.
    """
    lines = [part for line in lines if line.strip() for part in _wrap(line)]
    if len(_text(lines)) <= MAX_CHARS:
        yield cid, _text(lines)
        return
    pieces, cur, header = [], [], []
    for i, line in enumerate(lines):
        if line.startswith("| ---"):
            header = lines[i - 1 : i + 1]
        elif not line.startswith("|"):
            header = []
        if cur and len(_text(cur + [line])) > MAX_CHARS:
            pieces.append(cur)
            cur = [lines[0]] + [h for h in header if h is not line and h is not lines[0]]
            *full, line = _wrap(line, MAX_CHARS - len(_text(cur)) - 1)  # the repeated lines take room too
            pieces += [cur + [part] for part in full]
        cur.append(line)
    pieces.append(cur)
    for k, piece in enumerate(pieces, 1):
        yield f"{cid}#{k}", _text(piece)


PREAMBLE_CHARS = 150  # a long heading before the body may be a preamble sentence...
PREAMBLE = re.compile(r"^(во?\s|в последние)|постановля", re.I)  # ...if it reads like one; "О мерах ..." is a title


class _Walker:
    """Reads body lines in order and tracks part > section > статья > пункт."""

    def __init__(self, doc):
        self.doc, self.chunks, self.units = doc, [], []  # units: each пункт's full lines before splitting
        self.part, self.n_parts, self.part_label, self.section = "main", 0, "", ""
        self.last_num = 0
        # Russian title (headings before the body; most file titles are Uzbek) and the current annex's name
        self.ru, self.annex, self._annex_next, self._in_body = [], "", False, False
        self.preamble = []  # preamble sentences exported as headings: also kept as text, paths unchanged
        self._open(None, "")

    def _open(self, st, st_label):
        # container = one статья, or the part text outside статьи
        self.st, self.st_label = st, st_label[:120]
        self.style, self.intro, self.punkty = None, [], []
        self.intro_section = self.section

    def new_part(self, label):
        self.close()
        self.n_parts += 1
        self.part = f"pril-{self.n_parts}" if label else f"part-{self.n_parts}"
        self.part_label, self.section, self.last_num = (label or "")[:120], "", 0
        self.annex, self._annex_next = "", bool(label)
        self._open(None, "")

    def _labels(self, s, h):
        """Collect the Russian title and the annex name from the line before it is parsed."""
        if h:
            t = h.group(1).strip()
            if PRIL.match(t) or STATYA.match(t) or STRUCTURE.match(t):
                self._in_body = True
            elif not self._in_body:
                if len(t) > PREAMBLE_CHARS and PREAMBLE.search(t):
                    self.preamble.append(t)
                if len(self.ru) < 2:
                    self.ru.append(t[:200])
        elif s:
            if self._annex_next and not PUNKT.match(s) and len(s) < 300 and CAPS.match(s):
                self.annex = s[:200]
            self._annex_next = False
            self._in_body |= not s.startswith("[")

    def line(self, raw):
        s = raw.strip()
        h = HEADING.match(s)
        self._labels(s, h)
        if h:
            self.heading(h.group(1).strip())
            return
        m = PUNKT.match(s)
        if m and self.style in (None, m.group(2)):
            num = int(m.group(1))
            if self.st is None:
                if self.style and num <= self.last_num:
                    self.new_part(None)  # numbering restarted without a ПРИЛОЖЕНИЕ heading
                self.last_num = num
            self.style = m.group(2)
            self.punkty.append((num, self.section, [s]))
            return
        (self.punkty[-1][2] if self.punkty else self.intro).append(s)

    def heading(self, text):
        st = STATYA.match(text)
        if st:
            self.close()
            num, caret, sup = st.groups()  # "125 ^2" and "125 ²" are both статья 125²
            self._open(num + (caret or "").translate(SUPERSCRIPT) + (sup or ""), text)
        elif PRIL.match(text):
            self.new_part(text)
        elif self.st is not None:
            self.close()
            self.section = text[:120]
            self._open(None, "")
        else:
            self.section = text[:120]

    def close(self):
        base = f"lex-{self.doc['lex_id']}/{self.part}" + (f"/st-{self.st}" if self.st else "")
        if not self.punkty:
            self.emit(base, self.intro_section, None, self.intro)
            return
        nums = [p[0] for p in self.punkty]
        if self.st and nums != sorted(set(nums)):
            # numbers restart inside the статья: they are lists inside части, not пункты
            self.emit(base, self.intro_section, None, self.intro + [line for p in self.punkty for line in p[2]])
            return
        if self.st:
            for num, sec, lines in self.punkty:
                self.emit(f"{base}/p-{num}", sec, num, self.intro + lines)
            return
        if self.punkty[0][0] == 2:
            self.emit(f"{base}/p-1", self.intro_section, 1, self.intro, inferred=True)
        else:
            self.emit(f"{base}/intro", self.intro_section, None, self.intro)
        for num, sec, lines in self.punkty:
            self.emit(f"{base}/p-{num}", sec, num, lines)

    def emit(self, cid, section, num, lines, inferred=False):
        if not _text(lines):
            return
        title, ru = self.doc["title"], " ".join(self.ru)
        if ru.lower() in title.lower() or title.lower() in ru.lower():
            ru = ""
        labels = [title, ru, self.part_label, self.annex, section, self.st_label, f"п. {num}" if num else ""]
        path = " > ".join(label for label in labels if label)
        self.units.append({"id": cid, "path": path, "lines": [line for line in lines if line.strip()]})
        for sub_id, text in _split_long(cid, lines):
            self.chunks.append(
                {"id": sub_id, "lex_id": self.doc["lex_id"], "path": path, "text": text, "inferred": inferred}
            )


def _punkt_headings(lines):
    """A numbered пункт written as a Markdown heading, told apart by the numbering: the next numbered line continues
    it (heading 8 followed by 9). Only the heading marks are dropped; a section heading 1 followed by пункт 1 stays."""
    out = list(lines)
    for i, line in enumerate(lines):
        h = HEADING.match(line.strip())
        m = h and PUNKT.match(h.group(1).strip())
        if not m:
            continue
        nxt = next((PUNKT.match(x.strip()) for x in lines[i + 1 :] if PUNKT.match(x.strip()) or HEADING.match(x.strip())), None)
        if nxt and int(nxt.group(1)) == int(m.group(1)) + 1:
            out[i] = h.group(1).strip()
    return out


def _walk(path):
    return _walk_text(Path(path).read_text(encoding="utf-8"), Path(path).name)


def _walk_text(markdown, file):
    lines = markdown.splitlines()
    doc, start = parse_header(lines)
    doc["file"] = file
    w = _Walker(doc)
    for line in _punkt_headings(lines[start:]):
        w.line(line)
    w.close()
    if w.preamble:
        w.emit(f"lex-{doc['lex_id']}/main/preamble", "", None, w.preamble)
    return doc, w


def file_units(path):
    """(document, each пункт's id, path and full lines before splitting into pieces)."""
    doc, w = _walk(path)
    return doc, w.units


def chunk_file(path):
    return _numbered(*_walk(path))


def chunk_text(markdown, file):
    """chunk_file for Markdown held in memory (admin preview and publish)."""
    return _numbered(*_walk_text(markdown, file))


def _numbered(doc, w):
    seen = Counter()
    for c in w.chunks:
        seen[c["id"]] += 1
        if seen[c["id"]] > 1:
            c["id"] += f"~{seen[c['id']]}"  # same ID twice in one file; listed by the check below
    return doc, w.chunks


def embed_text(chunk):
    return f"{chunk['path']}\n{chunk['text']}"


def _check(chunks):
    by_id = {c["id"]: c for c in chunks}
    sample = [c["id"] for c in chunks if c["lex_id"] == "4587239"]
    if sample:
        expected = ["main/intro", "main/p-1", "main/p-2", "pril-1/p-1"] + [f"pril-1/p-{n}" for n in range(2, 11)]
        assert sample == [f"lex-4587239/{e}" for e in expected], sample
        assert by_id["lex-4587239/pril-1/p-1"]["inferred"]
    st18 = by_id.get("lex-2876352/main/st-18/p-1")
    if st18:
        assert "перевозчик обязан" in st18["text"] and "а) документы" in st18["text"]
        assert "Статья 18" in st18["path"]


def main(folder):
    docs, chunks = [], []
    for f in sorted(Path(folder).glob("*.md")):
        d, c = chunk_file(f)
        docs.append(d)
        chunks += c
    _check(chunks)
    lens = sorted(len(c["text"]) for c in chunks)
    dup = [c["id"] for c in chunks if "~" in c["id"]]
    print(f"files {len(docs)}  chunks {len(chunks)}  inferred {sum(c['inferred'] for c in chunks)}  duplicate ids {len(dup)}")
    print(f"status {dict(Counter(d['status'] for d in docs))}")
    print(f"chunk chars: median {lens[len(lens) // 2]}  max {lens[-1]}  over {MAX_CHARS}: {sum(n > MAX_CHARS for n in lens)}")
    print(f"embed chars total {sum(len(embed_text(c)) for c in chunks)}")
    print("examples of duplicate ids:", dup[:5])
    print("longest:", [(len(c["text"]), c["id"]) for c in sorted(chunks, key=lambda c: -len(c["text"]))[:5]])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "md_files")
