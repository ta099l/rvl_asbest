"""The report in the layout of Rolf's sample report (R5 and R6, 1 Dec 2026), built from the SOURCES.

Rolf's report is organised by source (bronblad): every source has one number, and that number returns in
the 2.3.x Source Records, the Part I tables I-1/I-2/I-3, Table 16, the restrictions and the appendices.
This module turns the source model (Service.source_model) into those parts. Styles are copied from RVL's
own template: a Source Record is built from the template's Source Record table and photo grid, a new table
from the template's Table 16. Nothing here decides anything: only inspector-approved results are in the
model, and every field the inspector left empty carries James's proposal (app/source_record.py).

Rolf's choices that are still open questions are settings in app/report_options.json (docs/real-report-gap.md §6):
- show_negative_sources (question 3): False = "not detected" sources are left out of 2.3 and Part I,
  as in his sample report; they stay in the certificate register (Appendix B).
"""
import re
from typing import Dict, List, Optional

from app import report_lang as L
from app.export_odt import (CELL, DASH, ROW, TABLE, ExportError, _cell_text, display_units, escape, fill_photo_grid,
                            photo_cell_widths)

SHOWN_KINDS = ("confirmed", "pchm", "open")
# A source's IHM reference -> its Table B line ("B-3"), from "... | IMO Table B-3" or the substance key.
TABLE_B = {"cd": "B-1", "cr6": "B-2", "pb": "B-3", "hg": "B-4", "pbb": "B-5", "pbde": "B-6", "pcn": "B-7",
           "radio": "B-8", "sccp": "B-9"}
SHORT = {"asbestos": "Asbestos", "pcb": "PCB", "ods": "ODS", "tbt": "TBT", "cybutryne": "Cybutryne", "pfos": "PFOS", "hbcdd": "HBCDD",
         "cd": "Cadmium (Cd)", "cr6": "Hexavalent Chromium (Cr VI)", "pb": "Lead (Pb)", "hg": "Mercury (Hg)",
         "radio": "Radioactive substances", "pah": "PAH", "pbb": "PBB", "pbde": "PBDE", "sccp": "SCCP",
         "pcn": "PCN", "pfas": "PFAS", "refrigerant": "Refrigerants (non-ODS)"}
SYMBOL = {"asbestos": "Asbestos", "pcb": "PCB", "ods": "ODS", "tbt": "TBT", "cybutryne": "Cybutryne", "pfos": "PFOS", "hbcdd": "HBCDD",
          "cd": "Cd", "cr6": "Cr(VI)", "pb": "Pb", "hg": "Hg", "radio": "Radioactive", "pah": "PAH", "pbb": "PBB",
          "pbde": "PBDE", "sccp": "SCCP", "pcn": "PCN", "pfas": "PFAS", "refrigerant": "Refrigerant"}
FIBRES = re.compile(r"chrysotile|amosite|crocidolite|tremolite|actinolite|anthophyllite", re.I)


# ---------- small text helpers ----------
def format_result(result: str, lang: str = "en") -> str:
    """Write a lab value the way Rolf does: a thousands separator in whole numbers of 1000 or more
    (1400 mg/kg -> 1,400 mg/kg). A value that is already written with a separator is left alone:
    '1,400' could be 1400 or 1.4, and James never guesses that (app/ihm.py AMBIGUOUS).
    In a Dutch report no separator is added: '1,400' reads as 1.4 in Dutch, so 1400 stays 1400."""
    if L.norm(lang) == "nl":
        return result or ""
    return re.sub(r"(?<![\d.,])(\d{4,})(?![\d.,])(?=\s*(?:mg/kg|ppm|%))",
                  lambda m: f"{int(m.group(1)):,}", result or "")


def analysis_line(method: str, result: str, lang: str = "en") -> str:
    return " | ".join(x for x in ((method or "").strip(), format_result(result, lang).strip()) if x)


def finding_word(src: dict, lang: str = "en") -> str:
    return L.value(_finding_word(src), lang)


def _finding_word(src: dict) -> str:
    """The short finding after the code in the Part I remarks: 'Chrysotile detected', 'Lead detected'."""
    if src["kind"] == "pchm":
        return "PCHM, not sampled"
    texts = " ".join(f.get("text", "") for f in src["findings"])
    fibres = list(dict.fromkeys(m.group(0).capitalize() for m in FIBRES.finditer(texts)))
    if fibres:
        return " + ".join(fibres) + " detected"
    keys = [f["key"] for f in src["findings"] if f.get("key") and f.get("status") in ("above", "at", "unknown")]
    if keys:
        return " + ".join(dict.fromkeys(SYMBOL.get(k, k) for k in keys)) + " detected"
    return src["fields"].get("identification_status") or "identified"


def ref_code(src: dict, lang: str = "en") -> str:
    """The code a source is known by in the tables: its first sample, else its visual reference (V01)."""
    if src["samples"]:
        return src["samples"][0]["code"]
    vis = (src["fields"].get("visual_reference") or "").strip()
    return re.split(r"\s+[–-]\s+|\s", vis)[0] if vis else f"{L.t('Source', lang)} {src['display_no']}"


def table_b_lines(src: dict) -> List[str]:
    """Every Table B line a source belongs to. Paint with lead, cadmium and chromium-6 is on B-1, B-2 and B-3,
    each with the source's full quantity (normal IHM practice; question for Rolf). Chunk B, 29 Dec: before,
    only the first line was used, so cadmium and chromium-6 were missing from Table 16."""
    found = [f"B-{n}" for n in re.findall(r"\bB-?(\d)\b", src["fields"].get("ihm_reference") or "")]
    found = found or [TABLE_B[f["key"]] for f in src["findings"]
                      if f.get("key") in TABLE_B and f.get("status") in ("above", "at")]
    return list(dict.fromkeys(found))


def table_b_line(src: dict) -> Optional[str]:
    lines = table_b_lines(src)
    return lines[0] if lines else None


