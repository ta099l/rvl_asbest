"""Tests for app/export_sources.py: the report in the layout of Rolf's sample report (R5/R6).

Fictional sources only. They copy the STRUCTURE of a source (Service.source_model), never real content.
"""
import re
import unittest

from app import export_sources as es


def src(no, kind="confirmed", **kw):
    """One fictional source as Service.source_model gives it."""
    fields = {"application": "Exhaust pipe", "description": "Insulation", "quantity": "12", "unit": "m",
              "ihm_part": "I-3", "ihm_reference": "EU Annex I – Asbestos", "condition": "Damaged",
              "drawing": "GA-02 pos 4"}
    fields.update(kw.pop("fields", {}))
    base = {"no": f"B{no:02d}", "display_no": f"{no:02d}", "kind": kind, "fields": fields,
            "samples": [{"code": f"MM-{no}", "type": "Bulk material sample", "deck": "Deck 2",
                         "location": "Engine room"}],
            "lab": [{"method": "Asbestos (NEN 5896)", "result": "Chrysotile 10–15%"}],
            "findings": [{"key": "asbestos", "status": "above", "text": "Chrysotile 10–15%"}],
            "certificates": ["C-0001"], "photos": [], "section": "2.3.1"}
    base.update(kw)
    return base


class ShownTests(unittest.TestCase):
    def test_negative_sources_are_left_out_by_default(self):
        model = [src(1), src(2, "negative"), src(3, "pchm")]
        self.assertEqual([s["no"] for s in es.shown(model, {})], ["B01", "B03"])
        self.assertEqual(len(es.shown(model, {"show_negative_sources": True})), 3)

    def test_open_source_without_an_approved_result_is_not_reported(self):
        model = [src(1, "open", lab=[]), src(2, "open")]
        self.assertEqual([s["no"] for s in es.shown(model, {})], ["B02"])

    def test_sources_are_sorted_by_number_not_by_text(self):
        model = [src(10), src(2), src(1)]
        self.assertEqual([s["display_no"] for s in es.by_number(model)], ["01", "02", "10"])


class RecordTests(unittest.TestCase):
    def test_rows_follow_rolfs_order(self):
        labels = [k for k, _ in es.record_rows(src(1))]
        self.assertEqual(labels[:3], ["IHM category / reference", "Deck level / location", "Material / use"])
        self.assertLess(labels.index("Laboratory certificate"), labels.index("Estimated quantity"))
        self.assertEqual(labels[-1], "Drawing reference")

    def test_pchm_source_says_not_analysed(self):
        rows = dict(es.record_rows(src(5, "pchm", lab=[], certificates=[])))
        self.assertIn("PCHM", rows["Analysis method / result"])
        self.assertEqual(rows["Laboratory certificate"], "Not applicable")

    def test_large_lab_values_get_a_thousands_separator_but_ambiguous_ones_are_left(self):
        self.assertEqual(es.format_result("Pb 1400 mg/kg"), "Pb 1,400 mg/kg")
        self.assertEqual(es.format_result("Pb 1,400 mg/kg"), "Pb 1,400 mg/kg")

    def test_photo_captions(self):
        s = src(1, photos=[{"file": "a.jpg", "sample": "MM-1"}, {"file": "b.jpg", "sample": "MM-1"},
                           {"file": "c.jpg"}, {"name": "no file"}])
        self.assertEqual([p["caption"] for p in es.photo_items(s)],
                         ["Overview | MM-1", "Detail | MM-1", "Detail 2 | MM-1"])


class TableTests(unittest.TestCase):
    def test_table15_counts_per_classification(self):
        model = [src(1), src(2, fields={"ihm_reference": ""}), src(3, "pchm"), src(4, "negative")]
        rows = dict(es.table15_rows(model))
        self.assertEqual(rows["IHM – Confirmed hazardous materials"], "1")
        self.assertEqual(rows["Additional HazMat – Confirmed hazardous materials"], "1")
        self.assertEqual(rows["IHM – Potentially Containing Hazardous Materials (PCHM)"], "1")
        self.assertEqual(rows["Total"], "3")

    def test_table16_lists_table_b_sources_only_sorted_by_line(self):
        lead = src(8, fields={"ihm_reference": "IMO Table B-3", "application": "Railing", "unit": "m2"},
                   findings=[{"key": "pb", "status": "above", "text": "Pb"}])
        radio = src(11, fields={"ihm_reference": "", "application": "Smoke detectors"},
                    findings=[{"key": "radio", "status": "above", "text": ""}])
        rows = es.table16_rows([radio, src(1), lead])
        self.assertEqual([r[0] for r in rows], ["08", "11"])             # asbestos (Table A) is not in it
        self.assertEqual(rows[0][-1], "B-3")
        self.assertEqual(rows[1][-1], "B-8")
        self.assertIn("Lead – Railing", rows[0][1])

    def test_part1_rows_use_the_source_number_and_the_code(self):
        items = es.part1_items([src(1), src(5, fields={"ihm_part": "I-2"})], {})
        self.assertEqual(items["I-3"][0]["cells"]["no"], "01")
        self.assertEqual(items["I-3"][0]["cells"]["remarks"], "MM-1 – Chrysotile detected")
        self.assertEqual(items["I-2"][0]["cells"]["no"], "05")

    def test_restrictions_include_pchm_and_partly_accessible_sources(self):
        model = [src(1), src(3, "pchm"), src(4, fields={"accessibility": "Partially accessible"})]
        out = [x["cells"] for x in es.restriction_items(model)]
        self.assertEqual([x["restriction_number"] for x in out], ["R01", "R02"])
        self.assertIn("Source 03", out[0]["location"])
        self.assertIn("PCHM", out[0]["recommended_follow_up"])


