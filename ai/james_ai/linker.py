"""Link lab result lines to samples in a register.

The linker only PROPOSES. It never decides: every proposal still needs an
inspector. When evidence is missing or conflicting it proposes nothing and
says why. This is a port of the rules used in the James Workbench prototype.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

STOP = {"the", "of", "at", "on", "in", "and", "a", "an", "with", "near", "side", "to", "for"}
# Prefixes that end in a digit (chromium-6). Without a separator, 'CR601' would
# otherwise read as prefix 'CR' + number 601 instead of 'CR6' + 1.
DIGIT_PREFIXES = ("CR6", "CH6")
# Older notations for the same test, mapped to RVL's standard prefix (Rolf, 6 Nov 2026).
# A match through an alias is never "high": the inspector sees which notation was read.
ALIASES = {"CH6": "CR6", "PAC": "PAH", "M": "MM", "ZM": "HM"}   # ZM: zware metalen (Rolf: keep ZM recognisable)


@dataclass
class Sample:
    id: str
    source: str
    location: str
    part: str
    material: str
    notes: str = ""
    photo: str = ""
    deck: str = ""                   # deck level, its own column in the IHM report
    status: str = "sampled"          # "sampled" or "not sampled" (inaccessible: a survey limitation)
    restriction: str = ""            # why it was not sampled
    drawing: str = ""                # drawing reference and position, e.g. "GA-01 pos 12"
    quantity: str = ""               # estimated quantity of the source
    unit: str = ""                   # kg, m2, m, pcs, l

    @property
    def text(self) -> str:
        return " ".join([self.location, self.part, self.material, self.notes])


@dataclass
class LabRow:
    index: int
    raw: str
    raw_id: str
    desc: str
    result: str
    extra: Dict[str, str] = field(default_factory=dict)   # certificate, method, quantity, remarks


@dataclass
class Proposal:
    index: int
    row: LabRow
    status: str = "none"            # "propose" or "none"
    sample_id: Optional[str] = None
    confidence: Optional[str] = None  # high / medium / low
    reason: str = ""
    alts: List[Tuple[str, float]] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)
    scores: List[Tuple[str, float]] = field(default_factory=list)


@dataclass
class LinkRun:
    head: Dict[str, str]
    proposals: List[Proposal]
    header_flags: List[str]


def toks(s: str) -> List[str]:
    words = re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split(" ")
    out = []
    for w in words:
        if not w or w in STOP:
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def score(lab_desc: str, reg_text: str) -> float:
    """Share of the lab description's words found in the register text."""
    a = list(dict.fromkeys(toks(lab_desc)))
    b = toks(reg_text)
    if not a:
        return 0.0
    return sum(1 for w in a if w in b) / len(a)


def code_parts(s: str) -> Optional[Tuple[str, str]]:
    """Split a code into prefix and number: 'PBS 03' -> ('PBS', '3'), 'CH6-05' -> ('CH6', '5').

    The prefix says which test it is (M asbestos, HM heavy metals, ...), the
    number which sample. None when the code does not end in a number (e.g. 'S-O3').
    """
    t = str(s).upper().strip()
    parts = [p for p in re.split(r"[^A-Z0-9]+", t) if p]
    if len(parts) >= 2 and parts[-1].isdigit():
        return "".join(parts[:-1]), parts[-1].lstrip("0") or "0"
    for p in DIGIT_PREFIXES:
        if t.startswith(p) and t[len(p):].isdigit():
            return p, t[len(p):].lstrip("0") or "0"
    m = re.match(r"^([A-Z]+)([0-9]+)$", t)
    if m:
        return m.group(1), m.group(2).lstrip("0") or "0"
    return None


def id_key(s: str) -> str:
    """Compare IDs ignoring case, separators and zero padding."""
    cp = code_parts(s)
    if cp:
        return cp[0] + "|" + cp[1]
    t = str(s).upper().strip()
    parts = [p for p in re.split(r"[^A-Z0-9]+", t) if p]
    if len(parts) >= 2:
        return "".join(parts[:-1]) + "|" + re.sub(r"^0+(?=[0-9])", "", parts[-1])
    return t


