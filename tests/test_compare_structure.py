"""Tests for tools/compare_structure.py, on two small FICTIONAL .odt files built here.

No file from data_from_rolf/ is used: the fixtures only copy the kind of structure a report has.
"""
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.compare_structure import compare, extract, heading_pattern, score_line


def _cell(t):
    return f"<table:table-cell><text:p>{t}</text:p></table:table-cell>"


def _row(*cells):
    return "<table:table-row>" + "".join(_cell(c) for c in cells) + "</table:table-row>"


def _table(*rows):
    return '<table:table table:name="t">' + "".join(rows) + "</table:table>"


def _h(text, level=2):
    return f'<text:h text:outline-level="{level}">{text}</text:h>'


def _odt(path: Path, body: str, footer: str) -> str:
    content = ('<office:document-content xmlns:office="o" xmlns:text="t" xmlns:table="b"><office:body><office:text>'
               + body + "</office:text></office:body></office:document-content>")
    styles = f'<office:document-styles><style:footer><text:p>{footer}</text:p></style:footer></office:document-styles>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("content.xml", content)
        z.writestr("styles.xml", styles)
    return str(path)


REFERENCE = (_h("2.3.1 Asbestos") + _h("Source 01 – Invented gasket", 3)
             + _table(_row("Description", "Details"), _row("IHM category / reference", "I-2"),
                      _row("Identification status", "Confirmed"))
             + _table(_row("Overview | XX01", "Detail | XX01"))
             + _h("5.1 Conclusions")
             + _table(_row("Classification", "Number of Sources"), _row("PCHM", "1")))

JAMES = (_h("2.3.1 Asbestos") + "<text:p>Source B01 – Asbestos Source Record</text:p>"
         + _table(_row("Description", "Details"), _row("Source Description", "Invented"),
                  _row("Identification status", "Confirmed"))
         + _table(_row("Foto | XX-1", "Foto | XX-1"))
         + _h("5.1 Conclusions"))


class CompareStructure(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ref = _odt(self.tmp / "ref.odt", REFERENCE, "Project nr. 01 | Ship | Type")
        self.james = _odt(self.tmp / "james.odt", JAMES, "Project nr. 01 Ship Type")

    def test_scores_each_part(self):
        r = compare(extract(self.james), extract(self.ref))
        self.assertEqual((r["headings"]["matched"], r["headings"]["reference"]), (2, 2))
        self.assertEqual((r["tables"]["matched"], r["tables"]["reference"]), (1, 2))
        self.assertIn("Classification | Number of Sources", r["tables"]["missing"])
        self.assertEqual((r["record_fields"]["matched"], r["record_fields"]["reference"]), (1, 2))
        self.assertIn("IHM category / reference", r["record_fields"]["missing"])
        self.assertEqual(r["captions"]["missing"], ["Detail | CODE", "Overview | CODE"])
        self.assertEqual((r["footer"]["matched"], r["footer"]["reference"]), (0, 1))
        self.assertEqual(r["source_records"], {"james": 1, "reference": 1})

    def test_identical_files_score_full(self):
        r = compare(extract(self.ref), extract(self.ref))
        self.assertEqual(score_line(r), "headings 2/2 · tables 2/2 · record_fields 2/2 · captions 2/2 · footer 1/1")

    def test_output_never_holds_cell_content(self):
        r = compare(extract(self.james), extract(self.ref))
        text = str(r)
        for secret in ("Invented gasket", "XX01", "XX-1", "Confirmed", "PCHM"):
            self.assertNotIn(secret, text)

    def test_source_headings_become_a_pattern(self):
        self.assertEqual(heading_pattern("Source 07 – Invented flange gaskets"), "Source NN – …")
        self.assertEqual(heading_pattern("2.3.1 AsbestosThe asbestos survey has been done"), "2.3.1 Asbestos")

    def test_body_sentences_with_a_heading_style_are_ignored(self):
        body = _h("All work with hazardous materials shall be carried out by people who are trained for it.")
        path = _odt(self.tmp / "p.odt", body, "")
        self.assertEqual(extract(path)["headings"], [])


if __name__ == "__main__":
    unittest.main()
