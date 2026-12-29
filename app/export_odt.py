"""Fill RVL's IHM template (.odt) with the approved results of one lab report.

The templates are RVL's property and are not kept in the repository (templates/ and context/ are ignored by Git).
English (the default) or Dutch, one choice per download:
- English: JAMES_IHM_TEMPLATE_EN, else JAMES_IHM_TEMPLATE, else templates/ihm-en.odt, else context/IHM 26-.odt;
- Dutch:   JAMES_IHM_TEMPLATE_NL, else templates/ihm-nl.odt.
Anything the export looks for and cannot find (a section, a table, a heading) stops the export with a message:
no half report. The last check counts the Source Records against the sources that should be shown.

How the template works: placeholders such as <projectnumber> sit whole inside the
text (never split by formatting), and tables are never nested. So filling it is
plain text work on content.xml:
- single values are replaced;
- a table row holding placeholders is copied once per item (Part I lists,
  sample tables, lab tables, survey limitations);
- in each 2.3.x section the source block (Source Record heading + table, lab table, photo grid) is copied
  once per source, with that source's own lab rows and photos as real images (Pictures/ + manifest);
- Table 15 and Table 16 keep their fixed lines and get quantity and unit.
Anything the app does not know is written as "–", so no placeholder is left behind.
"""
import os
import re
import zipfile
from pathlib import Path
from typing import Dict, List, Optional
from xml.sax.saxutils import escape as _xml_escape


def escape(text: str, entities: Optional[Dict[str, str]] = None) -> str:
    """Escape a value for content.xml. '<' is written as &#60; (the same character in Word and LibreOffice),
    so text a user typed, such as '<none>', can never look like a template placeholder (&lt;name&gt;)
    and be filled or blanked by a later pass."""
    return _xml_escape(text, entities or {}).replace("&lt;", "&#60;")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = ROOT / "context" / "IHM 26-.odt"
TEMPLATES = ROOT / "templates"


class ExportError(ValueError):
    """The report cannot be made correctly: the message says what is missing. Nothing is exported."""
DASH = "–"
FIXED_DATE = (1980, 1, 1, 0, 0, 0)   # new zip entries: the same data always gives the same bytes

TABLE = re.compile(r"<table:table [^>]*>.*?</table:table>", re.S)
ROW = re.compile(r"<table:table-row[ >].*?</table:table-row>", re.S)
PLACEHOLDER = re.compile(r"&lt;([a-z_]+)&gt;")


def template_path(lang: str = "en") -> Path:
    from app.report_lang import norm
    if norm(lang) == "nl":
        return Path(os.environ.get("JAMES_IHM_TEMPLATE_NL") or TEMPLATES / "ihm-nl.odt")
    env = os.environ.get("JAMES_IHM_TEMPLATE_EN") or os.environ.get("JAMES_IHM_TEMPLATE")
    if env:
        return Path(env)
    new = TEMPLATES / "ihm-en.odt"
    return new if new.is_file() else DEFAULT_TEMPLATE


UNIT_KEYS = {"quantity", "unit"}


def display_units(text: str) -> str:
    """Units as Rolf writes them: m² and m³ instead of m2 and m3, L instead of l (only right after a number
    or on its own, so words are never touched)."""
    text = re.sub(r"(?<![A-Za-z])m2(?![A-Za-z0-9])", "m²", str(text))
    text = re.sub(r"(?<![A-Za-z])m3(?![A-Za-z0-9])", "m³", text)
    return re.sub(r"(^|(?<=\d)\s?)l\b", lambda m: m.group(1) + "L", text)


def _value(name: str, value) -> str:
    return display_units(value) if name in UNIT_KEYS else str(value)


def _fill(xml: str, values: Dict[str, str]) -> str:
    """Replace every placeholder named in values; others stay for a later pass."""
    return PLACEHOLDER.sub(lambda m: escape(_value(m.group(1), values[m.group(1)])) if m.group(1) in values
                           else m.group(0), xml)


def _fill_in_order(xml: str, name: str, values: List[str]) -> str:
    """Replace the n-th occurrence of one placeholder with the n-th value (photo grid, fixed lines)."""
    it = iter(values)
    return re.sub(f"&lt;{name}&gt;", lambda m: escape(str(next(it, DASH))), xml)


def repeat_row(table: str, items: List[Dict[str, str]], empty: Dict[str, str]) -> str:
    """Copy the first row that holds placeholders once per item; one 'empty' row when there are none."""
    rows = [m for m in ROW.finditer(table) if PLACEHOLDER.search(m.group(0))]
    if not rows:
        return table
    tpl = rows[0]
    filled = "".join(_fill(tpl.group(0), it) for it in (items or [empty]))
    return table[:tpl.start()] + filled + table[tpl.end():]


def _has(xml: str, *names: str) -> bool:
    return all(f"&lt;{n}&gt;" in xml for n in names)


def build_content(xml: str, report: dict, n_sections: int = 7, pictures: Optional[Dict[str, str]] = None,
                  sections_done: bool = False, lang: str = "en") -> str:
    """Fill content.xml with the report view of the James app (Service.report_view).
    pictures: filled with sha256 -> file path of every photo the report shows.
    sections_done: the 2.3.x sections were already built from the sources (layout of Rolf's report)."""
    pictures = {} if pictures is None else pictures
    counter = [0]
    ihm = report["ihm"]
    info = dict(ihm["project"])
    v = lambda k: info.get(k) or DASH
    summary = project_summary(report, lang)
    from app import report_lang as L
    single = {
        "projectnumber": v("Project Number"), "surveylocation": v("Survey Location"), "vesselname": v("Vessel Name"),
        "imonumber": v("IMO Number"), "flag": v("Flag"), "yearbuilt": v("Year Built"),
        "vessel_name": v("Vessel Name"), "vesseltype": v("Vessel Type"), "clientname": v("Client"),
        "clientaddress": v("Client Address"), "ownername": v("Owner"), "owneraddress": v("Owner Address"),
        "surveyperiod": v("Survey Period"), "surveyor": v("Survey Conducted By"),
        "technicalresponsible": (report["signed"] or {}).get("by") or v("Technical Responsible Person"),
        "projectcoordinator": v("Project Coordinator"), "reportstatus": L.value(v("Report Status"), lang),
        "reportversion": v("Report Version"), "validuntil": v("Report Valid Until"),
        "surveyfindings": summary["findings"],
        "authorisation": (f"{report['signed']['by']}, {report['signed'].get('at', '')}".strip(", ")
                          if report["signed"] else L.t("Draft: not yet authorised", lang)),
        # "Fictitious data." whenever the project is not real (E-fix, 29 Dec): every project, until real data is allowed
        "additionalremarks": (" Opgesteld door het James-prototype, uitsluitend uit door de inspecteur goedgekeurde regels. "
                              + ("" if report["signed"] else "CONCEPT: niet ondertekend. ")
                              + ("" if report.get("real_data") else "Fictieve gegevens.")
                              if L.norm(lang) == "nl" else
                              " Generated by the James prototype from inspector-approved lines only. "
                              + ("" if report["signed"] else "DRAFT: not signed. ")
                              + ("" if report.get("real_data") else "Fictitious data.")),
    }

    # The 2.3.x sections: each ends with its photo grid ("Foto"). A section starts at the first
    # sample, lab or Source Record table; everything up to and including a photo grid belongs to it.
    tables = list(TABLE.finditer(xml))
    is_photo = ["Foto" in m.group(0) for m in tables]
    is_sec = [_has(m.group(0), "sampleno") or _has(m.group(0), "deck_level") or _has(m.group(0), "certificatenumber")
              or "Source Description" in m.group(0) or is_photo[i] for i, m in enumerate(tables)]
    first = next((i for i, x in enumerate(is_sec) if x), len(tables))
    last = max((i for i, x in enumerate(is_photo) if x), default=-1)
    if sections_done:
        first, last = len(tables), -1
    sections = ihm["sections"][:n_sections]  # 2.3.1 ... 2.3.7 (+ 2.3.8 "Other substances" when added)
    out, pos, k, chunk = [], 0, 0, []
    for i, m in enumerate(tables):
        if first <= i <= last:                       # collect one whole section, up to its photo grid
            chunk += [xml[pos:m.start()], m.group(0)]
            pos = m.end()
            if is_photo[i]:
                sec = sections[k] if k < len(sections) else {"samples": [], "records": [], "lab": [], "sources": []}
                out.append(_fill_2_3_section("".join(chunk), sec, xml, pictures, counter))
                chunk, k = [], k + 1
        else:
            out.append(xml[pos:m.start()])
            pos = m.end()
            out.append(_fill_table(m.group(0), ihm, single, lang))
    out += chunk
    out.append(xml[pos:])
    xml = "".join(out)
    xml = _fill(xml, single)
    if report_options().get("summary_paragraph", True):
        xml = add_summary(xml, summary["paragraph"], lang)
    return PLACEHOLDER.sub(DASH, xml)        # nothing may stay as a placeholder