def shown(model: List[dict], options: Dict[str, bool]) -> List[dict]:
    """The sources the report lists: confirmed and PCHM, and open ones that have an approved result still to be
    classified. A source with no approved result yet is not reported (the link check lists it instead)."""
    keep = SHOWN_KINDS + (("negative",) if options.get("show_negative_sources") else ())
    return [s for s in model if s["kind"] in keep and (s["kind"] != "open" or s["lab"])]


def by_number(sources: List[dict]) -> List[dict]:
    return sorted(sources, key=lambda s: (int(s["display_no"]) if s["display_no"].isdigit() else 10 ** 6, s["no"]))


# ---------- the 15 sections of Rolf's sample report (R7) ----------
# (number, heading, substance keys). The template has 2.3.1-2.3.7; 2.3.8-2.3.15 are copies of 2.3.7.
ROLF_SECTIONS = [
    ("2.3.1", None, ["asbestos"]),                    # None: keep the template's heading as it is
    ("2.3.2", "Polychlorinated Biphenyls (PCB)", ["pcb"]),
    ("2.3.3", None, ["ods"]),
    ("2.3.4", "Perfluorooctane Sulfonate (PFOS)", ["pfos"]),
    ("2.3.5", "Hexabromocyclododecane (HBCDD)", ["hbcdd"]),
    ("2.3.6", None, ["pb", "cr6", "cd", "hg"]),
    ("2.3.7", None, ["radio"]),
    ("2.3.8", "Anti-fouling Systems", ["tbt", "cybutryne"]),
    ("2.3.9", "Polybrominated Biphenyls (PBB)", ["pbb"]),
    ("2.3.10", "Polybrominated Diphenyl Ethers (PBDE)", ["pbde"]),
    ("2.3.11", "Short-Chain Chlorinated Paraffins (SCCP)", ["sccp"]),
    ("2.3.12", "Polychlorinated Naphthalenes (PCN)", ["pcn"]),
    ("2.3.13", "Polycyclic Aromatic Hydrocarbons (PAH)", ["pah"]),
    ("2.3.14", "Per- and Polyfluoroalkyl Substances (PFAS)", ["pfas"]),
    ("2.3.15", "Refrigerants (Non-ODS)", ["refrigerant"]),
]
OTHER_NO, OTHER_TITLE = "2.3.16", "Other Substances"
KEY_SECTION = {k: no for no, _, keys in ROLF_SECTIONS for k in keys}
# A prefix that names its own group, also when the result says nothing (PFAS-1, AF-1, REF-1, ...).
PREFIX_SECTION = {"PFAS": "2.3.14", "AF": "2.3.8", "TBT": "2.3.8", "PBB": "2.3.9", "PBDE": "2.3.10",
                  "SCCP": "2.3.11", "PCN": "2.3.12", "PAH": "2.3.13", "REF": "2.3.15"}
# One plain sentence under each copied heading. Wording to confirm with Rolf.
INTRO = {"2.3.8": "This section lists the anti-fouling systems assessed during the survey, including organotin "
                  "compounds (TBT).",
         "2.3.15": "This section lists refrigerants that do not deplete the ozone layer (for example HFCs) "
                   "identified during the survey.",
         OTHER_NO: "This section lists sources of substances that have no section of their own in this report."}
EMPTY_SECTION = "No sources of this group were identified during the survey."
# Chunk D (29 Dec): three states per substance, in Rolf's own terms (template 5.1: "not identified, not
# investigated or classified as PCHM shall be distinguished"). The sentences are TO CONFIRM BY ROLF.
NOT_IDENTIFIED, NOT_INVESTIGATED = "not identified", "not investigated"
INVESTIGATION_NOTE = "Not investigated: no sample or assessment was made for this substance; it may still be present."
IDENTIFIED_NOTE = ("Not identified: not found in the materials that were sampled or assessed; materials that were not "
                   "examined may still contain it.")                    # TO CONFIRM BY ROLF (Tasnim, 29 Dec)
TABLE_B_NOT_INVESTIGATED = "Table B substances: not investigated."
TABLE_B_NONE_CONFIRMED = "No confirmed Table B materials among the substances investigated (see 2.3)."


def _assessed_keys(src: dict) -> List[str]:
    """The substances a source was assessed for WITHOUT a lab result (VI, DR, EI, or the inspector's own
    assessment): those its hazardous material names, else the one substance of its section. A section with
    several substances (heavy metals) and no named material gives none: James does not guess which."""
    from app.ihm import NAMES
    text = src["fields"].get("hazardous_material") or ""
    keys = [k for k, rx in NAMES.items() if k in KEY_SECTION and re.search(rx, text, re.I)]
    if keys:
        return keys
    own = next((ks for no, _, ks in ROLF_SECTIONS if no == rolf_section(src)), [])
    return list(own) if len(own) == 1 else []


def substance_states(model: List[dict]) -> Dict[str, Optional[str]]:
    """Per substance of Rolf's 2.3 sections: 'identified', 'not identified', 'not investigated', or None.

    Investigated = an approved lab result for THAT substance (any value), or a source assessed for it without
    a lab. A registered sample or a lab line still waiting is not an investigation (Tasnim, 17 Dec).
    'not identified' only when every result for it is below the limit or not detected. A substance with any
    PCHM source (suspected, not confirmed) gets None: no status line, its PCHM record speaks (Tasnim, 29 Dec).
    Results the inspector still has to classify also give None."""
    results: Dict[str, List[str]] = {}
    pchm = set()
    for src in model:
        if src["kind"] == "pchm":
            pchm.update(next((ks for no, _, ks in ROLF_SECTIONS if no == rolf_section(src)), []))
            continue
        for f in src["findings"]:
            if f.get("key") in KEY_SECTION:
                results.setdefault(f["key"], []).append(f.get("status"))
        if not src["findings"] and src["kind"] in ("confirmed", "negative"):
            for k in _assessed_keys(src):
                results.setdefault(k, []).append("above" if src["kind"] == "confirmed" else "below")
    out: Dict[str, Optional[str]] = {}
    for k in KEY_SECTION:
        got = results.get(k, [])
        if k in pchm:
            out[k] = None
        elif not got:
            out[k] = NOT_INVESTIGATED
        elif any(x in ("above", "at") for x in got):
            out[k] = "identified"
        elif all(x == "below" for x in got):
            out[k] = NOT_IDENTIFIED
        else:
            out[k] = None
    return out


