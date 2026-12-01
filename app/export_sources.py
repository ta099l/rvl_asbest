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

from app.export_odt import (CELL, DASH, ROW, TABLE, _cell_text, display_units, escape, fill_photo_grid,
                            photo_cell_widths)

SHOWN_KINDS = ("confirmed", "pchm", "open")
# A source's IHM reference -> its Table B line ("B-3"), from "... | IMO Table B-3" or the substance key.
TABLE_B = {"cd": "B-1", "cr6": "B-2", "pb": "B-3", "hg": "B-4", "pbb": "B-5", "pbde": "B-6", "pcn": "B-7",
           "radio": "B-8", "sccp": "B-9"}
SHORT = {"asbestos": "Asbestos", "pcb": "PCB", "ods": "ODS", "tbt": "TBT", "pfos": "PFOS", "hbcdd": "HBCDD",
         "cd": "Cadmium (Cd)", "cr6": "Hexavalent Chromium (Cr VI)", "pb": "Lead (Pb)", "hg": "Mercury (Hg)",
         "radio": "Radioactive substances", "pah": "PAH"}
SYMBOL = {"asbestos": "Asbestos", "pcb": "PCB", "ods": "ODS", "tbt": "TBT", "pfos": "PFOS", "hbcdd": "HBCDD",
          "cd": "Cd", "cr6": "Cr(VI)", "pb": "Pb", "hg": "Hg", "radio": "Radioactive", "pah": "PAH"}
FIBRES = re.compile(r"chrysotile|amosite|crocidolite|tremolite|actinolite|anthophyllite", re.I)


# ---------- small text helpers ----------
def format_result(result: str) -> str:
    """Write a lab value the way Rolf does: a thousands separator in whole numbers of 1000 or more
    (1400 mg/kg -> 1,400 mg/kg). A value that is already written with a separator is left alone:
    '1,400' could be 1400 or 1.4, and James never guesses that (app/ihm.py AMBIGUOUS)."""
    return re.sub(r"(?<![\d.,])(\d{4,})(?![\d.,])(?=\s*(?:mg/kg|ppm|%))",
                  lambda m: f"{int(m.group(1)):,}", result or "")


def analysis_line(method: str, result: str) -> str:
    return " | ".join(x for x in ((method or "").strip(), format_result(result).strip()) if x)


def finding_word(src: dict) -> str:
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


def ref_code(src: dict) -> str:
    """The code a source is known by in the tables: its first sample, else its visual reference (V01)."""
    if src["samples"]:
        return src["samples"][0]["code"]
    vis = (src["fields"].get("visual_reference") or "").strip()
    return re.split(r"\s+[–-]\s+|\s", vis)[0] if vis else f"Source {src['display_no']}"


def table_b_line(src: dict) -> Optional[str]:
    m = re.search(r"\bB-?(\d)\b", src["fields"].get("ihm_reference") or "")
    if m:
        return f"B-{m.group(1)}"
    for f in src["findings"]:
        if f.get("key") in TABLE_B and f.get("status") in ("above", "at"):
            return TABLE_B[f["key"]]
    return None


def shown(model: List[dict], options: Dict[str, bool]) -> List[dict]:
    """The sources the report lists: confirmed and PCHM, and open ones that have an approved result still to be
    classified. A source with no approved result yet is not reported (the link check lists it instead)."""
    keep = SHOWN_KINDS + (("negative",) if options.get("show_negative_sources") else ())
    return [s for s in model if s["kind"] in keep and (s["kind"] != "open" or s["lab"])]


def by_number(sources: List[dict]) -> List[dict]:
    return sorted(sources, key=lambda s: (int(s["display_no"]) if s["display_no"].isdigit() else 10 ** 6, s["no"]))