def _fill_table(t: str, ihm: dict, single: Optional[Dict[str, str]] = None, lang: str = "en") -> str:
    from app import report_lang as L
    q = lambda x: x or "inspector"
    if "Interne autorisatie" in t or "Internal Authorization" in t or "Project Number:" in t:   # cover page
        return _fill_cover(t, single or {})
    if _has(t, "paintname"):
        items = [x["cells"] if "cells" in x else
                 {"no": x["no"], "application": x["part"], "paintname": f"{x['material']} ({x['sample']})",
                  "location": x["location"], "materials": x["materials"], "quantity": q(x["quantity"]),
                  "remarks": x["remarks"]} for x in ihm["part1"]["I-1"]]
        return repeat_row(t, items, _none("application", lang))
    if _has(t, "equipment"):
        items = [x["cells"] if "cells" in x else
                 {"no": x["no"], "equipment": f"{x['part']} ({x['sample']})", "location": x["location"],
                  "materials": x["materials"], "parts": x["material"], "quantity": q(x["quantity"]),
                  "remarks": x["remarks"]} for x in ihm["part1"]["I-2"]]
        return repeat_row(t, items, _none("equipment", lang))
    if _has(t, "check_procedure"):                 # Appendix E, the VSCP: a plan, not a result table. It also has a
        # <component> column, so it must be recognised before the I-3 list below (E-fix, 29 Dec: it was filled with
        # the I-3 sources). James records no VSCP rows yet.  Wording TO CONFIRM BY ROLF.
        t = repeat_row(t, [], {"zone": L.t("No sampling plan rows recorded.", lang), "system": DASH, "component": DASH,
                               "suspected_hazardous_material": DASH, "document_reference": DASH,
                               "check_procedure": DASH, "sample_or_source_reference": DASH, "result": DASH,
                               "notes": DASH})
        return ROW.sub(lambda m: "" if PLACEHOLDER.search(m.group(0)) else m.group(0), t)   # the template's spare rows
    if _has(t, "component"):
        items = [x["cells"] if "cells" in x else
                 {"no": x["no"], "component": f"{x['part']} ({x['sample']})", "location": x["location"],
                  "materials": x["materials"], "parts": x["material"], "quantity": q(x["quantity"]),
                  "remarks": x["remarks"]} for x in ihm["part1"]["I-3"]]
        return repeat_row(t, items, _none("component", lang))
    if _has(t, "restriction_number"):
        items = [x["cells"] if "cells" in x else
                 {"restriction_number": x["no"], "deck_level": x["deck"], "location": f"{x['location']} ({x['sample']}, {x['material']})",
                  "restriction_reason": x["restriction"], "recommended_follow_up": x["follow_up"]} for x in ihm["limitations"]]
        return repeat_row(t, items, {"restriction_number": DASH, "deck_level": DASH,
                                     "location": L.t("No survey restrictions registered", lang), "restriction_reason": DASH,
                                     "recommended_follow_up": DASH})
    if "IHM Table" in t or "Part of IHM" in t:      # Table 15 / Table 16: fixed lines, fill quantity and unit
        return _fill_fixed_lines(t, ihm["table_a"] + ihm["table_b"])
    return t


def _none(first: str, lang: str = "en") -> dict:
    from app import report_lang as L
    return {"no": DASH, first: L.t("None identified in approved results", lang), "location": DASH, "materials": DASH,
            "parts": DASH, "quantity": DASH, "remarks": DASH, "paintname": DASH}


# Words that identify each fixed line of Table 15/16 in the template text.
LINE_KEYS = [("A-1", "A-1 Asbestos"), ("A-2", "A-2 Polychlorinated Biphenyls (PCB)"), ("A-3", "A-3 Ozone Depleting Substances (ODS)"),
             ("A-4", "A-4 Anti-fouling Systems Containing Organotin Compounds"), ("B1", "B1 Hexavalent Chromium, B2 Cadmium"),
             ("Batteries", "B3 Lead – Batteries"), ("Paint", "B3 Lead – Paint"), ("HBCDD", "HBCDD"),
             ("Radioactive", "Radioactive Materials"), ("Mercury", "Mercury")]


def _fill_fixed_lines(t: str, lines: List[dict]) -> str:
    by = {x["line"]: x for x in lines}

    def row(m: re.Match) -> str:
        r = m.group(0)
        if not _has(r, "quantity"):
            return r
        text = re.sub(r"<[^>]+>", "", r)
        label = next((lab for key, lab in LINE_KEYS if key in text), None)
        x = by.get(label)
        if not x or not x["found"]:
            return _fill(r, {"quantity": DASH, "unit": DASH})
        if x["quantity"] is None:
            return _fill(r, {"quantity": "to be filled in", "unit": "to be filled in"})
        return _fill(r, {"quantity": x["quantity"], "unit": x["unit"]})
    return ROW.sub(row, t)