def state_lines(section_no: str, states: Dict[str, Optional[str]], lang: str = "en") -> List[str]:
    """'Lead (Pb): not identified.' / 'Mercury (Hg): not investigated.' for the substances of one section."""
    keys = next((ks for no, _, ks in ROLF_SECTIONS if no == section_no), [])
    return [f"{L.value(SHORT.get(k, k), lang)}: {L.t(states[k], lang)}." for k in keys
            if states.get(k) in (NOT_IDENTIFIED, NOT_INVESTIGATED)]


def add_investigation_note(xml: str, para: str) -> str:
    """The explanation line(s) right under the 2.3 title (or, if that title was renamed, before the first 2.3.x)."""
    for m in MARK.finditer(xml):
        if "<text:a " in m.group(2) or "<text:tab" in m.group(2):
            continue
        if re.match(r"2\.3(?![.\d])", re.sub(r"<[^>]+>", "", m.group(2)).strip()):
            return xml[:m.end()] + para + xml[m.end():]
    first = next(section_marks(xml), None)
    return xml[:first[0].start()] + para + xml[first[0].start():] if first else xml


def rolf_section(src: dict) -> str:
    """The 2.3.x section a source belongs to in Rolf's layout. In order: what the approved results found,
    the sample code, the hazardous material the inspector wrote, the fieldwork tab. Else 'Other'."""
    from app.ihm import NAMES, PREFIX_GROUP, _std_parts
    for f in src["findings"]:
        if f.get("key") in KEY_SECTION and f.get("status") in ("above", "at", "unknown"):
            return KEY_SECTION[f["key"]]
    for smp in src["samples"]:
        parts = _std_parts(smp.get("code") or "")
        if parts and parts[1] in PREFIX_SECTION:
            return PREFIX_SECTION[parts[1]]
        if parts and parts[1] in PREFIX_GROUP and PREFIX_GROUP[parts[1]][1] in KEY_SECTION:
            return KEY_SECTION[PREFIX_GROUP[parts[1]][1]]
    text = src["fields"].get("hazardous_material") or ""
    for key, rx in NAMES.items():
        if key in KEY_SECTION and re.search(rx, text, re.I):
            return KEY_SECTION[key]
    old = src.get("section") or ""
    return old if old in {no for no, _, _ in ROLF_SECTIONS} else OTHER_NO


def _heading_spans(xml: str, number: str):
    """Real headings (<text:h>, not the table of contents) whose text starts with this number."""
    for m in re.finditer(r"<text:h(?:\s[^>]*[^/])?>(.*?)</text:h>", xml, re.S):
        text = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if re.match(re.escape(number) + r"(?!\d)", text):
            yield m


MARK = re.compile(r"<text:(h|p)(?:\s[^>]*[^/])?>((?:(?!</text:\1>).)*)</text:\1>", re.S)


def section_marks(xml: str, start: int = 0, end: Optional[int] = None):
    """(match, number) of every 2.3.x title: a heading, or a plain paragraph as in the Dutch template.
    The table of contents (links and tabs) is not a title."""
    for m in MARK.finditer(xml, start, len(xml) if end is None else end):
        if "<text:a " in m.group(2) or "<text:tab" in m.group(2):
            continue
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        n = re.match(r"(2\.3\.\d+)(?!\d)", text)
        if n:
            yield m, n.group(1)


def _section_title(xml: str, number: str):
    """The title (heading or paragraph) of section <number>, the last one if the template has two."""
    found = [m for m, no in section_marks(xml) if no == number]
    return found[-1] if found else None


def _set_heading(xml: str, number: str, title: str) -> str:
    """Writes '<number> <title>' as a real heading. Some 2.3.x titles in the template are plain paragraphs
    (2.3.2, 2.3.4, 2.3.5); those become a heading in the style of the 2.3.3 heading, as in Rolf's report."""
    m = next(_heading_spans(xml, number), None)
    if m:
        keep = re.findall(r"<text:bookmark(?:-start|-end)? [^>]*/>", m.group(1))     # table of contents links
        open_tag = m.group(0)[:m.start(1) - m.start(0)]
        return xml[:m.start()] + open_tag + "".join(keep) + escape(f"{number} {title}") + "</text:h>" + xml[m.end():]
    paras = [p for p in re.finditer(r"<text:p(?:\s[^>]*[^/])?>((?:(?!</text:p>).)*)</text:p>", xml, re.S)
             if "<text:a " not in p.group(1) and "<text:tab" not in p.group(1)          # not the table of contents
             and re.match(re.escape(number) + r"(?!\d)", re.sub(r"<[^>]+>", "", p.group(1)).strip())]
    model = next(_heading_spans(xml, "2.3.3"), None) or next(_heading_spans(xml, "2.3.7"), None)
    if not paras or not model:
        return xml
    m = paras[-1]
    h_open = re.match(r"<text:h[^>]*>", model.group(0)).group(0)
    return xml[:m.start()] + h_open + escape(f"{number} {title}") + "</text:h>" + xml[m.end():]


