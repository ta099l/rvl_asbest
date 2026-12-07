"""Measure how close a James export is to a reference IHM report, in STRUCTURE only.

Why: Rolf sent a sample report. Before changing the export, we want one number per step that says
"closer or not", the same way the linker has test sets. This tool compares two .odt files on:

- headings: the fixed chapter and section headings, in order (project text such as
  "Source 07 – Pipe flange gaskets" is reduced to the pattern "Source NN – …");
- tables: the header row of every distinct kind of table (column names only);
- Source Record fields: the labels in the first column of the "Description | Details" tables;
- photo captions: their pattern ("Overview | CODE", "Foto | …"), never their text;
- footer: whether it reads "Project nr. … | … | …".

It prints only headings, column names, field labels and patterns. Cell content, names and results
are never printed, so the output can be shared and put in the repository.

Usage:
    python3 tools/compare_structure.py <james.odt> <reference.odt> [--json]
"""
import difflib
import json
import re
import sys
import zipfile
from collections import Counter
from typing import Dict, List

HEAD_OR_TABLE = re.compile(r"<text:h\b[^>]*>.*?</text:h>|<table:table [^>]*>.*?</table:table>", re.S)
ROW = re.compile(r"<table:table-row[ >].*?</table:table-row>", re.S)
CELL = re.compile(r"<table:table-cell\b[^>]*?(?:/>|>.*?</table:table-cell>)", re.S)
CODE = re.compile(r"\b[A-Z]{1,6}\d?[- ]?\d{1,3}\b")          # MM01, MM-1, PBS03, CR6-1, V01, R01


def _text(xml: str) -> str:
    xml = re.sub(r"<text:s(?: [^>]*)?/>", " ", xml)
    xml = re.sub(r"<text:(?:tab|line-break)(?: [^>]*)?/>", " ", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#60;", "<")
    return re.sub(r"\s+", " ", text).strip()


def heading_pattern(text: str) -> str:
    """A heading as a pattern: project-specific parts become placeholders."""
    m = re.match(r"^Source\s*\S*\s*[–-]", text)
    if m:
        return "Source NN – …"
    # a heading that runs into its first sentence (as in the template's 2.3.x): keep the title part
    return re.split(r"(?<=[a-z\)])\s*(?=(?:The|This|All|Where) )", text, maxsplit=1)[0]


def is_heading_text(text: str) -> bool:
    """Body sentences that happen to carry a heading style are not headings."""
    return 0 < len(text.split()) <= 12 and not text.rstrip().endswith((".", ":")) and not re.search(r"\d{2}[A-Z]", text)


def cell_pattern(text: str) -> str:
    text = CODE.sub("CODE", text)
    text = re.sub(r"\d", "#", text)
    return text[:40]


def extract(path: str) -> Dict[str, object]:
    with zipfile.ZipFile(path) as z:
        content = z.read("content.xml").decode("utf-8")
        styles = z.read("styles.xml").decode("utf-8") if "styles.xml" in z.namelist() else ""
    body = content[content.find("<office:text"):] if "<office:text" in content else content
    headings: List[str] = []
    tables: List[str] = []
    fields: Counter = Counter()
    captions: Counter = Counter()
    records = 0
    for m in HEAD_OR_TABLE.finditer(body):
        part = m.group(0)
        if part.startswith("<text:h"):
            t = heading_pattern(_text(part))
            if t == "Source NN – …" or is_heading_text(t):
                headings.append(t[:80])
            continue
        rows = ROW.findall(part)
        if not rows:
            continue
        head = [cell_pattern(_text(c)) for c in CELL.findall(rows[0])]
        sig = " | ".join(h for h in head if h)
        if sig.startswith("Description | Details"):
            records += 1
            for r in rows[1:]:
                cells = CELL.findall(r)
                if cells:
                    label = _text(cells[0])
                    if label:
                        fields[label[:60]] += 1
        for r in rows:
            for c in CELL.findall(r):
                t = _text(c)
                for cap in re.findall(r"\b(Overview|Detail|Foto)\s*\|\s*(\S+)?", t):
                    captions[f"{cap[0]} | " + ("CODE" if cap[1] and CODE.match(cap[1]) else "…")] += 1
        if sig and not sig.startswith(("Overview", "Detail", "Foto")):
            tables.append(sig)
    for m in re.finditer(r"<text:p\b[^>]*>(?:(?!</text:p>).)*Source\s*\S*\s*[–-](?:(?!</text:p>).)*</text:p>", body, re.S):
        if "Source Record" in _text(m.group(0)) or re.match(r"^Source \d", _text(m.group(0))):
            headings.append("Source NN – …")
    footer = ""
    for m in re.finditer(r"<style:footer[ >].*?</style:footer>", styles, re.S):
        footer = _text(m.group(0))
        break
    return {"headings": headings, "tables": tables, "fields": fields, "captions": captions,
            "records": records, "footer_ok": bool(re.search(r"Project nr\.\s*\S.*\|.+\|", footer))}


def _matched(a: List[str], b: List[str]) -> int:
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    return sum(x.size for x in sm.get_matching_blocks())


def compare(james: Dict[str, object], ref: Dict[str, object]) -> Dict[str, object]:
    jh = [h for h in james["headings"] if h != "Source NN – …"]
    rh = [h for h in ref["headings"] if h != "Source NN – …"]
    jt, rt = set(james["tables"]), set(ref["tables"])
    jf, rf = set(james["fields"]), set(ref["fields"])
    jc, rc = set(james["captions"]), set(ref["captions"])
    return {
        "headings": {"matched": _matched(jh, rh), "reference": len(rh),
                     "missing": sorted(set(rh) - set(jh)), "extra": sorted(set(jh) - set(rh))},
        "tables": {"matched": len(jt & rt), "reference": len(rt),
                   "missing": sorted(rt - jt), "extra": sorted(jt - rt)},
        "record_fields": {"matched": len(jf & rf), "reference": len(rf),
                          "missing": sorted(rf - jf), "extra": sorted(jf - rf)},
        "captions": {"matched": len(jc & rc), "reference": len(rc),
                     "missing": sorted(rc - jc), "extra": sorted(jc - rc)},
        "footer": {"matched": int(james["footer_ok"]), "reference": int(ref["footer_ok"])},
        "source_records": {"james": james["records"], "reference": ref["records"]},
    }


def score_line(result: Dict[str, object]) -> str:
    parts = [f"{k} {result[k]['matched']}/{result[k]['reference']}"
             for k in ("headings", "tables", "record_fields", "captions", "footer")]
    return " · ".join(parts)


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    result = compare(extract(argv[0]), extract(argv[1]))
    if "--json" in argv:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    print("Score: " + score_line(result))
    print(f"Source Records: James {result['source_records']['james']}, reference {result['source_records']['reference']}")
    for key in ("headings", "tables", "record_fields", "captions"):
        r = result[key]
        print(f"\n{key}: {r['matched']}/{r['reference']}")
        for label, items in (("missing", r["missing"]), ("extra", r["extra"])):
            for item in items:
                print(f"  {label}: {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
