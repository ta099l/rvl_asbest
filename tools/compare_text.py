"""Measure how close the WORDING of a James export is to a reference IHM report.

Why: compare_structure.py checks the skeleton (headings, tables, labels). A report can have the right
skeleton and still say different things. This tool checks the sentences, per chapter.

The two reports are about different projects, so findings, quantities and names can never match. The
tool therefore compares sentences after taking out what differs per project: numbers become "#",
sample codes become "CODE". What is left is the fixed wording: introductions, method text,
limitations, disclaimers. That is the text James should write the same way Rolf does.

Every sentence of the reference gets one outcome:
    same     the same wording (similarity 95% or more)
    close    the same sentence with some words changed (75% or more)
    missing  James has no sentence like it
James's own sentences without any match are counted as "extra".

Output: counts per chapter only, so it can be shared and put in the repository.
--show also prints the sentences that are missing or close, to fix the wording. That output contains
the reference report's text: read it on your own screen, never paste it into code, tests, docs or commits.

Usage:
    python3 tools/compare_text.py <james.odt> <reference.odt> [--show] [--json]
"""
import difflib
import json
import re
import sys
import zipfile
from collections import OrderedDict
from typing import Dict, List, Tuple

try:
    from tools.compare_structure import CODE, _text
except ImportError:                                              # run as a script from the tools folder
    from compare_structure import CODE, _text                    # type: ignore

SAME, CLOSE = 0.95, 0.75
MIN_WORDS = 5                                                    # shorter: labels and table words, not sentences
BLOCK = re.compile(r"<table:table [^>]*>.*?</table:table>|<text:(h|p)\b[^>]*?(?:/>|>.*?</text:\1>)", re.S)
CHAPTER = re.compile(r"^(?:(\d+)(?:\.\d+)*\s|Appendix ([A-Z])\b)")


def normalise(sentence: str) -> str:
    """The sentence without what differs per project, so two projects can be compared."""
    s = CODE.sub("CODE", sentence)
    s = re.sub(r"\d+(?:[.,]\d+)*", "#", s)
    s = s.replace("–", "-").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)
    return [p.strip() for p in parts if len(p.split()) >= MIN_WORDS]


def extract(path: str) -> "OrderedDict[str, List[str]]":
    """Sentences per chapter ("Front", "1" … "5", "Appendix A" …). Tables are skipped: their cells are data,
    and compare_structure.py already checks their headers. The table of contents is skipped too."""
    with zipfile.ZipFile(path) as z:
        content = z.read("content.xml").decode("utf-8")
    body = content[content.find("<office:text"):] if "<office:text" in content else content
    body = re.sub(r"<text:table-of-content\b.*?</text:table-of-content>", "", body, flags=re.S)
    out: "OrderedDict[str, List[str]]" = OrderedDict([("Front", [])])
    chapter = "Front"
    for m in BLOCK.finditer(body):
        part = m.group(0)
        if part.startswith("<table:table"):
            continue
        text = _text(part)
        if part.startswith("<text:h"):
            c = CHAPTER.match(text)
            if c:
                chapter = c.group(1) if c.group(1) else f"Appendix {c.group(2)}"
                out.setdefault(chapter, [])
            continue
        out.setdefault(chapter, []).extend(split_sentences(text))
    return out


def _best(sentence: str, pool: List[str]) -> Tuple[float, int]:
    """The most similar sentence in the pool: (similarity, index). Cheap filters first, so a few hundred
    sentences against a few hundred stays fast."""
    best, at = 0.0, -1
    for i, other in enumerate(pool):
        sm = difflib.SequenceMatcher(None, sentence, other, autojunk=False)
        if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
            continue
        r = sm.ratio()
        if r > best:
            best, at = r, i
    return best, at


def compare(james: Dict[str, List[str]], ref: Dict[str, List[str]]) -> Dict[str, object]:
    """Per chapter: how many of the reference's sentences James writes the same, close, or not at all.
    A sentence is first looked for in the same chapter, then anywhere (James may put it elsewhere)."""
    every = [(c, s) for c, ss in james.items() for s in ss]
    every_norm = [normalise(s) for _, s in every]
    used = set()
    chapters: "OrderedDict[str, Dict[str, object]]" = OrderedDict()
    for chap, sentences in ref.items():
        row = {"same": 0, "close": 0, "missing": 0, "details": []}
        for s in sentences:
            n = normalise(s)
            own = [i for i, (c, _) in enumerate(every) if c == chap]
            score, k = _best(n, [every_norm[i] for i in own])
            idx = own[k] if k >= 0 else -1
            if score < SAME:
                s2, k2 = _best(n, every_norm)
                if s2 > score:
                    score, idx = s2, k2
            kind = "same" if score >= SAME else "close" if score >= CLOSE else "missing"
            row[kind] += 1
            if kind != "missing":
                used.add(idx)
            if kind != "same":
                row["details"].append({"kind": kind, "score": round(score, 2), "reference": s,
                                       "james": every[idx][1] if kind == "close" else ""})
        if sentences:
            chapters[chap] = row
    total = {k: sum(r[k] for r in chapters.values()) for k in ("same", "close", "missing")}
    total["extra"] = len(every) - len(used)
    total["reference"] = sum(len(s) for s in ref.values())
    return {"chapters": chapters, "total": total}


def score_line(result: Dict[str, object]) -> str:
    t = result["total"]
    return (f"Text: same {t['same']}/{t['reference']} · close {t['close']} · missing {t['missing']}"
            f" · extra in James {t['extra']}")


def main(argv: List[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    result = compare(extract(args[0]), extract(args[1]))
    if "--json" in argv:
        safe = {"total": result["total"],
                "chapters": {c: {k: r[k] for k in ("same", "close", "missing")} for c, r in result["chapters"].items()}}
        print(json.dumps(safe, indent=2))
        return 0
    print(score_line(result))
    print(f"\n{'Chapter':<12}{'same':>6}{'close':>7}{'missing':>9}")
    for chap, r in result["chapters"].items():
        print(f"{chap:<12}{r['same']:>6}{r['close']:>7}{r['missing']:>9}")
    if "--show" in argv:
        print("\nThe lines below contain the reference report's text. Keep them on your own screen.")
        for chap, r in result["chapters"].items():
            for d in r["details"]:
                print(f"\n[{chap}] {d['kind']} {int(d['score'] * 100)}%\n  reference: {d['reference']}")
                if d["james"]:
                    print(f"  James:     {d['james']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
