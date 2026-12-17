"""Tests for tools/compare_text.py, on small FICTIONAL .odt files built here.

No file from data_from_rolf/ is used: the sentences below are invented.
"""
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.compare_text import compare, extract, normalise, score_line


def _odt(path: Path, body: str) -> str:
    content = ('<office:document-content xmlns:office="o" xmlns:text="t" xmlns:table="b"><office:body><office:text>'
               + body + "</office:text></office:body></office:document-content>")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("content.xml", content)
    return str(path)


def _h(text):
    return f'<text:h text:outline-level="1">{text}</text:h>'


def _p(text):
    return f"<text:p>{text}</text:p>"


REFERENCE = (_p("This invented report covers the vessel MV Example One in full.")
             + _h("2 Survey results")
             + _p("The assessment is based on visual inspection and invented documentation.")
             + _p("Sample MM-1 contains 12 percent of an invented fibre type.")
             + _p("Apply the invented controls before removal of the panels.")
             + '<table:table table:name="t"><table:table-row><table:table-cell>'
             + _p("A table cell sentence that must be ignored here.") + "</table:table-cell></table:table-row></table:table>"
             + _h("Appendix A. Invented locations")
             + _p("The drawings show where every invented source was found."))

JAMES = (_p("This invented report covers the vessel MV Example One in full.")
         + _h("2 Survey results")
         + _p("The assessment is based on visual inspection and invented project documentation.")
         + _p("Sample PBS03 contains 4 percent of an invented fibre type.")
         + _p("James adds a sentence of its own that the reference does not have."))


class CompareTextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.ref = extract(_odt(d / "ref.odt", REFERENCE))
        self.james = extract(_odt(d / "james.odt", JAMES))

    def tearDown(self):
        self.tmp.cleanup()

    def test_sentences_are_grouped_per_chapter_and_tables_skipped(self):
        self.assertEqual(list(self.ref), ["Front", "2", "Appendix A"])
        self.assertEqual(len(self.ref["2"]), 3)                        # the table cell sentence is not counted

    def test_numbers_and_codes_do_not_count_as_differences(self):
        self.assertEqual(normalise("Sample MM-1 contains 12 percent."), normalise("Sample PBS03 contains 4 percent."))

    def test_outcomes(self):
        r = compare(self.james, self.ref)
        self.assertEqual(r["chapters"]["Front"]["same"], 1)
        two = r["chapters"]["2"]
        self.assertEqual((two["same"], two["close"], two["missing"]), (1, 1, 1))   # code sentence / one word / missing
        self.assertEqual(r["chapters"]["Appendix A"]["missing"], 1)
        self.assertEqual(r["total"]["extra"], 1)
        self.assertTrue(score_line(r).startswith("Text: same 2/5"))

    def test_counts_never_contain_the_sentences(self):
        r = compare(self.james, self.ref)
        safe = {c: {k: v[k] for k in ("same", "close", "missing")} for c, v in r["chapters"].items()}
        self.assertNotIn("invented", str(safe) + score_line(r))


if __name__ == "__main__":
    unittest.main()