def add_rolf_sections(xml: str, with_other: bool, lang: str = "en") -> str:
    """Gives 2.3 the 15 sections of Rolf's sample report: renames 2.3.2/2.3.4/2.3.5 as he writes them and
    copies 2.3.7 (title up to its photo grid) as 2.3.8-2.3.15, plus 2.3.16 Other when a source fits none.
    The copies hold the template's placeholders and tables, so fill_sections fills them like the others.
    In a Dutch report Rolf's own Dutch titles stay as they are. No 2.3.7 or no photo grid after it: an error."""
    nl = L.norm(lang) == "nl"
    if not nl:
        for no, title, _ in ROLF_SECTIONS[:7]:
            if title:
                xml = _set_heading(xml, no, title)
    head = _section_title(xml, "2.3.7")
    photos = [m for m in TABLE.finditer(xml) if "Foto" in m.group(0)]
    if not head or not photos or photos[-1].end() <= head.start():
        raise ExportError("The template has no section 2.3.7 with a photo grid, so James cannot add sections "
                          "2.3.8 to 2.3.16. Check the template: nothing was exported.")
    end = photos[-1].end()
    block = xml[head.start():end]
    body = block[block.find("<table:table "):]
    style = re.search(r'<text:p text:style-name="([^"]+)"', block[len(head.group(0)):])
    p_open = f'<text:p text:style-name="{style.group(1)}">' if style else "<text:p>"
    tag = head.group(1)
    t_open = re.match(r"<text:[hp][^>]*>", block).group(0)
    extra = [(no, title) for no, title, _ in ROLF_SECTIONS[7:]] + ([(OTHER_NO, OTHER_TITLE)] if with_other else [])
    copies = []
    for no, title in extra:
        if nl:
            title = L.SECTION_TITLES_NL[no]
            intro = L.INTRO_NL.get(no, f"Onderstaand overzicht bevat de aangetroffen bronnen van {title.lower()}.")
        else:
            intro = INTRO.get(no, f"This section lists the sources of {title} identified during the survey.")
        part = body.replace("Radioactive Materials", title)
        part = re.sub(r"<text:bookmark(?:-start|-end)? [^>]*/>", "", part)
        part = re.sub(r'table:name="([^"]+)"', lambda m: f'table:name="{m.group(1)}_{no.replace(".", "_")}"', part)
        copies.append(t_open + escape(f"{no} {title}") + f"</text:{tag}>" + p_open + escape(intro) + "</text:p>" + part)
    return xml[:end] + "".join(copies) + xml[end:]


# Appendix titles as Rolf writes them. Replaced everywhere, so the table of contents keeps matching.
APPENDIX_TITLES = [("Locations of the various sources", "Locations of hazardous material sources"),
                   ("Certificates of various sample analysis", "Laboratory analysis certificates"),
                   ("Accreditation/certification certificates", "Accreditation and certification documentation")]


def rename_appendices(xml: str, lang: str = "en") -> str:
    if L.norm(lang) == "nl":                 # Rolf's Dutch appendix titles stay as he wrote them
        return xml
    for old, new in APPENDIX_TITLES:
        xml = xml.replace(old, new)
    # "Appendix A. Locations" -> "Appendix A Locations" (A, B and D; Rolf keeps the dot in C and E)
    return re.sub(r"(<text:h[^>]*>(?:<[^>]+>)*Appendix [ABD])\.\s*", r"\1 ", xml)


# ---------- the Source Record ----------
def record_rows(src: dict, lang: str = "en") -> List[tuple]:
    """(label, value) in the order of Rolf's Source Record. Optional rows only when they have a value.
    Labels and James's fixed choices follow the report's language; what the inspector typed stays as typed."""
    f = src["fields"]
    smp = src["samples"]
    v = lambda x: L.value(x, lang)
    ref = " | ".join(x for x in (f.get("ihm_part"), v(f.get("ihm_reference"))) if x)
    where = "; ".join(dict.fromkeys(" / ".join(x for x in (s.get("deck"), s.get("location")) if x) for s in smp)) or DASH
    refs = [f"{s['code']} | {v(s['type'])}" for s in smp] or [f.get("visual_reference") or DASH]
    analysis = [analysis_line(x["method"], x["result"], lang) for x in src["lab"]]
    if not analysis:
        analysis = [v("Not applicable") + " | " + v("Not analysed — PCHM") if src["kind"] == "pchm" else v("Not applicable")]
    qty = display_units(" ".join(x for x in (f.get("quantity"), f.get("unit")) if x)) or v("To be determined")
    cond = " / ".join(x for x in (v(f.get("condition")), v(f.get("accessibility"))) if x) or DASH
    rows = [("IHM category / reference", ref or DASH),
            ("Hazardous material", v(f.get("hazardous_material"))),
            ("Deck level / location", where),
            ("Material / use", f.get("description") or DASH),
            ("Identification method", v(f.get("identification_method")) or DASH),
            ("Sample / visual reference", "; ".join(refs)),
            ("Laboratory certificate", ", ".join(src["certificates"]) or v("Not applicable")),
            ("Analysis method / result", "; ".join(analysis)),
            # E-fix (29 Dec): the lab's own remark on a line ("sample too small"), only when there is one
            ("Laboratory remarks", "; ".join(dict.fromkeys(r for r in ((x.get("remarks") or "").strip() for x in src["lab"])
                                                       if r and r not in ("-", "–", "—")))),
            ("Reporting limit", f.get("reporting_limit")),
            ("Identification status", v(f.get("identification_status")) or DASH),
            ("Estimated quantity", qty),
            ("Condition / accessibility", cond),
            ("Drawing reference", f.get("drawing") or v("To be assigned"))]
    return [(L.t(k, lang), x) for k, x in rows if x]


def photo_items(src: dict, lang: str = "en") -> List[dict]:
    """Photos with a file, in upload order: the first is the Overview, then Detail, Detail 2 ..."""
    out = []
    for i, p in enumerate(x for x in src["photos"] if x.get("file")):
        role = L.t("Overview", lang) if i == 0 else "Detail" if i == 1 else f"Detail {i}"
        out.append({**p, "caption": f"{role} | {p.get('sample') or ref_code(src, lang)}"})
    return out


# The template's own Source Record heading is a plain paragraph, so it printed like body text. These two styles
# make "Source 01 – …" and its sub-headings bold and keep them on the same page as what follows.
HEAD_STYLE = {4: "JamesSourceH4", 5: "JamesSourceH5"}
_HEAD_STYLES = "".join(
    f'<style:style style:name="{name}" style:family="paragraph" style:parent-style-name="Standaard">'
    f'<style:paragraph-properties fo:margin-top="{top}in" fo:margin-bottom="0.06in" fo:keep-with-next="always"/>'
    f'<style:text-properties style:font-name="Arial" fo:font-size="{size}pt" fo:font-weight="bold" '
    f'style:font-weight-complex="bold"/></style:style>'
    for name, size, top in (("JamesSourceH4", 11, 0.25), ("JamesSourceH5", 10, 0.12)))