# ---------- the Source Record ----------
def record_rows(src: dict) -> List[tuple]:
    """(label, value) in the order of Rolf's Source Record. Optional rows only when they have a value."""
    f = src["fields"]
    smp = src["samples"]
    ref = " | ".join(x for x in (f.get("ihm_part"), f.get("ihm_reference")) if x)
    where = "; ".join(dict.fromkeys(" / ".join(x for x in (s.get("deck"), s.get("location")) if x) for s in smp)) or DASH
    refs = [f"{s['code']} | {s['type']}" for s in smp] or [f.get("visual_reference") or DASH]
    analysis = [analysis_line(x["method"], x["result"]) for x in src["lab"]]
    if not analysis:
        analysis = ["Not applicable | Not analysed — PCHM" if src["kind"] == "pchm" else "Not applicable"]
    qty = display_units(" ".join(x for x in (f.get("quantity"), f.get("unit")) if x)) or "To be determined"
    cond = " / ".join(x for x in (f.get("condition"), f.get("accessibility")) if x) or DASH
    rows = [("IHM category / reference", ref or DASH),
            ("Hazardous material", f.get("hazardous_material")),
            ("Deck level / location", where),
            ("Material / use", f.get("description") or DASH),
            ("Identification method", f.get("identification_method") or DASH),
            ("Sample / visual reference", "; ".join(refs)),
            ("Laboratory certificate", ", ".join(src["certificates"]) or "Not applicable"),
            ("Analysis method / result", "; ".join(analysis)),
            ("Reporting limit", f.get("reporting_limit")),
            ("Identification status", f.get("identification_status") or DASH),
            ("Estimated quantity", qty),
            ("Condition / accessibility", cond),
            ("Drawing reference", f.get("drawing") or "To be assigned")]
    return [(k, v) for k, v in rows if v]


def photo_items(src: dict) -> List[dict]:
    """Photos with a file, in upload order: the first is the Overview, then Detail, Detail 2 ..."""
    out = []
    for i, p in enumerate(x for x in src["photos"] if x.get("file")):
        role = "Overview" if i == 0 else "Detail" if i == 1 else f"Detail {i}"
        out.append({**p, "caption": f"{role} | {p.get('sample') or ref_code(src)}"})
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


def source_block(src: dict, proto: Prototypes, pictures: Dict[str, str], counter: List[int]) -> str:
    """One Source Record as in Rolf's report: heading, field table, conclusions, photographic record."""
    n = src["display_no"]
    title = src["fields"].get("application") or ""
    out = [proto.heading(f"Source {n}" + (f" – {title}" if title else "")),
           proto.table(record_rows(src), f"SourceRecord{n}_{src['no']}")]
    conclusion = (src["fields"].get("conclusion") or "").strip()
    if conclusion:
        out += [proto.heading("Conclusions and Recommendations", 5), proto.para(conclusion)]
    out.append(proto.heading("Photographic Record", 5))
    photos = photo_items(src)
    if photos and proto.grid:
        grid = re.sub(r'table:name="([^"]*)"', f'table:name="Photos{n}_{src["no"]}"', proto.grid, count=1)
        out.append(fill_photo_grid(grid, photos, photo_cell_widths(proto.content, grid), pictures, counter))
    else:
        note = (src["fields"].get("photo_note") or "").strip() or "No photographs available."
        out.append(proto.para(note))
    return "".join(out)


def fill_sections(xml: str, model: List[dict], options: Dict[str, bool], pictures: Dict[str, str]) -> str:
    """Every 2.3.x section: its heading and introduction stay; the template's tables and placeholders in it are
    replaced by one Source Record per source of that section, in source-number order."""
    proto = Prototypes(xml)
    if not proto.ok:
        return xml
    xml = add_heading_styles(xml)
    tables = list(TABLE.finditer(xml))
    is_photo = ["Foto" in m.group(0) for m in tables]
    is_sec = [("&lt;sampleno&gt;" in m.group(0) or "&lt;deck_level&gt;" in m.group(0)
               or "&lt;certificatenumber&gt;" in m.group(0) or "Source Description" in m.group(0) or is_photo[i])
              for i, m in enumerate(tables)]
    first = next((i for i, x in enumerate(is_sec) if x), None)
    last = max((i for i, x in enumerate(is_photo) if x), default=-1)
    if first is None or last < first:
        return xml
    numbers = [f"2.3.{k}" for k in range(1, 8)] + ["2.3.x"]      # 2.3.x: the copied "Other substances" section
    keep = by_number(shown(model, options))
    counter = [0]
    out, pos, k, chunk = [], 0, 0, []
    for i, m in enumerate(tables):
        if first <= i <= last:
            chunk += [xml[pos:m.start()], m.group(0)]
            pos = m.end()
            if is_photo[i]:
                text = "".join(chunk)
                cut = _cut(text)
                no = numbers[k] if k < len(numbers) else None
                mine = [s for s in keep if s["section"] == no]
                body = "".join(source_block(s, proto, pictures, counter) for s in mine) or proto.para(
                    "No samples were taken for this group.")
                out.append(text[:cut] + body)
                chunk, k = [], k + 1
        else:
            out += [xml[pos:m.end()]]
            pos = m.end()
    out += chunk
    out.append(xml[pos:])
    return "".join(out)