def _fill_section(part: str, sec: dict) -> str:
    """One piece (text between tables, or a table) of a 2.3.x section."""
    if part.startswith("<table:table ") and (_has(part, "sampleno") or _has(part, "deck_level")):
        items = [{"sampleno": x["sample"], "sample_number": x["sample"], "decklevel": x["deck"], "deck_level": x["deck"],
                  "location": x["location"], "materialuse": x["material"], "material_use": x["material"],
                  "sampletype": x["type"], "sample_type": x["type"], "analysisresults": x["result"],
                  "analysis_results": x["result"]} for x in sec["samples"]]
        return repeat_row(part, items, {"sampleno": DASH, "sample_number": DASH, "location": "No approved samples in this section"})
    if part.startswith("<table:table ") and _has(part, "certificatenumber"):
        items = [{"samplenumber": x["sample"], "certificatenumber": x["certificate"] or "missing",
                  "analysismethod": x["method"] or DASH, "analysisresult": x["result"], "sampleremarks": x["remarks"] or DASH,
                  "quantity": x["quantity"] or DASH} for x in sec["lab"]]
        return repeat_row(part, items, {"samplenumber": DASH})
    if part.startswith("<table:table ") and "Foto" in part:
        photos = [f"{x['photo'] or 'photo missing'} ({x['sample']})" for x in sec["records"]][:4]
        return _fill_in_order(part, "samplenumber", photos)
    return part                             # the source block is filled per source, see _fill_2_3_section


def _add_condition_row(xml_block: str) -> str:
    """The template's Source Record has no Condition line: copy its 'Source Description' row once,
    right below it, with the label 'Condition' and its own placeholder."""
    m = next((m for m in ROW.finditer(xml_block) if "&lt;source_description&gt;" in m.group(0)), None)
    if m is None or "&lt;source_condition&gt;" in xml_block:
        return xml_block
    row = m.group(0).replace("&lt;source_description&gt;", "&lt;source_condition&gt;")
    row = row.replace(">Source Description<", ">Condition<", 1)
    return xml_block[:m.end()] + row + xml_block[m.end():]


# ---------- one bronblad per source: Source Record + its own lab rows + its own photo grid ----------
# In each 2.3.x section of the template the SOURCE BLOCK runs from the paragraph holding <source_number>
# up to and including the photo grid (the table with "Foto" and <samplenumber>). The block is copied once
# per source; everything before it (the section's overview table) and after it stays one per section.
EMPTY_SECTION = "No samples were taken for this group."
PHOTO_FALLBACK_CM = 7.5            # when the grid's column width cannot be read from the template
PHOTO_MAX_HEIGHT_CM = 6.0          # the grid rows keep together: a taller photo would push the row away
CELL_PADDING_IN = 0.059            # each side, as in RVL's template, when the cell style does not say
CELL = re.compile(r"<table:table-cell(?: [^>]*)?>.*?</table:table-cell>|<table:table-cell(?: [^>]*)?/>", re.S)
EMPTY_P = re.compile(r"<text:p((?: [^>]*?)?)\s*/>|<text:p((?: [^>]*)?)></text:p>")
STORED = re.compile(r"^[0-9a-f]{64}$")
NS = {"draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0", "xlink": "http://www.w3.org/1999/xlink",
      "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"}


def _cm(length: str) -> Optional[float]:
    """'3.15in', '8cm', '80mm', '226pt' -> centimetres."""
    m = re.match(r"^\s*([\d.]+)\s*(in|cm|mm|pt)\s*$", length or "")
    if not m:
        return None
    return float(m.group(1)) * {"in": 2.54, "cm": 1.0, "mm": 0.1, "pt": 2.54 / 72}[m.group(2)]


def _styles(content: str, family: str) -> Dict[str, str]:
    """style name -> the attributes of its properties tag, for one style family in content.xml."""
    out = {}
    for m in re.finditer(r'<style:style ([^>]*)>(.*?)</style:style>', content, re.S):
        attrs = m.group(1)
        if f'style:family="{family}"' not in attrs:
            continue
        name = re.search(r'style:name="([^"]+)"', attrs)
        if name:
            out[name.group(1)] = m.group(2)
    return out


def photo_cell_widths(content: str, grid: str) -> List[float]:
    """Usable width in cm of each photo column: the column's style:column-width minus the cell padding."""
    cols = _styles(content, "table-column")
    cells = _styles(content, "table-cell")
    widths = []
    for m in re.finditer(r"<table:table-column ([^>]*)/>", grid):
        name = re.search(r'table:style-name="([^"]+)"', m.group(1))
        rep_ = re.search(r'table:number-columns-repeated="(\d+)"', m.group(1))
        w = re.search(r'style:column-width="([^"]+)"', cols.get(name.group(1), "")) if name else None
        widths += [_cm(w.group(1)) if w else None] * (int(rep_.group(1)) if rep_ else 1)
    pad = CELL_PADDING_IN * 2.54
    cell = next(iter(re.findall(r'<table:table-cell [^>]*table:style-name="([^"]+)"', grid)), None)
    if cell and cell in cells:
        m = re.search(r'fo:padding(?:-left)?="([^"]+)"', cells[cell])
        if m and _cm(m.group(1)) is not None:
            pad = _cm(m.group(1))
    return [round(w - 2 * pad, 3) if w else PHOTO_FALLBACK_CM for w in widths]


def photo_size(width_px: int, height_px: int, cell_cm: float, max_h_cm: float = PHOTO_MAX_HEIGHT_CM):
    """(width, height) in cm: as wide as the cell, the photo's own aspect ratio, never taller than max_h_cm."""
    w = cell_cm
    h = w * height_px / width_px if width_px else max_h_cm
    if h > max_h_cm:
        h, w = max_h_cm, max_h_cm * width_px / height_px
    return round(w, 3), round(h, 3)


def photo_frame(sha: str, width_px: int, height_px: int, cell_cm: float, name: str) -> str:
    """A draw:frame with the photo as Pictures/<sha256>.jpg, anchored as a character in its paragraph."""
    if not STORED.match(sha or ""):
        raise ValueError("not a stored photo name")
    w, h = photo_size(width_px, height_px, cell_cm)
    return (f'<draw:frame draw:name="{escape(name, {chr(34): "&quot;"})}" text:anchor-type="as-char" '
            f'svg:width="{w}cm" svg:height="{h}cm" draw:z-index="0">'
            f'<draw:image xlink:href="Pictures/{sha}.jpg" xlink:type="simple" xlink:show="embed" '
            f'xlink:actuate="onLoad" draw:mime-type="image/jpeg"/></draw:frame>')


def photo_caption(p: dict) -> str:
    """What follows the template's 'Foto | ': '<photo_no> · <sample code> – <description>' (not escaped).
    In the layout of Rolf's report the caption is given whole ('Overview | MM01')."""
    if p.get("caption"):
        return p["caption"]
    rest = p.get("description") or "" if p.get("file") else "photo missing"
    return f"{p['photo_no']} · {p.get('sample') or DASH}" + (f" – {rest}" if rest else "")


