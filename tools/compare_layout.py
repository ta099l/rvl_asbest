"""How close is James's export to a reference report, in STRUCTURE only?

    python3 tools/compare_layout.py <james.odt> <reference.odt> [--all]

Not the same as tools/compare_structure.py (1 Dec), which measured R2-R7 and which compare_text.py uses.
This one (6 Dec) skips photo grids and Word body text; its scores are NOT comparable with compare_structure.py.

Like the test sets for the linker: measure first, then change. Both files are read with the standard
library (zipfile + XML). Five things are compared:

- headings: the distinct headings, in order of first appearance (text, level shown when it differs)
- tables: 3+ columns by their column names; 2 columns by the label in the first cell
- Source Records: the heading pattern ("Source NN – <application>") and the field labels in the first column
- photo captions, as patterns ("Overview | <code>", "Foto | <photo> · <code> – <text>")
- the footer, as a pattern ("Project nr. <value> | <value> <page>")

Why structure only: the reference may be a client's report. The output never shows cell content, only
headings, column names, field labels and patterns, so it can be pasted into a progress table safely.
"""
import argparse
import re
import sys
import zipfile
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

NS = {"text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
      "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
      "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
      "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
      "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0"}


def q(tag: str) -> str:
    """'text:p' -> '{urn:...text...}p', the way ElementTree names tags."""
    prefix, name = tag.split(":")
    return "{%s}%s" % (NS[prefix], name)


P, H, TABLE, ROW, CELL, COVERED = q("text:p"), q("text:h"), q("table:table"), q("table:table-row"), \
    q("table:table-cell"), q("table:covered-table-cell")
ROW_GROUPS = {q("table:table-header-rows"), q("table:table-rows"), q("table:table-row-group")}
SKIP = {q("text:table-of-content"), q("draw:frame"), q("text:note"), q("office:annotation")}
SOURCE = re.compile(r"^Source\s+([A-Z]{0,2})(\d{1,3})\s*[–-]\s*(\S.*)$")
CAPTION = re.compile(r"^(Overview|Detail|Foto|Photo)\s*\|\s*(.*)$", re.I)
PHOTO_NO = re.compile(r"\bF-\d{2,4}\b")
CODE = re.compile(r"\b(?:CR6|[A-Z]{1,6})-?\d{1,4}\b")


# ---------- reading ----------
def text_of(el: ET.Element) -> str:
    """The visible text of a paragraph or cell, without nested tables, frames, notes or the TOC."""
    out: List[str] = []

    def walk(e: ET.Element) -> None:
        if e.tag in SKIP or e.tag == TABLE:
            return
        if e.text:
            out.append(e.text)
        for c in e:
            if c.tag == q("text:s"):
                out.append(" " * int(c.get(q("text:c"), "1")))
            elif c.tag == q("text:tab"):
                out.append("\t")
            elif c.tag == q("text:line-break"):
                out.append(" ")
            elif c.tag == q("text:page-number"):
                out.append("<page>")
            else:
                walk(c)
            if c.tail:
                out.append(c.tail)
    walk(el)
    return "".join(out)


def clean(s: str) -> str:
    return " ".join(s.split())


def norm(s: str) -> str:
    """For matching only: case, spaces and punctuation do not count ('Name &Rank' == 'Name & Rank')."""
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def outline_levels(*roots: ET.Element) -> Dict[str, Optional[int]]:
    """Paragraph style -> heading level, following parent styles (Word saves headings as styled paragraphs)."""
    parent: Dict[str, Optional[str]] = {}
    level: Dict[str, int] = {}
    for root in roots:
        for st in root.iter(q("style:style")):
            name = st.get(q("style:name"))
            parent[name] = st.get(q("style:parent-style-name"))
            if st.get(q("style:default-outline-level")):
                level[name] = int(st.get(q("style:default-outline-level")))
    out: Dict[str, Optional[int]] = {}
    for name in parent:
        n, seen = name, set()
        while n and n not in level and n not in seen:
            seen.add(n)
            n = parent.get(n)
        out[name] = level.get(n) if n else None
    return out


def rows_of(table: ET.Element) -> List[List[str]]:
    """The table's own rows (not those of nested tables), each as a list of cell texts."""
    rows: List[List[str]] = []

    def collect(e: ET.Element) -> None:
        for c in e:
            if c.tag == ROW:
                cells: List[str] = []
                for cell in c:
                    if cell.tag in (CELL, COVERED):
                        n = min(int(cell.get(q("table:number-columns-repeated"), "1")), 20)
                        cells.extend([clean(text_of(cell)) if cell.tag == CELL else ""] * n)
                rows.append(cells)
            elif c.tag in ROW_GROUPS:
                collect(c)
    collect(table)
    return rows