def add_heading_styles(xml: str) -> str:
    """Adds the two heading styles once; safe to call twice."""
    if "JamesSourceH4" in xml or "</office:automatic-styles>" not in xml:
        return xml
    return xml.replace("</office:automatic-styles>", _HEAD_STYLES + "</office:automatic-styles>", 1)


class Prototypes:
    """The pieces of RVL's template a Source Record is built from, taken once from the first 2.3.x block."""

    def __init__(self, content: str):
        rec = next((m for m in TABLE.finditer(content) if "&lt;source_description&gt;" in m.group(0)), None)
        self.ok = rec is not None
        if not self.ok:
            return
        head = content.rfind("&lt;source_number&gt;", 0, rec.start())
        pstart = max(content.rfind("<text:p ", 0, head), content.rfind("<text:h ", 0, head))
        tag = re.match(r"<(text:[ph])((?: [^>]*)?)>", content[pstart:])
        self.head_tag, self.head_attrs = tag.group(1), tag.group(2)
        self.record = rec.group(0)
        grid = next((m for m in TABLE.finditer(content, rec.end()) if "Foto" in m.group(0)), None)
        # the caption cell reads "Foto <text:s/>| <samplenumber>"; Rolf's caption is given whole ("Overview | MM01")
        self.grid = (re.sub(r"Foto\s*(?:<text:s/>)?\s*\|\s*(&lt;samplenumber&gt;)", r"\1", grid.group(0))
                     if grid else None)
        rows = list(ROW.finditer(self.record))
        self.row = next(r.group(0) for r in rows if "&lt;source_description&gt;" in r.group(0))
        self.prefix = self.record[:rows[1].start()] if len(rows) > 1 else self.record[:rows[0].end()]
        self.suffix = self.record[rows[-1].end():]
        value_p = re.search(r"<text:p( [^>]*)?>(?:(?!</text:p>).)*&lt;source_description&gt;", self.record, re.S)
        self.body_attrs = (value_p.group(1) or "").rstrip("/").rstrip() if value_p else ""
        self.content = content

    def heading(self, text: str, level: int = 4) -> str:
        """A real heading (it also shows in the table of contents), in the style of the template's
        Source Record heading, as Rolf's report has 'Source 07 – …' and 'Photographic Record' as headings."""
        return f'<text:h text:style-name="{HEAD_STYLE[level]}" text:outline-level="{level}">{escape(text)}</text:h>'

    def para(self, text: str) -> str:
        return f"<text:p{self.body_attrs}>{escape(text)}</text:p>"

    def table(self, rows: List[tuple], name: str) -> str:
        built = []
        for label, value in rows:
            cells = list(CELL.finditer(self.row))
            out, pos = [], 0
            for i, c in enumerate(cells):
                text = label if i == 0 else value if i == 1 else ""
                out.append(self.row[pos:c.start()] + _cell_text(c.group(0), text))
                pos = c.end()
            built.append("".join(out) + self.row[pos:])
        t = self.prefix + "".join(built) + self.suffix
        t = re.sub(r'table:name="[^"]*"', f'table:name="{name}"', t, count=1)
        return re.sub(r"<text:bookmark(?:-start|-end)? [^>]*/>", "", t)


def source_heading(src: dict, lang: str = "en") -> str:
    title = src["fields"].get("application") or ""
    return f"{L.t('Source', lang)} {src['display_no']}" + (f" – {title}" if title else "")


def source_block(src: dict, proto: Prototypes, pictures: Dict[str, str], counter: List[int], lang: str = "en") -> str:
    """One Source Record as in Rolf's report: heading, field table, conclusions, photographic record."""
    n = src["display_no"]
    out = [proto.heading(source_heading(src, lang)),
           proto.table(record_rows(src, lang), f"SourceRecord{n}_{src['no']}")]
    conclusion = L.conclusion((src["fields"].get("conclusion") or "").strip(), lang)
    if conclusion:
        out += [proto.heading(L.t("Conclusions and Recommendations", lang), 5), proto.para(conclusion)]
    out.append(proto.heading(L.t("Photographic Record", lang), 5))
    photos = photo_items(src, lang)
    if photos and proto.grid:
        grid = re.sub(r'table:name="([^"]*)"', f'table:name="Photos{n}_{src["no"]}"', proto.grid, count=1)
        out.append(fill_photo_grid(grid, photos, photo_cell_widths(proto.content, grid), pictures, counter))
    else:
        note = (src["fields"].get("photo_note") or "").strip() or L.t("No photographs available.", lang)
        out.append(proto.para(note))
    return "".join(out)


