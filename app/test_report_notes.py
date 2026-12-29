"""E-fix (29 Dec 2026): three things the template gap list (chunk E) found in the export.

1. "Fictitious data." shows on every report unless the project holds real data, and a project can only be
   marked real while the global switch JAMES_REAL_DATA_ALLOWED=1 is on (it stays off: CLAUDE.md rule 6).
2. The lab's own remark on a lab line is shown in the Source Record ("Laboratory remarks"), only when there is one.
3. Appendix E (VSCP) is a plan: it is never filled with the I-3 sources, and an empty one says so.
Fictional data only.
"""
import io
import os
import re
import unittest
import zipfile
from unittest import mock

from app import export_sources as es
from app.export_odt import template_path
from app.server import Service

BY = "Inspector Test"
HAS_TEMPLATES = template_path("en").is_file() and template_path("nl").is_file()
NOTE = {"en": "Fictitious data.", "nl": "Fictieve gegevens."}
SWITCH_OFF = mock.patch.dict(os.environ, {"JAMES_REAL_DATA_ALLOWED": ""})
SWITCH_ON = mock.patch.dict(os.environ, {"JAMES_REAL_DATA_ALLOWED": "1"})


def text_of(data: bytes) -> str:
    xml = zipfile.ZipFile(io.BytesIO(data)).read("content.xml").decode()
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", xml)).replace("&amp;", "&")


def project(s: Service, **extra) -> int:
    return s.new_project({"project": "J-26-994", "name": "MV Example (fictitious)", "loc_port": "Rotterdam",
                          "loc_country": "Netherlands", **extra})


def one_report(s: Service, oid: int, remarks: str = "") -> int:
    s.add_sample({"code": "MM-1", "source": "01", "location": "Engine room", "part": "Flange", "material": "Gasket",
                  "status": "sampled", "quantity": "4", "unit": "pcs"}, BY, object_id=oid)
    head = "Columns: id | description | result | remarks\n---\n" if remarks else "---\n"
    line = "MM-1 | Flange gasket | Chrysotile detected" + (f" | {remarks}" if remarks else "")
    rid = s.ingest("L-TEST-E", head + line, object_id=oid)
    s.decide(rid, 0, "approve", BY, None, "")
    return rid


class RealDataSwitch(unittest.TestCase):

    def setUp(self):
        self.s = Service(":memory:")

    def test_a_new_project_is_fictional(self):
        with SWITCH_OFF:
            oid = project(self.s)
            self.assertEqual(self.s.store.project_info(oid)["real_data"], "")
            self.assertFalse(self.s.is_real_data(oid))

    def test_real_data_cannot_be_set_while_the_switch_is_off(self):
        with SWITCH_OFF:
            with self.assertRaisesRegex(ValueError, "Real data is not allowed yet"):
                project(self.s, real_data="yes")
            oid = project(self.s)
            with self.assertRaisesRegex(ValueError, "Real data is not allowed yet"):
                self.s.update_project({"real_data": "yes"}, BY, oid)
            self.assertEqual(self.s.store.project_info(oid)["real_data"], "")
            self.s.update_project({"real_data": ""}, BY, oid)           # setting it to fictional is always allowed

    def test_with_the_switch_on_a_project_can_be_real_and_off_again(self):
        with SWITCH_ON:
            oid = project(self.s, real_data="yes")
            self.assertTrue(self.s.is_real_data(oid))
        with SWITCH_OFF:                                                 # switch off again: fictional again
            self.assertFalse(self.s.is_real_data(oid))