def has_image(el: ET.Element) -> bool:
    return any(True for _ in el.iter(q("draw:image")))


class Structure:
    """What one .odt looks like: headings, table signatures, Source Records, captions, footers."""

    def __init__(self, path: str):
        z = zipfile.ZipFile(path)
        content = ET.fromstring(z.read("content.xml"))
        styles = ET.fromstring(z.read("styles.xml")) if "styles.xml" in z.namelist() else ET.Element("x")
        self.levels = outline_levels(content, styles)
        self.headings: List[Tuple[str, int]] = []
        self.tables: List[str] = []
        self.source_patterns: List[str] = []
        self.source_fields: List[str] = []
        self.sources = 0
        self.captions: List[str] = []
        self.footers: List[str] = []
        self._pending = False
        body = content.find(q("office:body"))
        self._walk(body if body is not None else content)
        for tag in ("style:footer", "style:footer-left", "style:footer-first"):
            for f in styles.iter(q(tag)):
                pat = footer_pattern(" ".join(text_of(p) for p in f.iter(P)))
                if pat:
                    self.footers.append(pat)

    def _walk(self, e: ET.Element) -> None:
        for c in e:
            if c.tag in SKIP:
                continue
            if c.tag in (P, H):
                self._paragraph(c)
            elif c.tag == TABLE:
                self._table(c)
                self._walk(c)                      # paragraphs and tables inside the cells
            else:
                self._walk(c)

    def _paragraph(self, p: ET.Element) -> None:
        t = clean(text_of(p))
        if not t:
            return
        m = SOURCE.match(t)
        if m:
            self.sources += 1
            self.source_patterns.append(source_pattern(m))
            self._pending = True
            return
        cap = CAPTION.match(t)
        if cap:
            self.captions.append(caption_pattern(cap))
            return
        level = int(p.get(q("text:outline-level"), "1")) if p.tag == H else \
            self.levels.get(p.get(q("text:style-name")))
        if level and not t.endswith((".", ":")) and len(t) <= 100:   # Word sometimes saves body text as a heading
            self.headings.append((t, level))
            self._pending = False              # a new heading ends the Source Record we were in

    def _table(self, t: ET.Element) -> None:
        rows = [r for r in rows_of(t) if any(r)]
        if not rows:
            return
        first = rows[0]
        if self._pending and len(first) == 2:  # the Source Record's field table
            # A field is a row with a label AND a value; a merged row (a conclusion sentence) is content, not a field.
            labels = [r[0] for r in rows if len(r) >= 2 and r[0] and r[1]]
            if labels and norm(labels[0]) == "description":
                labels = labels[1:]
            self.source_fields.extend(labels)
            self._pending = False
            return
        if SOURCE.match(first[0] or "") or has_image(t) or any(CAPTION.match(c) for c in first):
            return                             # a layout table around a Source Record, or a photo grid
        named = [c for c in first if c]
        if len(first) >= 3 and len(named) >= 2:
            self.tables.append("columns: " + " | ".join(named))
        elif len(first) == 2 and first[0]:
            self.tables.append("2 columns, first label: " + first[0])


# ---------- patterns ----------
def source_pattern(m: re.Match) -> str:
    prefix, number, title = m.groups()
    num = "<letter>" * len(prefix) + ("<dd>" if len(number) == 2 else "<n>")
    kind = "<group> Source Record" if title.rstrip().endswith("Source Record") else "<application>"
    return f"Source {num} – {kind}"


def caption_pattern(m: re.Match) -> str:
    """'Foto | F-012 · MM-1 – pipe' -> 'Foto | <photo> · <code> – <text>'; only the first part after '|'."""
    word, rest = m.group(1), m.group(2).split("|")[0].strip()
    rest = CODE.sub("<code>", PHOTO_NO.sub("<photo>", rest))
    head, dash, tail = rest.partition(" – ")
    words = head.split()
    keep = [w for w in words if w.startswith("<") or w == "·"]
    pattern = " ".join(keep) if keep else "<text>"
    if keep and any(not (w.startswith("<") or w in ("·", "-", "–")) for w in words):
        pattern += " <text>"                   # free text next to the codes
    if dash and tail.strip():
        pattern += " – <text>"
    return f"{word} | {pattern}"