def std_prefix(prefix: str) -> str:
    """The standard prefix for an older notation: 'CH6' -> 'CR6'; others unchanged."""
    return ALIASES.get(prefix, prefix)


def alias_key(s: str) -> Optional[str]:
    """Like id_key, but with the prefix in standard notation: 'CH6-01' and 'CR6-1' agree."""
    cp = code_parts(s)
    return std_prefix(cp[0]) + "|" + cp[1] if cp else None


def prefix_siblings(code: str, register: List["Sample"]) -> List["Sample"]:
    """Register samples with the same number but another prefix (M12 -> HM12)."""
    cp = code_parts(code)
    if not cp:
        return []
    out = []
    for s in register:
        sp = code_parts(s.id)
        if sp and sp[1] == cp[1] and sp[0] != cp[0]:
            out.append(s)
    return out


def pct(x: float) -> str:
    return f"{round(x * 100)}%"


# Column names a lab may use, mapped to one name. Real IHM lab tables have
# SampleNumber | CertificateNumber | AnalysisMethod | AnalysisResult | Remarks | Quantity.
COLUMN_NAMES = {
    "id": "id", "sample": "id", "sampleid": "id", "samplenumber": "id", "sampleno": "id",
    "description": "description", "materialuse": "description", "material": "description",
    "method": "method", "analysis": "method", "analysismethod": "method", "analysisfor": "method",
    "result": "result", "analysisresult": "result", "analysisresults": "result",
    "certificate": "certificate", "certificatenumber": "certificate", "certificateno": "certificate",
    "quantity": "quantity", "remarks": "remarks",
}
DEFAULT_COLUMNS = ["id", "description", "result"]
REPORT_CERTIFICATE = ("certificate", "certificate no", "certificate no.", "certificate number", "certificaat",
                      "certificaatnummer")


def parse_columns(spec: str) -> List[str]:
    """'Sample No. | CertificateNumber | Result' -> ['id', 'certificate', 'result'].

    Unknown names are kept (lowercased) so nothing is silently dropped. Without
    an id, description or result column the default order is used instead.
    """
    cols = [COLUMN_NAMES.get(re.sub(r"[^a-z]", "", c.lower()), c.strip().lower()) for c in spec.split("|")]
    return cols if {"id", "result"} <= set(cols) else list(DEFAULT_COLUMNS)


def parse_report(text: str):
    """Header lines 'Key: value', then '---', then 'ID | description | result'.

    An optional header line 'Columns: id | description | method | result | certificate'
    names the columns, so a lab table with extra columns keeps them apart. Without
    it every line is read as ID | description | result, as before.
    """
    head: Dict[str, str] = {}
    rows: List[LabRow] = []
    in_rows = False
    cols = list(DEFAULT_COLUMNS)
    for ln in str(text).split("\n"):
        if not ln.strip():
            continue
        if ln.strip() == "---":
            in_rows = True
            cols = parse_columns(head["columns"]) if "columns" in head else list(DEFAULT_COLUMNS)
            continue
        if not in_rows:
            if ":" in ln:
                k, v = ln.split(":", 1)
                head[k.strip().lower()] = v.strip()
        elif cols == DEFAULT_COLUMNS:
            p = [x.strip() for x in ln.split("|")]
            p += [""] * (3 - len(p))
            rows.append(LabRow(len(rows), ln, p[0], p[1], " | ".join(p[2:])))
        else:
            p = [x.strip() for x in ln.split("|")]
            p += [""] * (len(cols) - len(p))
            cells = dict(zip(cols, p[:len(cols) - 1] + [" | ".join(p[len(cols) - 1:])]))
            extra = {k: v for k, v in cells.items() if k not in ("id", "description", "result")}
            rows.append(LabRow(len(rows), ln, cells.get("id", ""), cells.get("description", ""),
                               cells.get("result", ""), extra))
    # One certificate for the whole report ("Certificate: DEMO-2026-FW01" above the table, no certificate
    # column): it belongs to every line, as on most lab reports. A certificate column always wins.
    whole = next((head[k] for k in REPORT_CERTIFICATE if head.get(k)), None)
    if whole and "certificate" not in cols:
        for r in rows:
            r.extra = {**(r.extra or {}), "certificate": whole}
    return head, rows