class StyleTests(unittest.TestCase):
    def test_heading_styles_are_added_once(self):
        xml = "<office:automatic-styles></office:automatic-styles>"
        once = es.add_heading_styles(xml)
        self.assertIn("JamesSourceH4", once)
        self.assertEqual(es.add_heading_styles(once), once)


class RolfSectionTests(unittest.TestCase):
    """R7: the 15 groups of Rolf's sample report."""

    def test_section_comes_from_the_finding_first(self):
        s = src(1, findings=[{"key": "pb", "status": "above", "text": "Pb 1200 mg/kg"}])
        self.assertEqual(es.rolf_section(s), "2.3.6")

    def test_prefix_names_the_group_when_the_result_does_not(self):
        cases = {"PFAS-1": "2.3.14", "AF-2": "2.3.8", "PBB-1": "2.3.9", "PBDE-1": "2.3.10",
                 "SCCP-1": "2.3.11", "PCN-1": "2.3.12", "PAC-1": "2.3.13", "REF-1": "2.3.15", "MM01": "2.3.1"}
        for code, no in cases.items():
            with self.subTest(code=code):
                s = src(1, findings=[], samples=[{"code": code, "type": ""}])
                self.assertEqual(es.rolf_section(s), no)

    def test_cybutryne_is_reported_under_anti_fouling(self):
        s = src(6, findings=[{"key": "cybutryne", "status": "above", "text": "Cybutryne: 1,850 mg/kg"}],
                samples=[{"code": "AF-2", "type": ""}])
        self.assertEqual(es.rolf_section(s), "2.3.8")

    def test_source_without_sample_uses_the_hazardous_material(self):
        s = src(11, findings=[], samples=[], fields={"hazardous_material": "Radioactive substances"})
        self.assertEqual(es.rolf_section(s), "2.3.7")

    def test_unknown_substance_goes_to_other(self):
        s = src(4, findings=[], samples=[{"code": "TPH-1", "type": ""}], section="2.3.x",
                fields={"hazardous_material": ""})
        self.assertEqual(es.rolf_section(s), es.OTHER_NO)

    def test_new_substances_are_read_from_a_lab_result(self):
        from app.ihm import findings
        self.assertEqual(findings("PBDE 1500 mg/kg")[0]["status"], "above")
        self.assertEqual(findings("PBB < 5 mg/kg")[0]["status"], "below")
        self.assertEqual(findings("12 mg/kg", code="PCN-1")[0]["key"], "pcn")
        self.assertEqual(findings("PFOS 3 mg/kg")[0]["key"], "pfos")          # PFOS is not PFAS
        self.assertEqual(findings("PFAS 3 mg/kg")[0]["key"], "pfas")


FIXTURE = ('<office:automatic-styles></office:automatic-styles>'
           '<text:h text:style-name="H" text:outline-level="3">2.3.3 Ozone Depleting Substances (ODS)</text:h>'
           '<text:p text:style-name="P">2.3.4 PFOS<text:s/>Samples</text:p>'
           '<text:h text:style-name="H" text:outline-level="3">2.3.7 Radioactive Materials</text:h>'
           '<text:p text:style-name="P">Intro.</text:p>'
           '<table:table table:name="T1"><table:table-row><table:table-cell><text:p>Foto</text:p>'
           '</table:table-cell></table:table-row></table:table>'
           '<text:h text:style-name="H" text:outline-level="1">Appendix A. Locations of the various sources</text:h>'
           '<text:h text:style-name="H" text:outline-level="1">Appendix C. Desk research documentation</text:h>')


class LayoutTests(unittest.TestCase):
    def test_sections_8_to_15_are_copied_after_2_3_7(self):
        x = es.add_rolf_sections(FIXTURE, with_other=False)
        for no, title, _ in es.ROLF_SECTIONS[7:]:
            self.assertIn(f">{no} {title}</text:h>", x)
        self.assertLess(x.index("2.3.15"), x.index("Appendix A"))
        self.assertNotIn(es.OTHER_NO, x)
        self.assertEqual(x.count("Foto"), 9)                           # 2.3.7 and its 8 copies
        names = re.findall(r'table:name="([^"]+)"', x)
        self.assertEqual(len(names), len(set(names)))                   # every table name stays unique

    def test_other_section_only_when_needed(self):
        self.assertIn(f">{es.OTHER_NO} {es.OTHER_TITLE}<", es.add_rolf_sections(FIXTURE, with_other=True))

    def test_plain_paragraph_title_becomes_a_heading(self):
        x = es.add_rolf_sections(FIXTURE, with_other=False)
        self.assertIn('outline-level="3">2.3.4 Perfluorooctane Sulfonate (PFOS)</text:h>', x)
        self.assertNotIn("PFOS<text:s/>Samples", x)

    def test_appendix_titles_as_rolf_writes_them(self):
        x = es.rename_appendices(FIXTURE)
        self.assertIn(">Appendix A Locations of hazardous material sources<", x)
        self.assertIn(">Appendix C. Desk research documentation<", x)    # Rolf keeps this dot


class CodeStyleTests(unittest.TestCase):
    def test_first_code_of_an_empty_group_follows_the_setting(self):
        from app.ihm import next_code
        self.assertEqual(next_code([], "asbestos"), "MM-1")
        self.assertEqual(next_code([], "asbestos", "MM01"), "MM01")
        self.assertEqual(next_code(["MM-4"], "asbestos", "MM01"), "MM-5")   # an existing project keeps its style


if __name__ == "__main__":
    unittest.main()
