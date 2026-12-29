"""Read lab results into IHM terms: which substance, above or below the threshold, Table A or B.

Everything here is a PROPOSAL for the inspector. The thresholds live in
thresholds.json and are marked "to confirm by RVL". When a result cannot be
read with certainty, the finding says so instead of guessing.
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Optional

THRESHOLDS = Path(__file__).resolve().parent / "thresholds.json"

# How each substance is written in a lab result or analysis name.
NAMES = {
    "asbestos": r"asbest|chrysotil|amosit|crocidolit|tremolit|actinolit|anthophyllit",
    "pcb": r"\bPCBs?\b",
    "ods": r"\bODS\b|\bH?CFC|halon",
    "tbt": r"\bTBT\b|organotin|tributyltin",
    "cybutryne": r"cybutryn|irgarol",                     # anti-fouling biocide, Table A-4 (MEPC.379(80))
    "pfos": r"\bPFOS\b",
    "cd": r"\bCd\b|cadmium",
    "cr6": r"Cr\s*\(?VI\)?|CrVI|Cr6|chroo?m\w*[- ]?6|chroo?m\w*\s*\(?\s*VI\b|hexavalent",   # Dutch: Chroom-6
    # Total chromium (Dutch: chroom totaal). After cr6, so a line naming both counts as chromium-6. Chunk B, 29 Dec.
    "cr": r"(?<!hexavalent )(?<!zeswaardig )\bchroo?m(?:ium)?\b(?![\s-]*(?:6|vi)\b)(?!\s*\(\s*vi)"
          r"|\bcr\b(?!\s*\(?\s*vi\b|[\s-]?6\b)",
    "pb": r"\bPb\b|\blead\b|\blood\b",                       # Dutch: lood
    "hg": r"\bHg\b|mercury|\bkwik\b",                      # Dutch: kwik
    "hbcdd": r"HBCDD?",
    "radio": r"radioactiv",
    "pah": r"\bPAH\b|\bPAK\b|poly-?\s?aromati|polycyclic aromatic",   # not an IHM substance: no table
    # R7: the other groups of Rolf's sample report (2.3.9-2.3.15). Thresholds in thresholds.json, to confirm.
    "pbb": r"\bPBBs?\b|polybrominated biphenyl",
    "pbde": r"\bPBDEs?\b|polybrominated diphenyl",
    "sccp": r"\bSCCPs?\b|short[- ]chain chlorinated",
    "pcn": r"\bPCNs?\b|polychlorinated naphthalen",
    "pfas": r"\bPFAS\b|polyfluoroalkyl",
    "refrigerant": r"\bHFCs?\b|\bR-?(?:134a|404A|407C|410A|507A?)\b",
}
# Sample code prefixes RVL uses, as a hint when the result itself names no substance.
# AF (anti-fouling) is deliberately absent: it can be TBT or cybutryne, so the lab result must say which.
PREFIX_HINT = {"M": "asbestos", "MM": "asbestos", "KM": "asbestos", "PBS": "pcb", "SS": "pcb", "OS": "pcb",
               "ODS": "ods", "PFOS": "pfos", "HBCDD": "hbcdd", "CH6": "cr6", "CR6": "cr6",
               "TBT": "tbt", "PBB": "pbb", "PBDE": "pbde", "SCCP": "sccp", "PCN": "pcn",
               "PFAS": "pfas", "REF": "refrigerant"}
# A result that names its own substance, e.g. "Zink (Zn) 18000 mg/kg". When that substance is not in
# NAMES, it must not be guessed from the method or the sample code: zinc is not chromium-6.
NAMED_SUBSTANCE = re.compile(r"[A-Za-z]{3,}\s*\([A-Z][a-z]?\)")
# "n.d." only as a word of its own: inside "and", "found" or "aangetoond" it is not a result (bug of 8 Dec 2026).
NOT_DETECTED = re.compile(r"not\s+detected|\bno\s+(?:\w+\s+)?detected|niet\s+aangetoond|niet\s+gedetecteerd"
                          r"|\bn\.?d\.?(?![a-z0-9])|none\s+detected|\babsent\b", re.I)
DETECTED = re.compile(r"detected|present|positive", re.I)
VALUE = re.compile(r"(<|≤|>|≥)?\s*(\d[\d.,]*)(?:\s*[–-]\s*(\d[\d.,]*))?\s*(%|mg/kg|ppm)", re.I)

# Sections 2.3.x of the RVL IHM template, in their fixed order, and which substances go in each.
SECTIONS_2_3 = [
    ("2.3.1", "Asbestos", ["asbestos"]),
    ("2.3.2", "PCB's", ["pcb"]),
    ("2.3.3", "Ozone Depleting Substances (ODS)", ["ods"]),
    ("2.3.4", "PFOS", ["pfos"]),
    ("2.3.5", "HBCDD", ["hbcdd"]),
    ("2.3.6", "Heavy metals (Lead - Pb + Chromium - Cr + Cadmium - Cd)", ["pb", "cr6", "cr", "cd", "hg"]),
    ("2.3.7", "Radioactive Materials", ["radio"]),
    ("2.3.x", "Other substances (not a section in the template)",
     ["tbt", "cybutryne", "pah", "pbb", "pbde", "sccp", "pcn", "pfas", "refrigerant", None]),
]
# The fixed lines of Table A (Table 15) and Table B (Table 16) in the RVL IHM template.
# (label, table, substance keys, extra test on the source: None, "paint" or "battery")
TABLE_LINES = [
    ("A-1 Asbestos", "A", ["asbestos"], None),
    ("A-2 Polychlorinated Biphenyls (PCB)", "A", ["pcb"], None),
    ("A-3 Ozone Depleting Substances (ODS)", "A", ["ods"], None),
    ("A-4 Anti-fouling Systems Containing Organotin Compounds", "A", ["tbt", "cybutryne"], None),
    ("B1 Hexavalent Chromium, B2 Cadmium", "B", ["cr6", "cd"], None),
    ("B3 Lead – Paint", "B", ["pb"], "paint"),
    ("B3 Lead – Batteries", "B", ["pb"], "battery"),
    ("HBCDD", "B", ["hbcdd"], None),
    ("Radioactive Materials", "B", ["radio"], None),
    ("Mercury", "B", ["hg"], None),
]
BATTERY = re.compile(r"batter", re.I)

# ---------- Substance groups for the fieldwork tabs ----------
# The ONE mapping from a sample code to its group. Each prefix (in RVL's standard notation, after the
# linker's ALIASES: M -> MM, ZM -> HM, PAC -> PAH, CH6 -> CR6) names a substance key, and the section
# comes from section_2_3, the same function the export uses, so a tab and the report never disagree.
# prefix: (group, substance key or None, meaning)
PREFIX_GROUP = {
    "MM": ("asbestos", "asbestos", "asbestos, bulk sample"),
    "KM": ("asbestos", "asbestos", "asbestos, dust sample"),
    "PBS": ("pcb", "pcb", "PCB, bulk sample"),
    "SS": ("pcb", "pcb", "PCB, swipe sample"),
    "OS": ("pcb", "pcb", "PCB, oil sample"),
    "ODS": ("ods", "ods", "ozone depleting substances"),
    "PFOS": ("pfos", "pfos", "PFOS"),
    "PFAS": ("pfos", "pfos", "PFAS: reported under 2.3.4 PFOS until Rolf decides (question 17)"),
    "HBCDD": ("hbcdd", "hbcdd", "HBCDD"),
    "HM": ("metals", "pb", "heavy metals (zware metalen; older notation ZM)"),
    "CR6": ("metals", "cr6", "chromium-6 (older notation CH6)"),
    "NORM": ("radio", "radio", "naturally occurring radioactive material"),
    "PAH": ("other", "pah", "PAH (Dutch PAK; older notation PAC)"),
    "TBT": ("other", "tbt", "organotin, anti-fouling (Table A-4)"),
    "TPH": ("other", None, "total petroleum hydrocarbons"),
    "VOC": ("other", None, "volatile organic compounds"),
    "VI": ("other", None, "visual inspection, no lab sample"),
    "V": ("other", None, "visual registration, no lab sample (older notation, to check: Rolf question 14)"),
    "DR": ("other", None, "document review, no lab sample"),
    "EI": ("other", None, "equipment identification, no lab sample"),
    # R7: prefixes for the groups of Rolf's sample report. Their own sections exist only in the new report
    # layout (app/export_sources.py); the fieldwork tab stays Other. To confirm with Rolf (question 14).
    "AF": ("other", "tbt", "anti-fouling system"),
    "PBB": ("other", "pbb", "polybrominated biphenyls"),
    "PBDE": ("other", "pbde", "polybrominated diphenyl ethers"),
    "SCCP": ("other", "sccp", "short-chain chlorinated paraffins"),
    "PCN": ("other", "pcn", "polychlorinated naphthalenes"),
    "REF": ("other", "refrigerant", "refrigerant, not ozone depleting (HFC)"),
}
# The tabs, in order: (group, label, main prefix for a new sample, always shown)
GROUPS = [
    ("asbestos", "Asbestos", "MM", True),
    ("pcb", "PCB", "PBS", True),
    ("metals", "Heavy metals", "HM", True),
    ("ods", "ODS", "ODS", False),
    ("pfos", "PFOS / PFAS", "PFOS", False),
    ("hbcdd", "HBCDD", "HBCDD", False),
    ("radio", "Radioactive", "NORM", False),
    ("other", "Other", None, False),
]
GROUP_LABEL = {g: label for g, label, _, _ in GROUPS}


def _std_parts(code: str):
    """(prefix as written, standard prefix, number) or None. Parsing and aliases are the linker's own."""
    from ai.james_ai.linker import code_parts, std_prefix
    cp = code_parts(code or "")
    return (cp[0], std_prefix(cp[0]), int(cp[1])) if cp else None


