"""tools/compare_structure.py on two small FICTIONAL .odt files built here (nothing from data_from_rolf/).

The 'reference' mimics the structure of a client report; the 'james' file matches part of it. Every cell value
contains SECRET, so the tests can check that the output shows structure only, never content."""
import contextlib
import io
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools import compare_structure as cs

NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
      'xmlns:xlink="http://www.w3.org/1999/xlink"')


def h(text, level=1):
    return f'<text:h text:outline-level="{level}">{text}</text:h>'


def p(text, style="Standard"):
    return f'<text:p text:style-name="{style}">{text}</text:p>'


def table(*rows, image=False):
    out = []
    for r in rows:
        cells = "".join(f"<table:table-cell>{p(c)}</table:table-cell>" for c in r)
        out.append(f"<table:table-row>{cells}</table:table-row>")
    img = ('<table:table-row><table:table-cell><text:p><draw:frame><draw:image xlink:href="Pictures/x.jpg"/>'
           '</draw:frame></text:p></table:table-cell><table:table-cell/></table:table-row>') if image else ""
    return f'<table:table table:name="T">{img}{"".join(out)}</table:table>'


def merged_row(text):
    return (f'<table:table-row><table:table-cell table:number-columns-spanned="2">{p(text)}</table:table-cell>'
            '<table:covered-table-cell/></table:table-row>')