def footer_pattern(text: str) -> str:
    parts = [x for x in re.split(r"(\s*\|\s*|\t+)", text)]
    out: List[str] = []
    for part in parts:
        if part.strip() == "|":
            out.append(" | ")
        elif not part.strip():
            out.append(" ")
        elif part.strip().startswith("<page>"):
            out.append("<page>")
        elif part.strip().lower().startswith("project nr"):
            out.append("Project nr. <value>" + (" <page>" if part.strip().endswith("<page>") else ""))
        else:
            out.append("<value>" + (" <page>" if part.strip().endswith("<page>") and part.strip() != "<page>" else ""))
    return clean(re.sub(r"(<value>\s*)+", "<value> ", "".join(out)))


# ---------- comparing ----------
def distinct(items: List[str]) -> List[str]:
    seen, out = set(), []
    for i in items:
        if norm(i) not in seen:
            seen.add(norm(i))
            out.append(i)
    return out


def compare_lists(mine: List[str], ref: List[str], ordered: bool = False) -> Tuple[List[str], List[str], List[str]]:
    """(matched, missing, extra), each of the reference's or James's own wording."""
    mine, ref = distinct(mine), distinct(ref)
    if ordered:                               # headings: the longest common sequence
        sm = SequenceMatcher(a=[norm(x) for x in ref], b=[norm(x) for x in mine], autojunk=False)
        hit_r, hit_m = set(), set()
        for b in sm.get_matching_blocks():
            hit_r.update(range(b.a, b.a + b.size))
            hit_m.update(range(b.b, b.b + b.size))
        return ([ref[i] for i in sorted(hit_r)], [r for i, r in enumerate(ref) if i not in hit_r],
                [m for i, m in enumerate(mine) if i not in hit_m])
    keys_m, keys_r = {norm(x) for x in mine}, {norm(x) for x in ref}
    return ([r for r in ref if norm(r) in keys_m], [r for r in ref if norm(r) not in keys_m],
            [m for m in mine if norm(m) not in keys_r])


def compare(james: Structure, ref: Structure) -> Dict[str, Tuple[List[str], List[str], List[str]]]:
    return {
        "Headings": compare_lists([h for h, _ in james.headings], [h for h, _ in ref.headings], ordered=True),
        "Tables": compare_lists(james.tables, ref.tables),
        "Source Record heading": compare_lists(james.source_patterns, ref.source_patterns),
        "Source Record fields": compare_lists(james.source_fields, ref.source_fields),
        "Photo captions": compare_lists(james.captions, ref.captions),
        "Footer": compare_lists(james.footers, ref.footers),
    }


def report(result: Dict[str, Tuple[List[str], List[str], List[str]]], james: Structure, ref: Structure,
           show_all: bool = False, limit: int = 25) -> str:
    lines = ["Structure comparison (structure only: headings, column names, field labels, patterns)", ""]
    total_hit = total_ref = 0
    for name, (hit, missing, extra) in result.items():
        n_ref = len(hit) + len(missing)
        total_hit, total_ref = total_hit + len(hit), total_ref + n_ref
        lines.append(f"{name:24} {len(hit):3}/{n_ref:<3} matched   missing {len(missing):3}   extra {len(extra):3}")
    pct = round(100 * total_hit / total_ref) if total_ref else 0
    lines += [f"{'Overall':24} {total_hit:3}/{total_ref:<3} ({pct}%)", "",
              f"Source Records: James {james.sources}, reference {ref.sources}."]
    for name, (hit, missing, extra) in result.items():
        for label, items in (("missing (in the reference, not in James)", missing), ("extra (only in James)", extra)):
            if not items:
                continue
            lines += ["", f"{name}, {label}:"]
            shown = items if show_all else items[:limit]
            lines += [f"  - {i[:90]}" for i in shown]
            if len(items) > len(shown):
                lines.append(f"  ... and {len(items) - len(shown)} more (--all)")
    return "\n".join(lines)


def scores(result) -> Dict[str, str]:
    """One short score per category, for the progress table."""
    out = {name: f"{len(hit)}/{len(hit) + len(missing)}" for name, (hit, missing, _) in result.items()}
    hit = sum(len(h) for h, _, _ in result.values())
    ref = sum(len(h) + len(m) for h, m, _ in result.values())
    out["Overall"] = f"{hit}/{ref} ({round(100 * hit / ref) if ref else 0}%)"
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("james")
    ap.add_argument("reference")
    ap.add_argument("--all", action="store_true", help="list every missing and extra item")
    a = ap.parse_args(argv)
    james, ref = Structure(a.james), Structure(a.reference)
    print(report(compare(james, ref), james, ref, show_all=a.all))
    return 0


if __name__ == "__main__":
    sys.exit(main())