def fill_sections(xml: str, model: List[dict], options: Dict[str, bool], pictures: Dict[str, str],
                  lang: str = "en") -> str:
    """Every 2.3.x section: its title and introduction stay; the template's tables and placeholders in it are
    replaced by one Source Record per source of that section, in source-number order.

    A section is recognised by its NUMBER (2.3.2), in the text before its tables, so the words of the title
    (English or Dutch) do not matter. A source whose section is not in the template stops the export with a
    message: a source is never dropped without a word."""
    proto = Prototypes(xml)
    if not proto.ok:
        raise ExportError("The template has no Source Record table (with <source_description>): nothing was exported.")
    xml = add_heading_styles(xml)
    tables = list(TABLE.finditer(xml))
    is_photo = ["Foto" in m.group(0) for m in tables]
    is_sec = [("&lt;sampleno&gt;" in m.group(0) or "&lt;deck_level&gt;" in m.group(0)
               or "&lt;certificatenumber&gt;" in m.group(0) or "&lt;source_description&gt;" in m.group(0)
               or is_photo[i]) for i, m in enumerate(tables)]
    first = next((i for i, x in enumerate(is_sec) if x), None)
    last = max((i for i, x in enumerate(is_photo) if x), default=-1)
    if first is None or last < first:
        raise ExportError("The template has no 2.3 sections with a photo grid: nothing was exported.")
    keep = by_number(shown(model, options))
    states = substance_states(model)
    any_not_investigated = any_not_identified = False
    counter = [0]
    found, unnumbered = [], 0
    out, pos, chunk, chunk_start = [], 0, [], None
    for i, m in enumerate(tables):
        if first <= i <= last:
            if chunk_start is None:
                chunk_start = pos
            chunk += [xml[pos:m.start()], m.group(0)]
            pos = m.end()
            if is_photo[i]:
                text = "".join(chunk)
                cut = _cut(text)
                marks = [no for _, no in section_marks(xml, chunk_start, chunk_start + cut)]
                if not marks:                       # noted, and reported below together with the sources it hides
                    unnumbered += 1
                    out.append(text)
                    chunk, chunk_start = [], None
                    continue
                no = marks[-1]
                found.append(no)
                mine = [s for s in keep if rolf_section(s) == no]
                lines = state_lines(no, states, lang)       # chunk D: not identified / not investigated
                mine_keys = next((ks for n, _, ks in ROLF_SECTIONS if n == no), [])
                any_not_investigated = any_not_investigated or any(states.get(k) == NOT_INVESTIGATED for k in mine_keys)
                any_not_identified = any_not_identified or any(states.get(k) == NOT_IDENTIFIED for k in mine_keys)
                body = ("".join(source_block(s, proto, pictures, counter, lang) for s in mine)
                        + "".join(proto.para(x) for x in lines)) or proto.para(L.t(EMPTY_SECTION, lang))
                out.append(text[:cut] + body)
                chunk, chunk_start = [], None
        else:
            out += [xml[pos:m.end()]]
            pos = m.end()
    out += chunk
    out.append(xml[pos:])
    missing = [s for s in keep if rolf_section(s) not in found]
    problems = [f"{source_heading(s, 'en')} belongs in section {rolf_section(s)} ({section_name(rolf_section(s))}), "
                f"which James could not find in the template" for s in missing]
    if unnumbered:
        problems.append(f"{unnumbered} section(s) under 2.3 have no number (2.3.x) before their tables, "
                        f"so James cannot tell which sources belong there (was a heading renamed?)")
    if problems:
        raise ExportError("; ".join(problems) + ". Nothing was exported.")
    result = "".join(out)
    notes = [n for n, used in ((INVESTIGATION_NOTE, any_not_investigated), (IDENTIFIED_NOTE, any_not_identified)) if used]
    return add_investigation_note(result, "".join(proto.para(L.t(n, lang)) for n in notes)) if notes else result


def section_name(no: str) -> str:
    names = {n: t for n, t, _ in ROLF_SECTIONS}
    defaults = {"2.3.1": "Asbestos", "2.3.3": "Ozone Depleting Substances (ODS)",
                "2.3.6": "Heavy metals", "2.3.7": "Radioactive Materials", OTHER_NO: OTHER_TITLE}
    return names.get(no) or defaults.get(no, no)


def count_records(xml: str, lang: str = "en") -> Dict[str, int]:
    """How many Source Records each source number has in the finished report (its bold 'Source 05 – ...' heading)."""
    word = re.escape(L.t("Source", lang))
    out: Dict[str, int] = {}
    for m in re.finditer(r'<text:h text:style-name="JamesSourceH4"[^>]*>' + word + r" (\S+?)(?: –[^<]*)?</text:h>", xml):
        out[m.group(1)] = out.get(m.group(1), 0) + 1
    return out


def check_records(xml: str, model: List[dict], options: Dict[str, bool], lang: str = "en") -> None:
    """The last check before the file is made: every source that should be shown has exactly one Source Record."""
    want = {s["display_no"]: s for s in shown(model, options)}
    got = count_records(xml, lang)
    problems = [f"{source_heading(s, 'en')} is missing (it belongs in {rolf_section(s)} {section_name(rolf_section(s))})"
                for no, s in sorted(want.items()) if got.get(no, 0) == 0]
    problems += [f"Source {no} appears {n} times" for no, n in sorted(got.items()) if n > 1]
    problems += [f"Source {no} is in the report but should not be" for no in sorted(got) if no not in want]
    if problems:
        raise ExportError("The report was not made: " + "; ".join(problems) + ".")


def _cut(chunk: str) -> int:
    """Where a section's own content starts: the first table, or the Source Record heading before it."""
    t = chunk.find("<table:table ")
    head = chunk.find("&lt;source_number&gt;")
    if 0 <= head < (t if t >= 0 else len(chunk)):
        return max(chunk.rfind("<text:p ", 0, head), chunk.rfind("<text:h ", 0, head))
    return t if t >= 0 else len(chunk)


def other_sources(model: List[dict], options: Dict[str, bool]) -> List[dict]:
    """Sources that fit none of the 15 groups (TPH or VOC, for example): they get section 2.3.16 Other."""
    return [s for s in by_number(shown(model, options)) if rolf_section(s) == OTHER_NO]


# ---------- Part I tables, restrictions ----------
def part1_items(model: List[dict], options: Dict[str, bool], lang: str = "en") -> Dict[str, List[dict]]:
    """Rows of I-1, I-2 and I-3: one per source, No. = the source number, the code in Remarks."""
    out = {"I-1": [], "I-2": [], "I-3": []}
    for s in by_number(shown(model, options)):
        if s["kind"] == "open":
            continue
        part = s["fields"].get("ihm_part") or "I-3"
        f = s["fields"]
        qty = display_units(" ".join(x for x in (f.get("quantity"), f.get("unit")) if x)) or L.t("To be determined", lang)
        materials = "; ".join(dict.fromkeys(L.value(SHORT.get(x["key"], x["key"]), lang) for x in s["findings"]
                                            if x.get("key") and x.get("status") in ("above", "at", "unknown")))
        materials = materials or L.value(f.get("hazardous_material"), lang) or DASH
        location = "; ".join(dict.fromkeys(x.get("location") for x in s["samples"] if x.get("location"))) or DASH
        title = f.get("application") or DASH
        use = f.get("description") or DASH
        remark = f"{ref_code(s, lang)} – {finding_word(s, lang)}"
        cells = {"no": s["display_no"], "application": title, "paintname": use, "equipment": title,
                 "component": title, "location": location, "materials": materials, "parts": use,
                 "quantity": qty, "remarks": remark}
        out[part if part in out else "I-3"].append({"cells": cells})
    return out