def _cut(chunk: str) -> int:
    """Where a section's own content starts: the first table, or the Source Record heading before it."""
    t = chunk.find("<table:table ")
    head = chunk.find("&lt;source_number&gt;")
    if 0 <= head < (t if t >= 0 else len(chunk)):
        return max(chunk.rfind("<text:p ", 0, head), chunk.rfind("<text:h ", 0, head))
    return t if t >= 0 else len(chunk)


def other_sources(model: List[dict], options: Dict[str, bool]) -> List[dict]:
    """Sources of substances the template has no section for (PAH, TBT, ... until R7/R8)."""
    return [s for s in by_number(shown(model, options)) if s["section"] not in [f"2.3.{k}" for k in range(1, 8)]]


# ---------- Part I tables, restrictions ----------
def part1_items(model: List[dict], options: Dict[str, bool]) -> Dict[str, List[dict]]:
    """Rows of I-1, I-2 and I-3: one per source, No. = the source number, the code in Remarks."""
    out = {"I-1": [], "I-2": [], "I-3": []}
    for s in by_number(shown(model, options)):
        if s["kind"] == "open":
            continue
        part = s["fields"].get("ihm_part") or "I-3"
        f = s["fields"]
        qty = display_units(" ".join(x for x in (f.get("quantity"), f.get("unit")) if x)) or "To be determined"
        materials = "; ".join(dict.fromkeys(SHORT.get(x["key"], x["key"]) for x in s["findings"]
                                            if x.get("key") and x.get("status") in ("above", "at", "unknown")))
        materials = materials or f.get("hazardous_material") or DASH
        location = "; ".join(dict.fromkeys(x.get("location") for x in s["samples"] if x.get("location"))) or DASH
        title = f.get("application") or DASH
        use = f.get("description") or DASH
        remark = f"{ref_code(s)} – {finding_word(s)}"
        cells = {"no": s["display_no"], "application": title, "paintname": use, "equipment": title,
                 "component": title, "location": location, "materials": materials, "parts": use,
                 "quantity": qty, "remarks": remark}
        out[part if part in out else "I-3"].append({"cells": cells})
    return out