@unittest.skipUnless(HAS_TEMPLATES, "RVL's IHM templates are not on this computer")
class FictitiousNoteInTheReport(unittest.TestCase):

    def setUp(self):
        self.s = Service(":memory:")

    def test_the_demo_ship_and_a_default_project_say_fictitious_data(self):
        with SWITCH_OFF:
            demo = self.s.view(None, self.s.demo_object)["report"]["id"]
            rid = one_report(self.s, project(self.s))
            for lang in ("en", "nl"):
                self.assertIn(NOTE[lang], text_of(self.s.export(demo, lang)[0]), lang)
                self.assertIn(NOTE[lang], text_of(self.s.export(rid, lang)[0]), lang)

    def test_a_real_project_with_the_switch_on_has_no_note(self):
        with SWITCH_ON:
            rid = one_report(self.s, project(self.s, real_data="yes"))
            for lang in ("en", "nl"):
                t = text_of(self.s.export(rid, lang)[0])
                self.assertNotIn(NOTE[lang], t, lang)
                self.assertIn("James", t)                               # the rest of the Notes line stays
        with SWITCH_OFF:
            self.assertIn(NOTE["en"], text_of(self.s.export(rid, "en")[0]))


class LaboratoryRemarks(unittest.TestCase):

    def rows(self, remarks):
        s = Service(":memory:")
        oid = project(s)
        one_report(s, oid, remarks)
        src = next(x for x in s.source_model(oid) if x["no"] == "01")
        return dict(es.record_rows(src, "en")), dict(es.record_rows(src, "nl"))

    def test_a_remark_is_shown_in_english_and_dutch(self):
        en, nl = self.rows("Sample too small for a second analysis")
        self.assertEqual(en["Laboratory remarks"], "Sample too small for a second analysis")
        self.assertEqual(nl["Opmerkingen laboratorium"], "Sample too small for a second analysis")   # the lab's text as written

    def test_no_remark_no_row(self):
        en, nl = self.rows("")
        self.assertNotIn("Laboratory remarks", en)
        self.assertNotIn("Opmerkingen laboratorium", nl)


@unittest.skipUnless(HAS_TEMPLATES, "RVL's IHM templates are not on this computer")
class TheVSCPIsAPlan(unittest.TestCase):
    """On the demo ship, with one extra fictional lab line that makes B04 (engine-room bulkhead board) a
    confirmed I-3 source: the data that actually triggered the bug."""

    def setUp(self):
        self.s = Service(":memory:")
        oid = self.s.demo_object
        self.rid = self.s.view(None, oid)["report"]["id"]
        for x in self.s.view(self.rid, oid)["report"]["rows"]:
            self.s.decide(self.rid, x["idx"], "approve" if x["proposal"]["sample"] else "reject", BY, None, "")
        extra = self.s.ingest("L-26-4999 (fictitious)", "---\nMM-4 | Fire-resistant board, grey | Chrysotile detected",
                              object_id=oid)
        self.s.decide(extra, 0, "approve", BY, None, "")
        self.oid = oid

    def vscp_rows(self, lang):
        """The VSCP's body rows (without its header rows) and the text of the whole report."""
        data = self.s.export(self.rid, lang)[0]
        xml = zipfile.ZipFile(io.BytesIO(data)).read("content.xml").decode()
        head = "Material to Check" if lang == "en" else "Verdacht materiaal"
        t = next(t for t in re.findall(r"<table:table .*?</table:table>", xml, re.S) if head in t)
        rows = [[re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<table:table-cell.*?</table:table-cell>", r, re.S)]
                for r in re.findall(r"<table:table-row.*?</table:table-row>", t, re.S)]
        return [r for r in rows if r and r[0] != "Zone"], text_of(data)

    def test_b04_is_a_confirmed_i3_source(self):
        b04 = next(x for x in self.s.source_model(self.oid) if x["no"] == "B04")
        self.assertEqual((b04["kind"], b04["fields"]["ihm_part"]), ("confirmed", "I-3"))

    def test_the_vscp_holds_no_i3_rows_and_says_it_is_empty(self):
        for lang, sentence in (("en", "No sampling plan rows recorded."),
                               ("nl", "Geen regels in het bemonsteringsplan vastgelegd.")):
            rows, text = self.vscp_rows(lang)
            self.assertEqual(rows, [[sentence] + ["–"] * 8], lang)          # one row, no spare dash row
            self.assertNotIn("Fire-resistant board", " ".join(c for r in rows for c in r))
            self.assertIn("Fire-resistant board", text)                    # B04 is still in the report (Part I, 2.3.1)


if __name__ == "__main__":
    unittest.main()