def _has_id(r: LabRow) -> bool:
    t = r.raw_id.strip()
    return bool(t) and t not in ("-", "—")


def _unregistered_code(raw_id: str, best: str, prefixes: set) -> Optional[str]:
    """Why a well-formed but unknown lab code must not be guessed from its description.

    OS02 next to a register with OS01 is most likely a sample nobody registered,
    not a typo for OS01. M12 when the description fits HM12 is another test.
    Malformed codes (S-O3) and codes from another system (GS15) are not caught.
    """
    lab, reg = code_parts(raw_id), code_parts(best)
    if not lab:
        return None
    if reg and lab[1] == reg[1] and std_prefix(lab[0]) != std_prefix(reg[0]):
        return f"{best} has the same number but prefix {reg[0]}, and the lab wrote {lab[0]}."
    if std_prefix(lab[0]) in prefixes:
        return f"The register uses {lab[0]} codes, so this looks like a sample that was not registered."
    return None


# Which test (analysis parameter) a lab line reports, read from its result and method, never its description.
# Dutch and English lab words. A line can hold several tests ("Lood (Pb) 3200; Zink (Zn) 900"). An unknown test
# reads as nothing, and then several lines for one sample stay "no link".
TESTS = [
    ("asbestos", "asbestos", r"asbest|chrysotil|amosi|crocidoli|tremoli|actinoli|anthophylli"),
    ("cr6", "chromium-6", r"chro(?:om|mium)[\s-]*(?:6|vi)\b|cr\s*\(\s*vi\s*\)|\bcr[\s-]?6\b|hexavalent|zeswaardig"),
    ("cr", "total chromium", r"(?<!hexavalent )(?<!zeswaardig )chro(?:om|mium)\b(?![\s-]*(?:6|vi)\b)"
                             r"|\bcr\b(?!\s*\(\s*vi|[\s-]?6\b)"),
    ("pb", "lead", r"\blood\b|\blead\b|\bpb\b"),
    ("cd", "cadmium", r"cadmium|\bcd\b"),
    ("hg", "mercury", r"\bkwik|mercury|\bhg\b"),
    ("zn", "zinc", r"\bzink|\bzinc|\bzn\b"),
    ("pcb", "PCB", r"\bpcb"),
    ("pah", "PAH", r"\bpak\b|\bpah|poly-?\s*aromat|polycycl"),
    ("tbt", "organotin", r"\btbt\b|tributyl|organotin"),
    ("hbcdd", "HBCDD", r"hbcd"),
    ("pfas", "PFAS/PFOS", r"\bpf(?:as|os)\b"),
]


def tests_of(r: LabRow) -> List[str]:
    """The tests this lab line reports, in TESTS order, e.g. ['pb', 'zn']. [] when none can be read."""
    text = f"{r.result} {(r.extra or {}).get('method', '')}".lower()
    return [key for key, _, rx in TESTS if re.search(rx, text)]


def tests_text(keys: List[str]) -> str:
    names = dict((k, n) for k, n, _ in TESTS)
    return ", ".join(names[k] for k in keys) or "an unknown test"


def several_tests_problem(grp: List["Proposal"]) -> Optional[str]:
    """None when every line of the group is a different, readable test of one material; else why not."""
    seen: Dict[str, int] = {}
    for p in grp:
        keys = tests_of(p.row)
        if not keys:
            return f"James cannot read which test line {p.index + 1} reports."
        for k in keys:
            if k in seen:
                return f"Lines {seen[k] + 1} and {p.index + 1} both report {tests_text([k])}, the same test twice."
            seen[k] = p.index
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            da, db = a.row.desc.strip(), b.row.desc.strip()
            if da and db and max(score(da, db), score(db, da)) < 0.5:
                return (f"Lines {a.index + 1} and {b.index + 1} describe the material differently, "
                        "so they may be two different materials.")
    return None