def restriction_items(model: List[dict]) -> List[dict]:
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
            or (f.get("accessibility") if access else "") or "Not sampled"
        follow = ("Treat as potentially containing hazardous materials (PCHM) until sampled" if s["kind"] == "pchm"
                  else "Verify the parts that could not be reached before dismantling")
        out.append({"cells": {"restriction_number": f"R{len(out) + 1:02d}", "deck_level": decks,
                              "location": f"{f.get('application') or f.get('description') or DASH} – Source {s['display_no']}",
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


def table15_rows(model: List[dict]) -> List[List[str]]:
    """Counts per classification, as in Rolf's report. 'Additional HazMat' = a confirmed source of a substance
    without an EU/IMO reference (PAH, for example)."""
    ihm = [s for s in model if s["kind"] == "confirmed" and (s["fields"].get("ihm_reference") or "").strip()]
    pchm = [s for s in model if s["kind"] == "pchm"]
    extra = [s for s in model if s["kind"] == "confirmed" and not (s["fields"].get("ihm_reference") or "").strip()]
    total = len(ihm) + len(pchm) + len(extra)
    return [["IHM – Confirmed hazardous materials", str(len(ihm))],
            ["IHM – Potentially Containing Hazardous Materials (PCHM)", str(len(pchm))],
            ["Additional HazMat – Confirmed hazardous materials", str(len(extra))],
            ["Total", str(total)]]


def table16_rows(model: List[dict]) -> List[List[str]]:
    """One row per confirmed source of a Table B substance, sorted by its B line, then by source number."""
    rows = []
    for s in by_number([s for s in model if s["kind"] == "confirmed"]):
        line = table_b_line(s)
        if not line:
            continue
        f = s["fields"]
        keys = [x["key"] for x in s["findings"] if x.get("key") in TABLE_B]
        what = SHORT.get(keys[0], "").split(" (")[0] if keys else (f.get("hazardous_material") or "").split(" (")[0]
        app_ = f.get("application") or f.get("description") or DASH
        rows.append((line, [s["display_no"], f"{what} – {app_}" if what else app_,
                            f.get("quantity") or "To be determined", display_units(f.get("unit") or "") or DASH, line]))
    return [r for _, r in sorted(rows, key=lambda x: x[0])]


def certificate_rows(model: List[dict]) -> List[List[str]]:
    """Appendix B: every approved lab line, negatives included (they are left out of 2.3, not of the record)."""
    out = []
    for s in by_number(model):
        for x in s["lab"]:
            keys = [f["key"] for f in x.get("findings", []) if f.get("key")]
            out.append([s["display_no"], x["sample"], x["certificate"] or "missing",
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


def document_rows(model: List[dict], documents: List[dict], kind_label: Dict[str, str]) -> List[List[str]]:
    """Appendix C: the desk research documents, and the sources identified from documents or equipment."""
    rows = [[d["name"], kind_label.get(d["kind"], d["kind"]), DASH] for d in documents]
    for s in by_number(model):
        vis = (s["fields"].get("visual_reference") or "").strip()
        if s["samples"] or not vis:
            continue
        rows.append([ref_code(s), s["fields"].get("identification_method") or DASH,
                     f"Source {s['display_no']} / {ref_code(s)}" + (" – PCHM" if s["kind"] == "pchm" else "")])
    return rows


def _heading_end(xml: str, words: str) -> Optional[int]:
    """End of the first real (not self-closing) heading holding these words."""
    m = re.search(r"<text:h(?:\s[^>]*[^/])?>(?:(?!</text:h>).)*" + re.escape(words) + r"(?:(?!</text:h>).)*</text:h>", xml, re.S)
    return m.end() if m else None


def insert_after_heading(xml: str, words: str, block: str) -> str:
    at = _heading_end(xml, words)
    return xml if at is None else xml[:at] + block + xml[at:]


def add_registers(xml: str, model: List[dict], documents: List[dict], kind_label: Dict[str, str]) -> str:
    """Appendix A, B and C as registers (tables), styled like the template's Table 16."""
    proto = next((m.group(0) for m in TABLE.finditer(xml) if "Part of IHM" in m.group(0)), None)
    if proto is None:
        return xml
    a = drawing_rows(model) or [["No drawing references recorded", DASH, DASH]]
    b = certificate_rows(model) or [["No approved laboratory results", DASH, DASH, DASH]]
    c = document_rows(model, documents, kind_label) or [["No desk research documents recorded", DASH, DASH]]
    xml = insert_after_heading(xml, "Appendix A", build_table(proto, ["Plan / rev.", "Area", "Source nos."], a, "AppendixA"))
    xml = insert_after_heading(xml, "Appendix B", build_table(
        proto, ["Source", "Sample", "Laboratory certificate reference", "Material"], b, "AppendixB"))
    xml = insert_after_heading(xml, "Appendix C", build_table(
        proto, ["Document reference", "Document / evidence type", "Link"], c, "AppendixC"))
    return xml


def replace_tables_15_16(xml: str, model: List[dict]) -> str:
    def swap(m: re.Match) -> str:
        t = m.group(0)
        if "Part of IHM" in t:
            rows = table16_rows(model) or [[DASH, "No Table B materials identified", DASH, DASH, DASH]]
            return build_table(t, ["Source", "Hazardous Material / Application", "Quantity (*)", "Unit (*)", "IHM Reference"],
                               rows, "Table16")
        if "IHM Table" in t:
            return build_table(t, ["Classification", "Number of Sources"], table15_rows(model), "Table15")
        return t
    return TABLE.sub(swap, xml)


def add_total_sentence(xml: str, model: List[dict]) -> str:
    """5.1: 'A total of N source records have been established.' before the Table 15 caption."""
    n = sum(1 for s in model if s["kind"] in ("confirmed", "pchm"))
    m = re.search(r"<text:h(?:\s[^>]*[^/])?>(?:(?!</text:h>).)*Table 15(?:(?!</text:h>).)*</text:h>", xml, re.S)
    if not m:
        return xml
    style = re.search(r'<text:p text:style-name="([^"]+)">[^<]{20,}', xml[max(0, m.start() - 4000):m.start()])
    attrs = f' text:style-name="{style.group(1)}"' if style else ""
    sentence = f"<text:p{attrs}>{escape(f'A total of {n} source records have been established:')}</text:p>"
    return xml[:m.start()] + sentence + xml[m.start():]