def _fill_image_row(row: str, chunk: List[dict], widths: List[float], pictures: Dict[str, str], counter: List[int]) -> str:
    out, pos = [], 0
    for j, m in enumerate(CELL.finditer(row)):
        cell = m.group(0)
        if j < len(chunk) and chunk[j].get("file"):
            p = chunk[j]
            counter[0] += 1
            frame = photo_frame(p["sha"], p["width"], p["height"], widths[j] if j < len(widths) else PHOTO_FALLBACK_CM,
                                f"Foto {p['photo_no']} ({counter[0]})")
            pictures.setdefault(p["sha"], p["path"])
            e = EMPTY_P.search(cell)
            if e:                                    # the template's empty paragraph gets the image
                attrs = e.group(1) if e.group(1) is not None else (e.group(2) or "")
                cell = cell[:e.start()] + f"<text:p{attrs}>{frame}</text:p>" + cell[e.end():]
        out.append(row[pos:m.start()] + cell)
        pos = m.end()
    return "".join(out) + row[pos:]


def _fill_caption_row(row: str, chunk: List[dict], none_text: Optional[str]) -> str:
    """Fill <samplenumber> per photo, keeping 'Foto |'. A cell without a photo is left empty (no 'Foto | –')."""
    out, pos, c = [], 0, 0
    for m in CELL.finditer(row):
        cell = m.group(0)
        if "&lt;samplenumber&gt;" in cell:
            if c < len(chunk):
                cell = cell.replace("&lt;samplenumber&gt;", escape(photo_caption(chunk[c])), 1)
            elif c == 0 and none_text:
                cell = cell.replace("&lt;samplenumber&gt;", escape(none_text), 1)
            else:
                cell = re.sub(r"<text:p((?: [^>]*)?)>(?:(?!</text:p>).)*&lt;samplenumber&gt;.*?</text:p>",
                              lambda x: f"<text:p{x.group(1)}/>", cell, count=1, flags=re.S)
            c += 1
        out.append(row[pos:m.start()] + cell)
        pos = m.end()
    return "".join(out) + row[pos:]