def group_for_code(code: str) -> dict:
    """Which fieldwork tab and report section a sample code belongs to.

    A code whose prefix is not in PREFIX_GROUP goes to Other WITH a warning ('unknown'): a typo such
    as MI02 must not silently disappear from the asbestos tab. VI, DR, EI and V are known codes for an
    assessment without a lab sample, so they go to Other without a warning.
    """
    parts = _std_parts(code)
    known = parts and parts[1] in PREFIX_GROUP
    group, key, meaning = PREFIX_GROUP[parts[1]] if known else ("other", None, "")
    return {"key": group, "label": GROUP_LABEL[group], "section": section_2_3(key),
            "prefix": parts[1] if parts else "", "meaning": meaning, "unknown": not known}


def group_section(group: str) -> str:
    """The report section of a group, from its main prefix (Other: 2.3.x)."""
    main = next(m for g, _, m, _ in GROUPS if g == group)
    return section_2_3(PREFIX_GROUP[main][1] if main else None)


def next_code(codes: List[str], group: str, style: str = "MM-1") -> Optional[str]:
    """The next free code for a new sample in a group, in the style the project already uses:
    M03 after M02, PBS04 after PBS03, MM-6 after MM-5. An empty group starts in the house style:
    "MM-1" (Rolf, 6 Nov) or "MM01" (his sample report); a setting until he chooses (report_options.json
    code_style). Other has no main prefix, so the inspector types the code."""
    main = next(m for g, _, m, _ in GROUPS if g == group)
    if not main:
        return None
    same = [(p[2], c.strip()) for c in codes for p in [_std_parts(c)] if p and p[1] == main]
    if not same:
        return f"{main}01" if style == "MM01" else f"{main}-1"
    n, last = max(same)
    m = re.match(r"^(.*?)(\d+)$", last)
    digits = m.group(2)
    width = len(digits) if digits.startswith("0") and len(digits) > 1 else 1
    return m.group(1) + str(n + 1).zfill(width)


