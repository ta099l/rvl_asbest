"""Tests for app/export_sources.py: the report in the layout of Rolf's sample report (R5/R6).

Fictional sources only. They copy the STRUCTURE of a source (Service.source_model), never real content.
"""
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


if __name__ == "__main__":
    unittest.main()