def restriction_items(model: List[dict], lang: str = "en") -> List[dict]:
    """Rolf lists every source that could not be fully inspected: PCHM sources and sources that are only
    partly accessible, numbered R01, R02 ..."""
    out = []
    for s in by_number(model):
        f = s["fields"]
        access = (f.get("accessibility") or "").lower()
        if s["kind"] != "pchm" and access not in ("partially accessible", "inaccessible"):
            continue
        decks = "; ".join(dict.fromkeys(x.get("deck") for x in s["samples"] if x.get("deck"))) or DASH
        reason = next((x.get("restriction") for x in s["samples"] if x.get("restriction")), "") \
            or (L.value(f.get("accessibility"), lang) if access else "") or L.t("Not sampled", lang)
        follow = L.t("Treat as potentially containing hazardous materials (PCHM) until sampled" if s["kind"] == "pchm"
                     else "Verify the parts that could not be reached before dismantling", lang)
        out.append({"cells": {"restriction_number": f"R{len(out) + 1:02d}", "deck_level": decks,
                              "location": f"{f.get('application') or f.get('description') or DASH} – "
                                          f"{L.t('Source', lang)} {s['display_no']}",
                              "restriction_reason": reason, "recommended_follow_up": follow}})
    return out


# ---------- generated tables (Table 15, Table 16, appendices), styled like the template's Table 16 ----------
def build_table(proto: str, headers: List[str], rows: List[List[str]], name: str) -> str:
    trs = list(ROW.finditer(proto))
    head_cell = next(CELL.finditer(trs[0].group(0))).group(0)
    data_cell = next(CELL.finditer(trs[1].group(0) if len(trs) > 1 else trs[0].group(0))).group(0)
    open_tag = re.match(r"<table:table [^>]*>", proto).group(0)
    open_tag = re.sub(r'table:name="[^"]*"', "", open_tag).replace("<table:table ", f'<table:table table:name="{name}" ', 1)
    row_open = lambda r: re.match(r"<table:table-row[^>]*>", r).group(0)
    head = row_open(trs[0].group(0)) + "".join(_cell_text(head_cell, h) for h in headers) + "</table:table-row>"
    body_open = row_open(trs[1].group(0)) if len(trs) > 1 else "<table:table-row>"
    body = "".join(body_open + "".join(_cell_text(data_cell, str(v)) for v in r) + "</table:table-row>" for r in rows)
    cols = f'<table:table-column table:number-columns-repeated="{len(headers)}"/>'
    return open_tag + cols + head + body + "</table:table>"


def table15_rows(model: List[dict], lang: str = "en") -> List[List[str]]:
    """Counts per classification, as in Rolf's report. 'Additional HazMat' = a confirmed source of a substance
    without an EU/IMO reference (PAH, for example)."""
    ihm = [s for s in model if s["kind"] == "confirmed" and (s["fields"].get("ihm_reference") or "").strip()]
    pchm = [s for s in model if s["kind"] == "pchm"]
    extra = [s for s in model if s["kind"] == "confirmed" and not (s["fields"].get("ihm_reference") or "").strip()]
    total = len(ihm) + len(pchm) + len(extra)
    return [[L.t("IHM – Confirmed hazardous materials", lang), str(len(ihm))],
            [L.t("IHM – Potentially Containing Hazardous Materials (PCHM)", lang), str(len(pchm))],
            [L.t("Additional HazMat – Confirmed hazardous materials", lang), str(len(extra))],
            [L.t("Total", lang), str(total)]]


def table16_rows(model: List[dict], lang: str = "en") -> List[List[str]]:
    """One row per confirmed source of a Table B substance, sorted by its B line, then by source number."""
    rows = []
    for s in by_number([s for s in model if s["kind"] == "confirmed"]):
        f = s["fields"]
        lines = table_b_lines(s)
        for line in lines:
            keys = [x["key"] for x in s["findings"] if TABLE_B.get(x.get("key")) == line]
            keys = keys or ([x["key"] for x in s["findings"] if x.get("key") in TABLE_B] if len(lines) == 1 else [])
            what = (L.value(SHORT.get(keys[0], ""), lang) if keys else L.value(f.get("hazardous_material") or "", lang)).split(" (")[0]
            app_ = f.get("application") or f.get("description") or DASH
            rows.append((line, [s["display_no"], f"{what} – {app_}" if what else app_,
                                f.get("quantity") or L.t("To be determined", lang), display_units(f.get("unit") or "") or DASH, line]))
    return [r for _, r in sorted(rows, key=lambda x: x[0])]


def certificate_rows(model: List[dict], lang: str = "en") -> List[List[str]]:
    """Appendix B: every approved lab line, negatives included (they are left out of 2.3, not of the record)."""
    out = []
    for s in by_number(model):
        for x in s["lab"]:
            keys = [f["key"] for f in x.get("findings", []) if f.get("key")]
            out.append([s["display_no"], x["sample"], x["certificate"] or L.t("missing", lang),
                        ", ".join(dict.fromkeys(SYMBOL.get(k, k) for k in keys)) or DASH])
    return out


def drawing_rows(model: List[dict]) -> List[List[str]]:
    """Appendix A: one row per drawing (the part of the drawing reference before 'pos'), with its sources."""
    plans: Dict[str, dict] = {}
    for s in by_number(model):
        ref = (s["fields"].get("drawing") or "").strip() or next((x.get("drawing") for x in s["samples"] if x.get("drawing")), "")
        if not ref:
            continue
        plan = re.split(r"\s+pos\b", ref, flags=re.I)[0].strip()
        p = plans.setdefault(plan, {"areas": [], "sources": []})
        p["areas"] += [x.get("deck") for x in s["samples"] if x.get("deck")]
        p["sources"].append(s["display_no"])
    return [[plan, "; ".join(dict.fromkeys(p["areas"])) or DASH, ", ".join(dict.fromkeys(p["sources"]))]
            for plan, p in sorted(plans.items())]