def build(path: Path, body: str, footer: str) -> str:
    content = (f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {NS}>'
               '<office:automatic-styles><style:style style:name="P1" style:family="paragraph" '
               'style:parent-style-name="Kop2"/></office:automatic-styles>'
               f'<office:body><office:text>{body}</office:text></office:body></office:document-content>')
    styles = (f'<?xml version="1.0" encoding="UTF-8"?><office:document-styles {NS}><office:styles>'
              '<style:style style:name="Kop2" style:family="paragraph" style:default-outline-level="2"/>'
              '</office:styles><office:master-styles><style:master-page style:name="Standard">'
              f'<style:footer>{footer}</style:footer></style:master-page></office:master-styles></office:document-styles>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        z.writestr("content.xml", content)
        z.writestr("styles.xml", styles)
    return str(path)


REFERENCE_BODY = "".join([
    '<text:table-of-content><text:p>2.1 Method SECRET-TOC 10</text:p></text:table-of-content>',
    h("1 Introduction"), h("2.1 Method", 2), p("2.2 Desk Research", style="P1"),       # a heading by style
    h("This is body text that Word saved as a heading."),
    table(["No.", "Location", "Materials"], ["01", "SECRET-deck", "SECRET-lead"]),
    table(["Term", "Description"], ["SECRET-term", "SECRET-meaning"]),
    h("2.3.1 Asbestos", 3),
    h("Source 07 – SECRET fictional pipe", 2),
    table(["Description", "Details"], ["IHM category / reference", "SECRET-I-2"], ["Drawing reference", "SECRET-A1"]),
    table(["Overview | XX01", "Detail | XX01"], image=True),
    h("3 Limitations"),
])
JAMES_BODY = "".join([
    h("1 Introduction"), h("1.2 Extra chapter", 2), h("2.1 Method", 2),
    table(["No.", "Location", "Materials"], ["1", "SECRET-room", "SECRET-zinc"]),
    table(["Sample", "Result", "Remarks"], ["SECRET-1", "SECRET-2", "SECRET-3"]),
    # James's layout: the Source heading sits in an outer table, the field table is nested in it
    '<table:table><table:table-row><table:table-cell>', p("Source B01 – Asbestos Source Record"),
    '<table:table><table:table-row><table:table-cell>' + p("Description") + '</table:table-cell><table:table-cell>'
    + p("Details") + '</table:table-cell></table:table-row>'
    '<table:table-row><table:table-cell>' + p("Drawing reference") + '</table:table-cell><table:table-cell>'
    + p("SECRET-B2") + '</table:table-cell></table:table-row>'
    '<table:table-row><table:table-cell>' + p("Condition") + '</table:table-cell><table:table-cell>'
    + p("SECRET-good") + '</table:table-cell></table:table-row>'
    + merged_row("SECRET conclusion sentence.") + '</table:table>',
    '</table:table-cell></table:table-row></table:table>',
    p("Foto | F-012 · MM-1 – SECRET pipe photo"),
    h("3 Limitations"),
])
REF_FOOTER = '<text:p>Project nr. SECRET-P1 | SECRET-ship | SECRET-type<text:tab/><text:page-number>1</text:page-number></text:p>'
JAMES_FOOTER = '<text:p>Project nr. SECRET-P2 SECRET-ship<text:tab/><text:page-number>1</text:page-number></text:p>'


class CompareStructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cls.ref_path = build(d / "reference.odt", REFERENCE_BODY, REF_FOOTER)
        cls.james_path = build(d / "james.odt", JAMES_BODY, JAMES_FOOTER)
        cls.ref, cls.james = cs.Structure(cls.ref_path), cs.Structure(cls.james_path)
        cls.result = cs.compare(cls.james, cls.ref)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_headings_by_tag_or_style_skip_toc_and_body_text(self):
        self.assertEqual([t for t, _ in self.ref.headings],
                         ["1 Introduction", "2.1 Method", "2.2 Desk Research", "2.3.1 Asbestos", "3 Limitations"])
        hit, missing, extra = self.result["Headings"]
        self.assertEqual((hit, missing, extra), (["1 Introduction", "2.1 Method", "3 Limitations"],
                                                 ["2.2 Desk Research", "2.3.1 Asbestos"], ["1.2 Extra chapter"]))

    def test_tables_by_column_names_or_first_label(self):
        self.assertEqual(self.ref.tables, ["columns: No. | Location | Materials", "2 columns, first label: Term"])
        self.assertEqual(cs.scores(self.result)["Tables"], "1/2")
        self.assertEqual(self.result["Tables"][2], ["columns: Sample | Result | Remarks"])

    def test_source_records_pattern_and_fields(self):
        self.assertEqual(self.ref.source_patterns, ["Source <dd> – <application>"])
        self.assertEqual(self.james.source_patterns, ["Source <letter><dd> – <group> Source Record"])
        self.assertEqual(self.ref.source_fields, ["IHM category / reference", "Drawing reference"])
        self.assertEqual(self.james.source_fields, ["Drawing reference", "Condition"])   # not the merged conclusion
        self.assertEqual(cs.scores(self.result)["Source Record fields"], "1/2")

    def test_captions_and_footer_as_patterns(self):
        self.assertEqual(self.ref.captions, ["Overview | <code>", "Detail | <code>"])
        self.assertEqual(self.james.captions, ["Foto | <photo> · <code> – <text>"])
        self.assertEqual(self.ref.footers, ["Project nr. <value> | <value> | <value> <page>"])
        self.assertEqual(self.james.footers, ["Project nr. <value> <page>"])

    def test_pattern_helpers(self):
        cap = lambda t: cs.caption_pattern(cs.CAPTION.match(t))
        self.assertEqual(cap("Overview | MM01"), "Overview | <code>")
        self.assertEqual(cap("Overview | CR6-1 (illustrative) | more"), "Overview | <code> <text>")
        self.assertEqual(cap("Foto | no photo"), "Foto | <text>")
        self.assertEqual(cs.footer_pattern("<page>"), "<page>")

    def test_report_shows_structure_never_content(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cs.main([self.james_path, self.ref_path, "--all"]), 0)
        text = out.getvalue()
        self.assertNotIn("SECRET", text)
        self.assertRegex(text, r"Overall\s+\d+/\d+\s+\(\d+%\)")
        self.assertIn("2.3.1 Asbestos", text)
        self.assertEqual(cs.scores(self.result)["Overall"], "5/13 (38%)")


if __name__ == "__main__":
    unittest.main()