def section_2_3(key: Optional[str]) -> str:
    return next(no for no, _, keys in SECTIONS_2_3 if key in keys)


def table_line(key: str, material: str, part: str) -> Optional[str]:
    """The Table A/B line a finding counts towards, or None when the template has no line for it."""
    for label, _, keys, test in TABLE_LINES:
        if key not in keys:
            continue
        if test == "paint" and not PAINT.search(material or ""):
            continue
        if test == "battery" and not BATTERY.search(f"{material} {part}"):
            continue
        return label
    return None


# Part I lists of the IHM: I-1 paints and coatings, I-2 equipment and machinery, I-3 structure and hull.
PAINT = re.compile(r"paint|coating|primer|varnish|lacquer", re.I)
EQUIPMENT = re.compile(r"pump|transformer|cable|engine|motor|generator|compressor|valve|switchboard|"
                       r"boiler|cold room|refrigerat|freezer|air.?condition|radar|battery|fan", re.I)
PART_I = {"I-1": "Paints and Coating Systems", "I-2": "Equipment and Machinery", "I-3": "Structure and Hull"}


def load_thresholds(path: Path = THRESHOLDS) -> Dict[str, dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {s["key"]: s for s in data["substances"]}


AMBIGUOUS = re.compile(r"^[1-9]\d{0,2}[.,]\d{3}$")   # 1,400 is 1400 in English and 1.4 in Dutch; 0,010 is always 0.01


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _code_hint(code: str) -> Optional[str]:
    m = re.match(r"^([A-Za-z]+\d?)[\s-]*\d", (code or "").strip())
    if not m:
        return None
    p = m.group(1).upper()
    return PREFIX_HINT.get(p) or PREFIX_HINT.get(re.sub(r"\d$", "", p))


def findings(result: str, method: str = "", code: str = "", table: Optional[Dict[str, dict]] = None) -> List[dict]:
    """Split one lab result into findings, one per substance.

    'Cr(VI) 8 mg/kg; Pb 1,200 mg/kg' gives two findings. A result without a
    substance name ('85 mg/kg') takes it from the analysis method, then from the
    sample code prefix. Each finding has status above / at / below / unknown.
    """
    table = table or load_thresholds()
    out: List[dict] = []
    for seg in [x.strip() for x in re.split(r";", result or "") if x.strip()]:
        keys = [k for k, rx in NAMES.items() if re.search(rx, seg, re.I)]
        if not keys and not NAMED_SUBSTANCE.search(seg):
            keys = [k for k, rx in NAMES.items() if re.search(rx, method or "", re.I)][:1]
        if not keys and _code_hint(code) and not NAMED_SUBSTANCE.search(seg):
            keys = [_code_hint(code)]
        if not keys:
            out.append({"key": None, "name": "Unknown substance", "table": None, "status": "unknown",
                        "value": None, "unit": "", "text": seg,
                        "note": "The substance could not be read from the result. The inspector classifies it."})
            continue
        for k in keys[:1]:
            out.append(_judge(k, seg, table[k]))
    return out


TOTAL_CR_WITH_CR6 = "total chromium is a screening value: the chromium-6 result of this sample decides"
TOTAL_CR_ALONE = "total chromium without a chromium-6 result for this sample: the inspector decides"


def settle_total_chromium(finds: List[dict]) -> List[dict]:
    """Total chromium is not an IHM substance; chromium-6 is (Table B). Call this on all findings of ONE sample
    (or one source), across its lab lines. With a readable chromium-6 result, a total-chromium value becomes
    'info': shown in the lab table, never listed and never counted. Without one it stays 'unknown', so the
    inspector decides: a high total chromium alone must never make a source look 'not hazardous'."""
    has_cr6 = any(f.get("key") == "cr6" and f.get("status") in ("above", "at", "below") for f in finds)
    out = []
    for f in finds:
        if f.get("key") == "cr" and f.get("status") == "unknown":
            f = dict(f, status="info", note=TOTAL_CR_WITH_CR6) if has_cr6 else dict(f, note=TOTAL_CR_ALONE)
        out.append(f)
    return out


def _readings(s: str) -> set:
    """Every way a number can be read: '38,500' is 38.5 (Dutch) or 38500 (English)."""
    out = set()
    for txt in (s.replace(",", "."), s.replace(",", "").replace(".", "") if AMBIGUOUS.match(s) else None):
        try:
            out.add(float(txt)) if txt else None
        except ValueError:
            pass
    return out


def _from_percent(seg: str):
    """A % w/w value for a substance with a mg/kg threshold: 1 % = 10,000 mg/kg.

    Returns (sign, mg/kg, "mg/kg"), None when there is no clear % value, or "disagree" when the line also
    gives a mg/kg value that neither reading of matches. '38,500 mg/kg (3.85% w/w)' is clear: 38500."""
    found = list(VALUE.finditer(seg))
    pct = next((m for m in found if m.group(4) == "%" and not AMBIGUOUS.match(m.group(3) or m.group(2))), None)
    if pct is None:
        return None
    value = _num(pct.group(3) or pct.group(2)) * 10000
    for m in found:
        if m.group(4).lower() in ("mg/kg", "ppm"):
            if not any(abs(x - value) <= 0.01 * value for x in _readings(m.group(3) or m.group(2))):
                return "disagree"
    return pct.group(1), value, "mg/kg"


def _judge(key: str, seg: str, t: dict) -> dict:
    f = {"key": key, "name": t["name"], "table": t["table"], "value": None, "unit": t["unit"], "text": seg,
         "threshold": t["threshold"], "status": "unknown", "note": ""}
    if NOT_DETECTED.search(seg):
        f.update(status="below", note="not detected")
        return f
    via = _from_percent(seg) if t["unit"] == "mg/kg" else None
    if via == "disagree":
        f.update(note="the % and the mg/kg value on this line do not agree: the inspector reads the certificate")
        return f
    m = VALUE.search(seg)
    if m:
        sign, lo, hi, unit = m.group(1), m.group(2), m.group(3), m.group(4).lower().replace("ppm", "mg/kg")
        if via:
            sign, value, unit = via
        elif AMBIGUOUS.match(hi or lo):
            f.update(unit=unit, note=f"“{hi or lo}” can be read as thousands or as decimals: the inspector reads the certificate")
            return f
        else:
            value = _num(hi or lo)
        f.update(value=value, unit=unit)
        if sign in ("<", "≤"):
            f.update(status="below", note=f"below the detection limit ({seg})")
        elif t["table"] is None:            # not in IHM Table A or B (e.g. PAH): never listed by the app
            f.update(note="not in IHM Table A or B: the inspector decides how it is reported")
        elif t["threshold"] is None:
            f.update(status="above", note="no threshold: any detection is listed")
        elif unit != t["unit"]:
            f.update(note=f"unit {unit} differs from the threshold unit {t['unit']}: the inspector compares")
        elif value > t["threshold"]:
            f.update(status="above", note=f"above {t['threshold']:g} {t['unit']}")
        elif value == t["threshold"]:
            f.update(status="at", note=f"exactly on the threshold of {t['threshold']:g} {t['unit']}: inspector confirms")
        else:
            f.update(status="below", note=f"below {t['threshold']:g} {t['unit']}")
        return f
    if DETECTED.search(seg) or key == "asbestos":
        if t["detected_counts"]:
            f.update(status="above", note="detected")
        else:
            f.update(note="detected, but no value to compare with the threshold: the inspector decides")
    return f


# Chunk C (29 Dec, Tasnim with Rolf's examples): words that say what a material is attached to.
# Machinery -> I-2: Tasnim's list, plus the equipment words James already used (polystyrene panels on
# refrigeration equipment are I-2, Rolf). Structure -> I-3. Whole words, with a plural.
MACHINERY = re.compile(r"\b(?:exhausts?|pipes?|piping|engines?|generators?|pumps?|valves?|boilers?|flanges?|gaskets?|"
                       r"packings?|seals?|transformers?|cables?|motors?|compressors?|switchboards?|cold rooms?|"
                       r"refrigerat\w*|freezers?|air.?condition\w*|radars?|batter(?:y|ies)|fans?)\b", re.I)
STRUCTURE = re.compile(r"\b(?:bulkheads?|decks?|deckheads?|ceilings?|floors?|flooring|hull|walls?)\b", re.I)
TO_CONFIRM = "to confirm: I-2 or I-3?"


def _side(text: str) -> Optional[str]:
    """'I-2' or 'I-3' when the text has words of one kind only; None when it has both kinds or neither."""
    m, s = MACHINERY.search(text or ""), STRUCTURE.search(text or "")
    return None if bool(m) == bool(s) else ("I-2" if m else "I-3")


def part_i_proposal(material: str, part: str, location: str = "") -> Dict[str, object]:
    """Which Part I list a source goes on, whether James is sure, and why. A proposal: the inspector checks it.

    Paint, coatings and primers: I-1. Otherwise the application (part + material) decides: machinery words
    I-2, structure words I-3. Only when the application has both kinds of word or neither does the location
    decide, and the proposal is still marked 'to confirm' (Tasnim, 29 Dec: a penetration seal in an engine-room
    bulkhead could be I-3). When the location does not settle it either, James keeps its old guess, also 'to
    confirm'. Only an application with one clear kind of word is decided without 'to confirm'. Rolf's examples: flange gasket I-2, generator exhaust insulation I-2, bulkhead
    insulation, floor tiles and ceiling boards I-3, also in an engine room."""
    if PAINT.search(material or ""):
        return {"part": "I-1", "sure": True, "why": "paint or coating"}
    application = " ".join(x for x in (part, material) if x)
    side = _side(application)
    if side:
        return {"part": side, "sure": True, "why": f"the application ({application}) says {'machinery' if side == 'I-2' else 'structure'}"}
    side = _side(location)          # the room is weak evidence: it breaks the tie, but the inspector confirms
    if side:
        return {"part": side, "sure": False, "why": TO_CONFIRM,
                "basis": f"the location ({location}) suggests {'machinery' if side == 'I-2' else 'structure'}"}
    guess = "I-2" if EQUIPMENT.search(application) else "I-3"          # the rule before chunk C
    return {"part": guess, "sure": False, "why": TO_CONFIRM, "basis": "no clear word in the application or the location"}


def part_i(material: str, part: str, location: str = "") -> str:
    """The Part I list James proposes (see part_i_proposal for whether it is sure)."""
    return part_i_proposal(material, part, location)["part"]


# Sample type from the code family in the RVL Sample Identification Key.
SAMPLE_TYPES = {"KM": "Asbestos dust sample", "SS": "PCB surface wipe sample", "OS": "PCB oil sample",
                "V": "Visual registration", "VI": "Visual inspection; no material sample taken",
                "EI": "Equipment identification; no material sample taken",
                "DR": "Document review; no material sample taken"}


def sample_type(code: str) -> str:
    m = re.match(r"^([A-Za-z]+)", (code or "").strip())
    return SAMPLE_TYPES.get(m.group(1).upper(), "Bulk material sample") if m else "Bulk material sample"


def sum_quantities(qs: List[tuple]):
    """Add up source quantities for one Table A/B line. Only when every source has a number in the same unit.

    Returns (total, unit), or (None, "") when the inspector has to fill it in.
    """
    units = {(u or "").strip().lower() for _, u in qs}
    try:
        nums = [float(str(q).replace(",", ".")) for q, _ in qs]
    except ValueError:
        return None, ""
    if len(units) != 1 or "" in units:
        return None, ""
    total = sum(nums)
    return (int(total) if total == int(total) else round(total, 2)), units.pop()