def fill_photo_grid(grid: str, photos: List[dict], widths: List[float], pictures: Dict[str, str],
                    counter: Optional[List[int]] = None) -> str:
    """The template's grid is pairs of rows: an image row (empty paragraphs) and a caption row ('Foto |
    <samplenumber>'). One pair per two photos: more than four photos add pairs, no photo is ever dropped."""
    counter = counter if counter is not None else [0]
    rows = list(ROW.finditer(grid))
    caps = [i for i, m in enumerate(rows) if "&lt;samplenumber&gt;" in m.group(0)]
    if not caps or caps[0] == 0:                 # not the expected layout: text only, as before
        return _fill_in_order(grid, "samplenumber", [photo_caption(p) for p in photos])
    img_tpl, cap_tpl = rows[caps[0] - 1].group(0), rows[caps[0]].group(0)
    per_row = max(1, cap_tpl.count("&lt;samplenumber&gt;"))
    pairs = []
    for k in range(max(1, -(-len(photos) // per_row))):
        chunk = photos[k * per_row:(k + 1) * per_row]
        pairs.append(_fill_image_row(img_tpl, chunk, widths, pictures, counter)
                     + _fill_caption_row(cap_tpl, chunk, "no photo" if not photos else None))
    return grid[:rows[caps[0] - 1].start()] + "".join(pairs) + grid[rows[caps[-1]].end():]


def _source_block(block: str, src: dict, content: str, pictures: Dict[str, str], counter: List[int]) -> str:
    b = _add_condition_row(block)
    b = _fill(b, {"source_number": f" {src['source']} ", "source_description": src["description"],
                  "source_condition": src.get("condition") or DASH,
                  "sample_number": ", ".join(src["samples"]), "laboratory_certificate": src["certificate"] or "missing",
                  "location": src["location"], "material": src["material"], "analysis_results": src["result"],
                  "quantity": src["quantity"] or "inspector"})
    b = b.replace(">This concerns<", ">" + escape(src["conclusion"]) + "<", 1)

    def table(m):
        t = m.group(0)
        if _has(t, "certificatenumber"):           # this source's own lab rows only
            items = [{"samplenumber": x["sample"], "certificatenumber": x["certificate"] or "missing",
                      "analysismethod": x["method"] or DASH, "analysisresult": x["result"], "sampleremarks": x["remarks"] or DASH,
                      "quantity": x["quantity"] or DASH} for x in src["lab"]]
            return repeat_row(t, items, {"samplenumber": DASH})
        if "Foto" in t and _has(t, "samplenumber"):
            return fill_photo_grid(t, src["photos"], photo_cell_widths(content, t), pictures, counter)
        return t
    return TABLE.sub(table, b)


def _fill_2_3_section(chunk: str, sec: dict, content: str, pictures: Dict[str, str], counter: List[int]) -> str:
    """One 2.3.x section of the template: the overview table once, the source block once per source."""
    rec = next((m for m in TABLE.finditer(chunk) if _has(m.group(0), "source_description")), None)
    head = chunk.rfind("&lt;source_number&gt;", 0, rec.start()) if rec else -1
    grid = next((m for m in TABLE.finditer(chunk, rec.end()) if "Foto" in m.group(0)), None) if rec else None
    if rec is None or head < 0 or grid is None:   # a template without that block: fill table by table
        return TABLE.sub(lambda m: _fill_section(m.group(0), sec), chunk)
    start = max(chunk.rfind("<text:p ", 0, head), chunk.rfind("<text:p>", 0, head), chunk.rfind("<text:h ", 0, head))
    before, block, after = chunk[:start], chunk[start:grid.end()], chunk[grid.end():]
    fill = lambda part: TABLE.sub(lambda m: _fill_section(m.group(0), sec), part)
    if not sec.get("sources"):
        tag = re.match(r"<(text:[ph])((?: [^>]*)?)>", block)
        middle = f"<{tag.group(1)}{tag.group(2)}>{escape(EMPTY_SECTION)}</{tag.group(1)}>"
    else:
        middle = "".join(_source_block(block, s, content, pictures, counter) for s in sec["sources"])
    return fill(before) + middle + fill(after)


def ensure_namespaces(content: str) -> str:
    """Images need the draw, xlink and svg namespaces on the root element; add the ones that are missing."""
    m = re.search(r"<office:document-content\b[^>]*>", content)
    if not m:
        return content
    tag = m.group(0)
    extra = "".join(f' xmlns:{k}="{v}"' for k, v in NS.items() if f"xmlns:{k}=" not in tag)
    return content[:m.end() - 1] + extra + content[m.end() - 1:] if extra else content


MANIFEST_EMPTY = ('<?xml version="1.0" encoding="UTF-8"?><manifest:manifest '
                  'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                  '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                  '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                  '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>'
                  '</manifest:manifest>')


def manifest_with_pictures(manifest: Optional[str], shas: List[str]) -> str:
    """Every Pictures/<sha>.jpg gets exactly one manifest:file-entry (image/jpeg)."""
    xml = manifest or MANIFEST_EMPTY
    entries = "".join(f'<manifest:file-entry manifest:full-path="Pictures/{sha}.jpg" manifest:media-type="image/jpeg"/>'
                      for sha in dict.fromkeys(shas) if f'manifest:full-path="Pictures/{sha}.jpg"' not in xml)
    return xml.replace("</manifest:manifest>", entries + "</manifest:manifest>", 1)


# ---------- intake and desk research: additions to project-specific parts (to confirm with Rolf) ----------
OPTIONS = Path(__file__).resolve().parent / "report_options.json"
VESSEL_ROWS = [("IMO Number", "imonumber"), ("Flag", "flag"), ("Year Built", "yearbuilt")]
DOC_KIND_LABEL = {"ga_drawing": "GA drawing", "previous_ihm": "Previous IHM", "sdoc_md": "SDoC / MD", "sds": "SDS",
                  "maintenance_record": "Maintenance record", "other": "Other"}
HM_LABEL = {"yes": "Yes", "no": "No", "unknown": "Unknown"}
PARA = re.compile(r"<text:p((?: [^>]*)?)/>|<text:p((?: [^>]*)?)>.*?</text:p>", re.S)
ANY_PLACEHOLDER = re.compile(r"&lt;[a-z_]+&gt;")


def report_options() -> Dict[str, bool]:
    import json
    try:
        return json.loads(OPTIONS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def add_vessel_rows(xml: str, lang: str = "en") -> str:
    """Project Information has no IMO Number, Flag or Year Built row: copy the Vessel Name row three times,
    right below it, each with its own label and placeholder (a project-specific table, not fixed text)."""
    from app import report_lang as L
    if "&lt;imonumber&gt;" in xml:
        return xml
    name = ">Naam schip/object<" if L.norm(lang) == "nl" else ">Vessel Name<"
    m = next((m for m in ROW.finditer(xml) if re.search(r"&lt;vessel_?name&gt;", m.group(0)) and name in m.group(0)), None)
    if m is None:
        raise ExportError(f"The template's project table has no '{name[1:-1]}' row with <vesselname>, so James cannot "
                          "add IMO number, flag and year built: nothing was exported.")
    rows = "".join(re.sub(r"&lt;vessel_?name&gt;", f"&lt;{ph}&gt;", m.group(0)).replace(name, f">{L.t(label, lang)}<", 1)
                   for label, ph in VESSEL_ROWS)
    return xml[:m.end()] + rows + xml[m.end():]


def _cell_text(cell: str, text: str) -> str:
    """A table cell with one paragraph holding text, keeping the cell's and the first paragraph's style."""
    p = PARA.search(cell)
    attrs = (p.group(1) if p.group(1) is not None else p.group(2) or "") if p else ""
    body = f"<text:p{attrs}>{escape(text)}</text:p>"
    start = re.match(r"<table:table-cell(?: [^>]*)?>", cell)
    if start is None:                                   # <table:table-cell .../>: give it content
        return cell[:-2] + ">" + body + "</table:table-cell>"
    return start.group(0) + body + "</table:table-cell>"


def _section_2_2(xml: str):
    """(start, end) of 2.2 (Results Client/Manager Consultation and Desk Research; in Dutch 'Vooronderzoek en
    overleg'), up to the 2.3 title, so the Desk Research part under its own 2.2 heading is included."""
    h = None
    for m in re.finditer(r"<text:(h|p)(?:\s[^>]*[^/])?>((?:(?!</text:\1>).)*)</text:\1>", xml, re.S):
        if "<text:a " in m.group(2) or "<text:tab" in m.group(2):          # the table of contents
            continue
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if re.match(r"2\.2\s", text) and re.search(r"Consultation|overleg", text):
            h = m
            break
    if not h:
        return None
    nxt = re.search(r"<text:[hp](?:\s[^>]*[^/])?>(?:<[^>]+>)*2\.3\s", xml[h.end():])
    return h.end(), h.end() + (nxt.start() if nxt else len(xml) - h.end())


def _consultation_table(xml: str, span):
    for m in TABLE.finditer(xml, span[0], span[1]):
        if "Name &amp; Rank" in m.group(0) or "Name & Rank" in m.group(0) or "Naam en functie" in m.group(0):
            return m
    return None


def fill_consultation(xml: str, rows: List[dict]) -> str:
    """The 2.2 table (Consultation | Name & Rank | Results), one row per consultation, filled by column
    position: the placeholder in column 1, 2, 3 gets consultation, name and rank, result."""
    span = _section_2_2(xml)
    t = _consultation_table(xml, span) if span else None
    if t is None:
        raise ExportError("The template has no consultation table in section 2.2: nothing was exported.")
    table = t.group(0)
    trs = list(ROW.finditer(table))
    tpl = next((r for r in trs if ANY_PLACEHOLDER.search(r.group(0))), trs[1] if len(trs) > 1 else None)
    if tpl is None:
        return xml
    data = [(r.get("consultation") or "", r.get("name_rank") or "", r.get("result") or "") for r in rows] or [(DASH, DASH, DASH)]
    built = []
    for values in data:
        cells, out, pos = list(CELL.finditer(tpl.group(0))), [], 0
        for i, c in enumerate(cells):
            cell = c.group(0)
            if i < len(values):
                first = ANY_PLACEHOLDER.search(cell)
                if first:                               # the template's placeholder in this column gets the value
                    rest = ANY_PLACEHOLDER.sub("", cell[first.end():])
                    cell = cell[:first.start()] + escape(values[i] or DASH) + rest
                elif not re.sub(r"<[^>]+>", "", cell).strip():
                    cell = _cell_text(cell, values[i] or DASH)
            out.append(tpl.group(0)[pos:c.start()] + cell)
            pos = c.end()
        built.append("".join(out) + tpl.group(0)[pos:])
    table = table[:tpl.start()] + "".join(built) + table[tpl.end():]
    return xml[:t.start()] + table + xml[t.end():]


DESK_ANCHOR = {"en": "presented in the following tables.",
               "nl": "De resultaten van het vooronderzoek vormen de basis voor de verdere visuele inspectie en monstername."}


def insert_desk_table(xml: str, rows: List[dict], lang: str = "en") -> str:
    """After '... presented in the following tables.' in 2.2 (Dutch: after the sentence that ends Rolf's 2.2):
    a table Document | Supplier/Component | Hazardous material present | Remark, styled like the consultation table."""
    from app import report_lang as L
    lang = L.norm(lang)
    if 'table:name="DeskFindings"' in xml:
        return xml
    span = _section_2_2(xml)
    t = _consultation_table(xml, span) if span else None
    sentence = re.search(r"<text:p[ >](?:(?!</text:p>).)*" + re.escape(DESK_ANCHOR[lang]) + r"(?:(?!</text:p>).)*</text:p>",
                         xml[span[0]:span[1]], re.S) if span else None
    if t is None or sentence is None:
        raise ExportError(f"Section 2.2 of the template has no consultation table or no sentence '{DESK_ANCHOR[lang]}', "
                          "so James cannot place the desk research table: nothing was exported.")
    table = t.group(0)
    trs = list(ROW.finditer(table))
    if len(trs) < 2:
        return xml
    head_cell = next(CELL.finditer(trs[0].group(0))).group(0)
    data_cell = next(CELL.finditer(trs[1].group(0))).group(0)
    open_tag = re.match(r"<table:table [^>]*>", table).group(0)
    open_tag = re.sub(r'table:name="[^"]*"', 'table:name="DeskFindings"', open_tag)
    col = re.search(r"<table:table-column [^>]*/>", table)
    cols = re.sub(r' table:number-columns-repeated="\d+"', "", col.group(0)) * 4 if col else ""
    row = lambda cell, values: "<table:table-row>" + "".join(_cell_text(cell, v) for v in values) + "</table:table-row>"
    tt = lambda x: L.t(x, lang)
    head = row(head_cell, [tt("Document"), tt("Supplier/Component"), tt("Hazardous material present"), tt("Remark")])
    body = "".join(row(data_cell, [r.get("document") or DASH, r.get("supplier_component") or DASH,
                                   tt(HM_LABEL.get(r.get("hm_present") or "", DASH)), r.get("remark") or DASH]) for r in rows) \
        or row(data_cell, [tt("No desk research findings recorded"), DASH, DASH, DASH])
    new = open_tag + cols + head + body + "</table:table>"
    at = span[0] + sentence.end()
    return xml[:at] + new + xml[at:]


def add_appendix_c(xml: str, documents: List[dict]) -> str:
    """Appendix C: a simple list of the desk research documents (name and kind), after its heading."""
    h = re.search(r"<text:h(?:\s[^>]*[^/])?>(?:(?!</text:h>).)*Appendix C(?:(?!</text:h>).)*</text:h>", xml, re.S)
    if not h:
        return xml
    nxt = re.search(r"<text:p( [^>]*)?>", xml[h.end():])
    style = (nxt.group(1) or "").rstrip("/").rstrip() if nxt else ""     # a self-closing <text:p .../> has no '/' to copy
    lines = [f"{d['name']} – {DOC_KIND_LABEL.get(d['kind'], d['kind'])}" for d in documents] or ["No desk research documents recorded."]
    paras = "".join(f"<text:p{style}>{escape(t)}</text:p>" for t in lines)
    return xml[:h.end()] + paras + xml[h.end():]


def _codes(codes: List[str], limit: int = 10, more: str = "and {n} more") -> str:
    return ", ".join(codes[:limit]) + (" " + more.format(n=len(codes) - limit) if len(codes) > limit else "")


SUMMARY_WORDS = {
    "en": {"concerns": "This report concerns {obj}, project {no}", "at": ", surveyed at {where}",
           "lines": "The laboratory reported {n} line(s); the inspector approved {a}", "rejected": ", rejected {n}",
           "open": " and {n} still await a decision", "above": "{n} above the threshold ({codes})",
           "below": "{n} below the threshold or detection limit", "unknown": "{n} to be classified by the inspector",
           "group": "{name}: {n} sample(s) ({codes}); ", "hazardous": "Hazardous materials above the threshold: ",
           "none": "none", "pchm": "{n} location(s) could not be sampled and are treated as potentially containing "
                                    "hazardous materials (PCHM).",
           "f_above": " {n} result(s) above the threshold", "f_approved": "; {n} approved lab result(s)",
           "f_for": " for {groups}", "f_pchm": "; {n} location(s) not sampled (PCHM).", "more": "and {n} more"},
    "nl": {"concerns": "Deze rapportage betreft {obj}, project {no}", "at": ", onderzocht te {where}",
           "lines": "Het laboratorium rapporteerde {n} regel(s); de inspecteur keurde er {a} goed", "rejected": ", wees er {n} af",
           "open": " en {n} wachten nog op een beslissing", "above": "{n} boven de grenswaarde ({codes})",
           "below": "{n} onder de grenswaarde of detectiegrens", "unknown": "{n} nog te classificeren door de inspecteur",
           "group": "{name}: {n} monster(s) ({codes}); ", "hazardous": "Gevaarlijke stoffen boven de grenswaarde: ",
           "none": "geen", "pchm": "{n} locatie(s) konden niet worden bemonsterd en worden behandeld als mogelijk "
                                   "gevaarlijk materiaal (PCHM).",
           "f_above": " {n} resultaat/resultaten boven de grenswaarde", "f_approved": "; {n} goedgekeurde labresultaten",
           "f_for": " voor {groups}", "f_pchm": "; {n} locatie(s) niet bemonsterd (PCHM).", "more": "en {n} meer"},
}


def project_summary(report: dict, lang: str = "en") -> Dict[str, str]:
    """A summary written from this project's own data: the object, the survey and the approved results.

    Only facts from the app: what was registered, what the inspector approved, what is above a threshold.
    Returns the paragraph under 'Summary' and the 'Survey Findings' line, in the report's language."""
    from app import report_lang as L
    w = SUMMARY_WORDS[L.norm(lang)]
    name_of = lambda n: L.t(n, lang)
    codes = lambda c: _codes(c, more=w["more"])
    info = dict(report["ihm"]["project"])
    v = lambda k: info.get(k) or ""
    rows = report["rows"]
    decided = [r for r in rows if r.get("decision")]
    approved = [r for r in decided if r["decision"]["state"] != "rejected"]
    rejected = len(decided) - len(approved)
    open_lines = len(rows) - len(decided)
    groups: Dict[str, dict] = {}
    for r in approved:
        for f in r["findings"]:
            g = groups.setdefault(f["name"], {"samples": [], "above": [], "below": 0, "unknown": 0})
            g["samples"].append(r["decision"]["sample"])
            if f["status"] in ("above", "at"):
                g["above"].append(r["decision"]["sample"])
            elif f["status"] == "below":
                g["below"] += 1
            else:
                g["unknown"] += 1
    where = ", ".join(x for x in (v("Survey Location"), v("Survey Period")) if x)
    obj = v("Vessel Name") + (f" ({v('Vessel Type')})" if v("Vessel Type") else "")
    parts = [w["concerns"].format(obj=obj, no=v("Project Number") or DASH)
             + (w["at"].format(where=where) if where else "") + "."]
    parts.append(w["lines"].format(n=len(rows), a=len(approved))
                 + (w["rejected"].format(n=rejected) if rejected else "")
                 + (w["open"].format(n=open_lines) if open_lines else "") + ".")
    for name, g in groups.items():
        bits = []
        if g["above"]:
            bits.append(w["above"].format(n=len(g["above"]), codes=codes(g["above"])))
        if g["below"]:
            bits.append(w["below"].format(n=g["below"]))
        if g["unknown"]:
            bits.append(w["unknown"].format(n=g["unknown"]))
        parts.append(w["group"].format(name=name_of(name), n=len(g["samples"]), codes=codes(g["samples"]))
                     + ", ".join(bits) + ".")
    hazardous = sorted({name_of(n) for n, g in groups.items() if g["above"]})
    pchm = len(report["ihm"]["limitations"])
    parts.append(w["hazardous"] + (", ".join(hazardous) if hazardous else w["none"]) + ".")
    if pchm:
        parts.append(w["pchm"].format(n=pchm))
    n_above = sum(len(g["above"]) for g in groups.values())
    findings = (w["f_above"].format(n=n_above)
                + (f" ({', '.join(hazardous)})" if hazardous else "")
                + w["f_approved"].format(n=len(approved))
                + (w["f_for"].format(groups=", ".join(name_of(g) for g in groups)) if groups else "")
                + w["f_pchm"].format(n=pchm))
    return {"paragraph": " ".join(parts), "findings": findings}


SUMMARY_HEAD = re.compile(r'(<text:([hp]) [^>]*>(?:Summary|Samenvatting)</text:\2>)(<text:p text:style-name="([^"]+)")')


def add_summary(xml: str, paragraph: str, lang: str = "en") -> str:
    """Put the project's own summary right under the 'Summary' ('Samenvatting') title; RVL's standard text follows."""
    if not SUMMARY_HEAD.search(xml):
        raise ExportError("The template has no 'Summary' / 'Samenvatting' title followed by text: nothing was exported.")
    return SUMMARY_HEAD.sub(lambda m: m.group(1) + f'<text:p text:style-name="{m.group(4)}">{escape(paragraph)}</text:p>'
                            + m.group(3), xml, count=1)


# Cover page (page 1): each row is "<label>:" plus an empty cell. Which value goes in which cell.
COVER = [("Project Number", "projectnumber"), ("Location", "surveylocation"), ("Survey Period", "surveyperiod"),
         ("Client", "clientname"), ("Interne autorisatie", "authorisation"), ("Internal Authorization", "authorisation"),
         # Dutch template (V.01): its first row is 'Project Number:' too, then the Dutch rows
         ("Projectnummer", "projectnumber"), ("Onderzoekslocatie", "surveylocation"),
         ("Naam schip/object", "vesselname"), ("Type schip/object", "vesseltype"), ("Opdrachtgever", "clientname")]


SIGN_ROWS = {"en": ("Technical Responsible Person:", "Date:"), "nl": ("Namens James:", "Datum:")}


def _fill_row_by_label(xml: str, label: str, value: str):
    """The first table row whose first cell reads exactly <label>: its empty value cell gets the value.
    Returns (xml, True) when the row was there."""
    for m in ROW.finditer(xml):
        cells = list(CELL.finditer(m.group(0)))
        if len(cells) < 2 or re.sub(r"<[^>]+>", "", cells[0].group(0)).strip() != label:
            continue
        row = m.group(0)
        c = cells[1]
        cell = _cell_text(c.group(0), value) if not re.sub(r"<[^>]+>", "", c.group(0)).strip() else c.group(0)
        row = row[:c.start()] + cell + row[c.end():]
        return xml[:m.start()] + row + xml[m.end():], True
    return xml, False


def fill_cover_page(xml: str, vessel: str, technical_responsible: str, signed_at: str = "", lang: str = "en") -> str:
    """Page 1 as in Rolf's report: the vessel name under the title instead of the word 'Object', the English
    label 'Internal Authorization', no 'Titelblad' left over, and 'On behalf of James: <name>' with the date
    when the report is signed. The new templates (V.01) have a signature table (Technical Responsible Person: /
    Date:, Dutch: Namens James: / Datum:): the name and date go in its value cells. The Dutch report keeps
    'Titelblad' and 'Interne autorisatie', which are Dutch."""
    from app import report_lang as L
    nl = L.norm(lang) == "nl"
    xml = re.sub(r"(<text:p [^>]*>)Object(?:<text:s/>)?(</text:p>)", lambda m: m.group(1) + escape(vessel or DASH) + m.group(2),
                 xml, count=1)
    if not nl:
        xml = xml.replace(">Interne autorisatie:<", ">Internal Authorization:<").replace(">Interne autorisatie<", ">Internal Authorization<")
        xml = re.sub(r"(<text:p [^>]*>(?:<text:bookmark[^>]*/>|<text:soft-page-break/>)*)Titelblad(</text:p>)", r"\1\2", xml, count=1)
    who, when = SIGN_ROWS["nl" if nl else "en"]
    plain = lambda r: re.sub(r"<[^>]+>", "", r)
    has_table = any(plain(m.group(0)).strip().startswith(who) for m in ROW.finditer(xml))
    if has_table:
        if technical_responsible:
            xml, _ = _fill_row_by_label(xml, who, technical_responsible)
        if signed_at:
            xml, _ = _fill_row_by_label(xml, when, signed_at)
        return xml
    if technical_responsible:
        xml = xml.replace("On behalf of James:</text:span>", "On behalf of James: " + escape(technical_responsible) + "</text:span>", 1)
    if signed_at:
        xml = re.sub(r"(<text:span [^>]*>Date:</text:span></text:p></table:table-cell><table:table-cell [^>]*>)<text:p ([^>]*)/>",
                     lambda m: m.group(1) + f"<text:p {m.group(2)}>{escape(signed_at)}</text:p>", xml, count=1)
    return xml


def _fill_cover(t: str, single: Dict[str, str]) -> str:
    def row(m: re.Match) -> str:
        r = m.group(0)
        text = re.sub(r"<[^>]+>", "", r)
        key = next((k for label, k in COVER if label in text), None)
        if key is None:
            return r
        # the last empty paragraph in the row is the value cell
        empties = list(re.finditer(r'<text:p text:style-name="([^"]+)"/>', r))
        if not empties:
            return r
        e = empties[-1]
        value = escape(str(single.get(key) or DASH))
        return r[:e.start()] + f'<text:p text:style-name="{e.group(1)}">{value}</text:p>' + r[e.end():]
    return ROW.sub(row, t)


def fill_styles(xml: str, report: dict, lang: str = "en") -> str:
    """Header and footer live in styles.xml. The template has 'Project nr. <26>', tab, '<Vessel>', tab, '<Type>'
    (Dutch: 'Projectnr. <26>', '<Schip>'); Rolf's report reads 'Project nr. 26-IHM-001 | <vessel> | <type>', then the
    page number. The spans from 'Project nr.' up to '<Type>' become one span with that text; the tabs before the page
    number stay. A placeholder left in a header or footer stops the export."""
    from app import report_lang as L
    info = dict(report["ihm"]["project"])
    v = lambda k: escape(info.get(k) or DASH)
    word = "Projectnr." if L.norm(lang) == "nl" else "Project nr."
    line = f"{word} {v('Project Number')} | {v('Vessel Name')} | {v('Vessel Type')}"

    def one(m: re.Match) -> str:
        p = m.group(0)
        a = re.search(r'<text:span text:style-name="([^"]+)">Project ?nr\. &lt;26&gt;', p)
        b = p.find("&lt;Type&gt;")
        if not a or b < 0:
            return p
        end = p.find("</text:span>", b) + len("</text:span>")
        return p[:a.start()] + f'<text:span text:style-name="{a.group(1)}">{line}</text:span>' + p[end:]
    xml = re.sub(r"<text:p\b[^>]*>(?:(?!</text:p>).)*Project ?nr\. &lt;26&gt;.*?</text:p>", one, xml, flags=re.S)
    xml = (xml.replace("&lt;26&gt;", v("Project Number")).replace("&lt;Vessel&gt;", v("Vessel Name") + " ")
              .replace("&lt;Schip&gt;", v("Vessel Name") + " ").replace("&lt;Type&gt;", v("Vessel Type")))
    left = sorted(set(re.findall(r"&lt;([A-Za-z0-9_]+)&gt;", xml)))
    if left:
        raise ExportError("The template's header or footer has a placeholder James does not know: "
                          + ", ".join(f"<{x}>" for x in left) + ". Nothing was exported.")
    return xml


OTHER_HEADING = "2.3.8 Other substances (no section of their own in the IHM template)"
OTHER_INTRO = ("Approved results of substances for which the IHM template has no section of its own, "
               "for example PAH (PAK) or TBT. The inspector decides how they are reported.")


def add_other_section(xml: str) -> str:
    """Copy section 2.3.7 (heading up to its photo grid) as 2.3.8 for results the template has no place for.

    Bookmarks are dropped and table names made unique in the copy, so the document stays valid."""
    hits = [m.start() for m in re.finditer(r"2\.3\.7", xml)]
    photos = [m for m in TABLE.finditer(xml) if "Foto" in m.group(0)]
    if len(hits) < 2 or not photos:
        return xml
    start = xml.rfind("<text:h ", 0, hits[-1])
    end = photos[-1].end()
    if start < 0 or end <= start:
        return xml
    block = xml[start:end]
    first_table = block.find("<table:table ")
    head_end = block.find("</text:h>") + len("</text:h>")
    heading = re.sub(r">[^<>]*2\.3\.7[^<>]*<", ">" + escape(OTHER_HEADING) + "<", block[:head_end], count=1)
    style = re.search(r'<text:p text:style-name="([^"]+)"', block)
    intro = f'<text:p text:style-name="{style.group(1)}">{escape(OTHER_INTRO)}</text:p>' if style else ""
    copy = heading + intro + block[first_table:]
    copy = copy.replace("Radioactive Materials", "Other substances")
    copy = re.sub(r"<text:bookmark(?:-start|-end)? [^>]*/>", "", copy)
    copy = re.sub(r'table:name="([^"]+)"', r'table:name="\1_other"', copy)
    return xml[:end] + copy + xml[end:]


def export(report: dict, template: Optional[Path] = None, lang: str = "en") -> bytes:
    """The filled template as .odt bytes, in English (default) or Dutch ('nl').
    Raises FileNotFoundError when the template is not there, ExportError when the template lacks a part James needs
    or a Source Record would be missing or doubled."""
    from app import report_lang as L
    lang = L.norm(lang)
    path = Path(template) if template else template_path(lang)
    if not path.is_file():
        var = "JAMES_IHM_TEMPLATE_NL" if lang == "nl" else "JAMES_IHM_TEMPLATE_EN"
        raise FileNotFoundError(f"the {'Dutch' if lang == 'nl' else 'English'} IHM template was not found at {path}. "
                                f"Put RVL's template there, or set {var} to its path. It is not kept in the repository.")
    with zipfile.ZipFile(path) as src:
        content = src.read("content.xml").decode("utf-8")
        opts, ihm = report_options(), report["ihm"]
        sample_layout = opts.get("source_layout", "sample_report") == "sample_report" and "source_model" in report
        sections = report["ihm"]["sections"]
        n = 7
        if sample_layout:
            from app import export_sources as es
            content = es.add_rolf_sections(content, bool(es.other_sources(report["source_model"], opts)), lang)
            content = es.rename_appendices(content, lang)
        elif len(sections) > 7 and (sections[7]["samples"] or sections[7]["lab"] or sections[7]["records"]):
            content = add_other_section(content)
            n = 8
        content = ensure_namespaces(content)
        if opts.get("vessel_rows", True):
            content = add_vessel_rows(content, lang)
        if opts.get("desk_findings_table", True):
            content = insert_desk_table(content, ihm.get("desk_findings", []), lang)    # before the 2.2 table is filled
        content = fill_consultation(content, ihm.get("consultation", []))
        if opts.get("appendix_c_list", True) and not sample_layout:
            content = add_appendix_c(content, ihm.get("documents", []))
        pictures: Dict[str, str] = {}
        if sample_layout:                 # R5/R6: the report built from the sources, as in Rolf's sample report
            model = report["source_model"]
            content = es.fill_sections(content, model, opts, pictures, lang)
            ihm = report["ihm"] = dict(ihm, part1=es.part1_items(model, opts, lang), limitations=es.restriction_items(model, lang))
            content = es.replace_tables_15_16(content, model, lang)
            content = es.add_total_sentence(content, model, lang)
            content = es.add_registers(content, model, ihm.get("documents", []), DOC_KIND_LABEL, lang)
        project = dict(ihm["project"])
        content = fill_cover_page(content, project.get("Vessel Name") or "",
                                  (report.get("signed") or {}).get("by") or project.get("Technical Responsible Person") or "",
                                  ((report.get("signed") or {}).get("at") or "")[:10], lang)
        content = build_content(content, report, n, pictures, sections_done=sample_layout, lang=lang)
        if sample_layout:                 # the last check: every shown source exactly once, none extra
            es.check_records(content, report["source_model"], opts, lang)
        styles = fill_styles(src.read("styles.xml").decode("utf-8"), report, lang) if "styles.xml" in src.namelist() else None
        import io
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as dst:
            # ODF rule: 'mimetype' first and uncompressed, so office programs recognise the file
            dst.writestr(zipfile.ZipInfo("mimetype"), src.read("mimetype"), compress_type=zipfile.ZIP_STORED)
            names = set(src.namelist())
            manifest = manifest_with_pictures(src.read("META-INF/manifest.xml").decode("utf-8")
                                              if "META-INF/manifest.xml" in names else None, list(pictures))
            for item in src.infolist():               # the template's own entries, in their order and dates
                if item.filename == "mimetype":
                    continue
                if item.filename == "content.xml":
                    data = content.encode("utf-8")
                elif item.filename == "styles.xml" and styles is not None:
                    data = styles.encode("utf-8")
                elif item.filename == "META-INF/manifest.xml":
                    data = manifest.encode("utf-8")
                else:
                    data = src.read(item.filename)
                dst.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
            if "META-INF/manifest.xml" not in names:
                dst.writestr(zipfile.ZipInfo("META-INF/manifest.xml", date_time=FIXED_DATE), manifest,
                             compress_type=zipfile.ZIP_DEFLATED)
            for sha, path in pictures.items():          # the photos, once each, in the order the report shows them
                if f"Pictures/{sha}.jpg" not in names:
                    dst.writestr(zipfile.ZipInfo(f"Pictures/{sha}.jpg", date_time=FIXED_DATE), Path(path).read_bytes(),
                                 compress_type=zipfile.ZIP_STORED)
    return buf.getvalue()