def document_rows(model: List[dict], documents: List[dict], kind_label: Dict[str, str], lang: str = "en") -> List[List[str]]:
    """Appendix C: the desk research documents, and the sources identified from documents or equipment."""
    rows = [[d["name"], L.t(kind_label.get(d["kind"], d["kind"]), lang), DASH] for d in documents]
    for s in by_number(model):
        vis = (s["fields"].get("visual_reference") or "").strip()
        if s["samples"] or not vis:
            continue
        rows.append([ref_code(s, lang), L.value(s["fields"].get("identification_method"), lang) or DASH,
                     f"{L.t('Source', lang)} {s['display_no']} / {ref_code(s, lang)}" + (" – PCHM" if s["kind"] == "pchm" else "")])
    return rows


def _heading_end(xml: str, words: str) -> Optional[int]:
    """End of the first real (not self-closing) heading holding these words."""
    m = re.search(r"<text:h(?:\s[^>]*[^/])?>(?:(?!</text:h>).)*" + re.escape(words) + r"(?:(?!</text:h>).)*</text:h>", xml, re.S)
    return m.end() if m else None


def insert_after_heading(xml: str, words: str, block: str) -> str:
    at = _heading_end(xml, words)
    if at is None:
        raise ExportError(f"The template has no heading '{words}', so James cannot place its table: nothing was exported.")
    return xml[:at] + block + xml[at:]


def _is_table_16(t: str) -> bool:
    text = re.sub(r"<[^>]+>", " ", t)
    return "&lt;quantity&gt;" in t and bool(re.search(r"\bB-?[1-3]\b", text))


def _is_table_15(t: str) -> bool:
    text = re.sub(r"<[^>]+>", " ", t)
    return "&lt;quantity&gt;" in t and bool(re.search(r"\bA-1\b", text)) and not _is_table_16(t)


def add_registers(xml: str, model: List[dict], documents: List[dict], kind_label: Dict[str, str], lang: str = "en") -> str:
    """Appendix A, B and C as registers (tables), styled like the template's Table 16 (already built: 'Table16')."""
    proto = next((m.group(0) for m in TABLE.finditer(xml) if 'table:name="Table16"' in m.group(0)), None)
    if proto is None:
        raise ExportError("Table 16 was not found in the template, so the appendix registers cannot be built: "
                          "nothing was exported.")
    tt = lambda x: L.t(x, lang)
    a = drawing_rows(model) or [[tt("No drawing references recorded"), DASH, DASH]]
    b = certificate_rows(model, lang) or [[tt("No approved laboratory results"), DASH, DASH, DASH]]
    c = document_rows(model, documents, kind_label, lang) or [[tt("No desk research documents recorded"), DASH, DASH]]
    word = "Bijlage" if L.norm(lang) == "nl" else "Appendix"
    xml = insert_after_heading(xml, f"{word} A", build_table(proto, [tt("Plan / rev."), tt("Area"), tt("Source nos.")], a, "AppendixA"))
    xml = insert_after_heading(xml, f"{word} B", build_table(
        proto, [tt("Source"), tt("Sample"), tt("Laboratory certificate reference"), tt("Material")], b, "AppendixB"))
    xml = insert_after_heading(xml, f"{word} C", build_table(
        proto, [tt("Document reference"), tt("Document / evidence type"), tt("Link")], c, "AppendixC"))
    return xml


def replace_tables_15_16(xml: str, model: List[dict], lang: str = "en") -> str:
    """Table 15 (the template table with the A-1 line) becomes the count per classification, Table 16 (the B lines)
    one row per Table B source. Found by their lines, not by words, so it works for every language."""
    tt = lambda x: L.t(x, lang)
    seen = []

    def swap(m: re.Match) -> str:
        t = m.group(0)
        if _is_table_16(t):
            seen.append(16)
            states = substance_states(model)               # chunk D: never "not found" for what nobody looked at
            empty = (TABLE_B_NOT_INVESTIGATED if all(states.get(k) == NOT_INVESTIGATED for k in TABLE_B)
                     else TABLE_B_NONE_CONFIRMED)
            rows = table16_rows(model, lang) or [[DASH, tt(empty), DASH, DASH, DASH]]
            return build_table(t, [tt("Source"), tt("Hazardous Material / Application"), tt("Quantity (*)"), tt("Unit (*)"),
                                   tt("IHM Reference")], rows, "Table16")
        if _is_table_15(t):
            seen.append(15)
            return build_table(t, [tt("Classification"), tt("Number of Sources")], table15_rows(model, lang), "Table15")
        return t
    xml = TABLE.sub(swap, xml)
    if sorted(seen) != [15, 16]:
        raise ExportError("The template must have Table 15 (with line A-1) and Table 16 (with the B lines) once each; "
                          f"James found {', '.join('Table %d' % x for x in sorted(seen)) or 'neither'}: nothing was exported.")
    return xml


def add_total_sentence(xml: str, model: List[dict], lang: str = "en") -> str:
    """5.1: 'A total of N source records have been established.' before the Table 15 caption."""
    n = sum(1 for s in model if s["kind"] in ("confirmed", "pchm"))
    word = "Tabel 15" if L.norm(lang) == "nl" else "Table 15"
    m = re.search(r"<text:h(?:\s[^>]*[^/])?>(?:(?!</text:h>).)*" + word + r"(?:(?!</text:h>).)*</text:h>", xml, re.S)
    if not m:
        raise ExportError(f"The template has no heading '{word}': nothing was exported.")
    style = re.search(r'<text:p text:style-name="([^"]+)">[^<]{20,}', xml[max(0, m.start() - 4000):m.start()])
    attrs = f' text:style-name="{style.group(1)}"' if style else ""
    text = (f"In totaal zijn {n} bronbladen opgesteld:" if L.norm(lang) == "nl"
            else f"A total of {n} source records have been established:")
    sentence = f"<text:p{attrs}>{escape(text)}</text:p>"
    return xml[:m.start()] + sentence + xml[m.start():]