def link(project: str, register: List[Sample], text: str) -> LinkRun:
    head, rows = parse_report(text)
    props: List[Proposal] = []
    for r in rows:
        sc = sorted(((s.id, score(r.desc, s.text)) for s in register), key=lambda x: -x[1])
        props.append(Proposal(index=r.index, row=r, scores=sc,
                              alts=[x for x in sc[:2] if x[1] >= 0.4]))
    by_id = {s.id: s for s in register}

    # pass 1: lines that carry an ID
    for p in props:
        r = p.row
        if not _has_id(r):
            continue
        exact = by_id.get(r.raw_id.strip())
        norm = next((s for s in register if id_key(s.id) == id_key(r.raw_id)), None)
        alias = None
        if not (exact or norm) and alias_key(r.raw_id):
            alias = next((s for s in register if alias_key(s.id) == alias_key(r.raw_id)), None)
        s = exact or norm or alias
        if s is None:
            p.reason = f'ID "{r.raw_id}" is not in the sample register. '
            p.flags.append(f"row:{p.index}:unknown")
            continue
        mine = dict(p.scores)[s.id]
        best = p.scores[0]
        if mine < 0.5 and best[0] != s.id and best[1] >= 0.6:
            p.reason = (f"ID says {s.id} but the description matches {best[0]} ({pct(best[1])}) "
                        f"and {s.id} only {pct(mine)}. Conflicting evidence, so no link is proposed.")
            p.alts = [(s.id, mine), best]
            p.flags.append(f"row:{p.index}:conflict")
            continue
        # M12 and HM12 are different tests on the same spot: a better fit for the
        # sibling means the ID and the description disagree.
        sib = max(((t.id, dict(p.scores)[t.id]) for t in prefix_siblings(s.id, register)),
                  key=lambda x: x[1], default=None)
        if sib and sib[1] > mine:
            p.reason = (f"ID says {s.id} but the description fits {sib[0]} better ({pct(sib[1])} "
                        f"against {pct(mine)}). {s.id} and {sib[0]} differ only by prefix, which "
                        "marks a different test, so no link is proposed. Ask the lab which test this is.")
            p.alts = [(s.id, mine), sib]
            p.flags.append(f"row:{p.index}:prefix_conflict")
            continue
        p.status, p.sample_id = "propose", s.id
        if exact:
            p.confidence = "high" if mine >= 0.5 else "low"
            p.reason = ("ID matches register exactly. " +
                        (f"Description agrees ({pct(mine)})." if mine >= 0.5
                         else f"Description only partly agrees ({pct(mine)}), please check."))
        elif alias:
            lab_prefix = code_parts(r.raw_id)[0]
            p.confidence = "medium" if mine >= 0.5 else "low"
            p.reason = (f'ID "{r.raw_id}" uses {lab_prefix}, an older notation for {std_prefix(lab_prefix)}: '
                        f"read as {s.id}. " +
                        (f"Description agrees ({pct(mine)})." if mine >= 0.5
                         else f"Description only partly agrees ({pct(mine)})."))
        else:
            p.confidence = "medium" if mine >= 0.5 else "low"
            p.reason = (f'ID "{r.raw_id}" normalised to {s.id} (case, spaces, zero padding). ' +
                        (f"Description agrees ({pct(mine)})." if mine >= 0.5
                         else f"Description only partly agrees ({pct(mine)})."))

    # pass 1.5: several lines proposing the same sample. Allowed only when each line is a DIFFERENT test of
    # that sample (Pb, Cd, Cr, Cr(VI) on one paint: Rolf, 17 Dec 2026), read from the result or method, and the
    # lab describes the material the same way on every line. Anything else stays "no link" (safety rule 2).
    groups: Dict[str, List[Proposal]] = {}
    for p in props:
        if p.status == "propose":
            groups.setdefault(p.sample_id, []).append(p)
    for sid, grp in groups.items():
        if len(grp) < 2:
            continue
        why = several_tests_problem(grp)
        if why is None:
            for p in grp:
                mine = tests_text(tests_of(p.row))
                others = ", ".join(f"line {q.index + 1} ({tests_text(tests_of(q.row))})" for q in grp if q is not p)
                p.reason += f" Several tests of {sid}: this line is {mine}; also {others}. Each line is decided on its own."
                p.flags.append(f"row:{p.index}:several_tests")
            continue
        for p in grp:
            p.reason = f"Several lab rows point to {sid}. {why} No link is proposed until the inspector decides which one is right."
            p.status, p.sample_id, p.confidence = "none", None, None
            p.flags.append(f"row:{p.index}:duplicate")

    claimed = {p.sample_id: p.index for p in props if p.status == "propose"}
    prefixes = {std_prefix(cp[0]) for cp in (code_parts(s.id) for s in register) if cp}

    # pass 2: description only (no ID, or unknown ID)
    for p in props:
        if p.status != "none" or any(f.split(":")[-1] in ("conflict", "duplicate", "prefix_conflict")
                                     for f in p.flags):
            continue
        r = p.row
        if not register:                       # an empty register used to crash here (IndexError, 8 Dec 2026)
            p.reason = ((p.reason if _has_id(r) else "No ID on this lab line. ") +
                        "The sample register of this project is empty: register the samples on Fieldwork first, "
                        "then let the agent read the report again. No link proposed.")
            p.flags.append(f"row:{p.index}:empty_register")
            continue
        best, second = p.scores[0], (p.scores[1] if len(p.scores) > 1 else ("", 0.0))
        pre = p.reason if _has_id(r) else "No ID on this lab line. "
        if best[1] >= 0.7 and best[1] - second[1] >= 0.25:
            if best[0] in claimed:
                p.reason = (f"{pre}The description matches {best[0]} ({pct(best[1])}), but that sample "
                            f"is already linked by ID to row {claimed[best[0]] + 1}. No link proposed.")
                p.flags.append(f"row:{p.index}:collision")
                continue
            why = _unregistered_code(r.raw_id, best[0], prefixes) if _has_id(r) else None
            if why:
                p.reason = (f"{pre}{why} The description fits {best[0]} ({pct(best[1])}), but the ID "
                            "and the description disagree, so no link is proposed.")
                p.alts = [best]
                p.flags.append(f"row:{p.index}:unregistered")
                continue
            p.status, p.sample_id, p.confidence = "propose", best[0], "low"
            p.reason = (f"{pre}Matched on description only: {best[0]} ({pct(best[1])}, next best "
                        f"{pct(second[1])}). Low confidence, inspector must confirm.")
            claimed[best[0]] = p.index
        elif best[1] >= 0.7:
            p.reason = (f"{pre}Two or more samples fit the description equally "
                        f"({' and '.join(x[0] for x in p.scores[:2])}). No link proposed.")
            p.alts = p.scores[:2]
            p.flags.append(f"row:{p.index}:ambiguous")
        else:
            p.reason = f"{pre}No sample in the register fits the description well enough. No link proposed."
        # same rule B as above, also when the description did not point anywhere,
        # so a later step (the AI) cannot link an unregistered code either
        lab = code_parts(r.raw_id) if p.status == "none" and _has_id(r) else None
        if lab and std_prefix(lab[0]) in prefixes:
            p.reason += f" The register uses {lab[0]} codes, so this looks like a sample that was not registered."
            p.flags.append(f"row:{p.index}:unregistered")

    header_flags: List[str] = []
    hp = head.get("project")
    if hp and hp != project:
        swapped = sorted(hp) == sorted(project)
        header_flags.append(f"Report header says project {hp}, the case is {project}." +
                            (" Looks like swapped characters." if swapped else ""))
    return LinkRun(head=head, proposals=props, header_flags=header_flags)


def samples_without_proposal(register: List[Sample], run: LinkRun) -> List[Sample]:
    linked = {p.sample_id for p in run.proposals if p.status == "propose"}
    return [s for s in register if s.id not in linked]
