"""R4: sources the way Rolf's sample report shows them (fictional data only).

One number series shown as 01, 02 ...; the Source Record fields; sources identified without a lab;
"not detected" sources recognised as not hazardous; and the upgrade of a database file made before R4.
"""
import re
import unittest

from app import source_record as sr
from app.server import Service
from james.store import SCHEMA, Store
from tests.test_sources import old_file

BY = "Test Inspector"


class Pure(unittest.TestCase):
    def test_display_number(self):
        self.assertEqual([sr.display_no(x) for x in ("B01", "B1", "7", "12", "01", "", None, "X")],
                         ["01", "01", "07", "12", "01", "–", "–", "X"])

    def test_status(self):
        above = [{"key": "asbestos", "status": "above"}]
        below = [{"key": "pcb", "status": "below"}]
        unknown = [{"key": "pb", "status": "unknown"}]
        self.assertEqual(sr.status_of(None, [{"status": "sampled"}], above), "confirmed")
        self.assertEqual(sr.status_of(None, [{"status": "sampled"}], below), "negative")
        self.assertEqual(sr.status_of(None, [{"status": "sampled"}], below + above), "confirmed")
        self.assertEqual(sr.status_of(None, [{"status": "sampled"}], unknown), "open")
        self.assertEqual(sr.status_of("PCHM", [], []), "pchm")
        self.assertEqual(sr.status_of(None, [{"status": "not sampled"}], []), "pchm")
        self.assertEqual(sr.status_of(None, [], [], "Confirmed by equipment documentation"), "confirmed")
        self.assertEqual(sr.status_of(None, [], [], "PCHM"), "pchm")
        self.assertEqual(sr.status_of(None, [], []), "open")

    def test_the_inspectors_confirmation_wins_for_a_source_without_a_lab_sample(self):
        """Equipment identified by its marking or papers (EI-1, V01): PCHM by default, confirmed only by a named choice."""
        ei = [{"code": "EI-1", "status": "not sampled"}]
        self.assertEqual(sr.status_of(None, ei, []), "pchm")                                         # careful default
        self.assertEqual(sr.status_of(None, ei, [], "Confirmed by equipment documentation"), "confirmed")
        self.assertEqual(sr.status_of("confirmed", ei, []), "confirmed")
        self.assertEqual(sr.status_of(None, ei, [], "PCHM"), "pchm")
        self.assertEqual(sr.status_of("not accessible", ei, [], "Confirmed by equipment documentation"), "pchm")

    def test_the_code_family_gives_the_method_and_type_of_a_source_without_a_lab_sample(self):
        from app.ihm import sample_type
        method = lambda code, kind: sr.proposed({}, [{"code": code, "status": "not sampled"}], [], kind)["identification_method"]
        self.assertEqual(method("EI-1", "confirmed"), "Equipment identification and review of manufacturer material information")
        self.assertEqual(method("DR-2", "confirmed"), "Documentary evidence")
        self.assertEqual(method("EI-1", "pchm"), "Equipment identification and review of manufacturer material information")
        self.assertEqual(method("V05", "pchm"), "Visual assessment; no safe access for sampling")
        self.assertEqual(sample_type("EI-1"), "Equipment identification; no material sample taken")
        self.assertEqual(sample_type("MM-1"), "Bulk material sample")

    def test_proposals_come_from_the_approved_results(self):
        smp = [{"part": "Flange", "material": "Gasket", "location": "Steering gear room"}]
        p = sr.proposed({}, smp, [{"key": "asbestos", "status": "above"}], "confirmed")
        self.assertEqual(p["application"], "Flange, Gasket")
        self.assertEqual(p["ihm_reference"], "EU Annex I – Asbestos")
        self.assertEqual(p["hazardous_material"], "Asbestos")
        self.assertEqual(p["identification_method"], "Material sampling and laboratory analysis")
        self.assertEqual(p["identification_status"], "Confirmed by laboratory analysis")
        self.assertIn(p["ihm_part"], ("I-1", "I-2", "I-3"))
        pchm = sr.proposed({}, [], [], "pchm")
        self.assertEqual((pchm["identification_status"], pchm["identification_method"]),
                         ("PCHM", "Visual assessment; no safe access for sampling"))
        self.assertEqual(sr.value({"application": " Own words "}, p, "application"), "Own words")
        self.assertEqual(sr.value({"application": ""}, p, "application"), "Flange, Gasket")


class WithTheApp(unittest.TestCase):
    def setUp(self):
        self.s = Service()
        self.oid = self.s.object_id
        self.rid = self.s.load_demo("b1")

    def bb(self, no):
        return next(b for b in self.s.view(self.rid, self.oid)["bronbladen"] if b["no"] == no)

    def test_a_source_without_a_lab_sample(self):
        b = self.bb("B11")
        self.assertEqual((b["kind"], b["status"], b["samples"]), ("confirmed", "complete", []))
        self.assertEqual(b["identification_status"], "Confirmed by equipment documentation")
        self.assertEqual(b["visual_reference"], "V01 – No sample taken")
        rules = {i["rule"] for i in self.s.link_check(self.oid) if i.get("source") == "B11"}
        self.assertEqual(rules, set())          # no lab result expected, and a reason is given instead of a photo

    def test_a_reason_replaces_a_missing_photo_in_the_link_check(self):
        rules = lambda: {i["rule"] for i in self.s.link_check(self.oid) if i.get("source") == "B03"}
        self.assertIn("source_no_photo", rules())
        self.s.update_source(self.oid, "B03", {"photo_note": "No photographs available due to restricted access."}, BY)
        self.assertNotIn("source_no_photo", rules())

    def test_not_detected_makes_a_source_not_hazardous(self):
        idx = next(r["idx"] for r in self.s.view(self.rid, self.oid)["report"]["rows"] if r["raw_id"] == "MM-2")
        self.s.decide(self.rid, idx, "approve", BY, None, "")
        b = self.bb("B02")
        self.assertEqual(b["kind"], "negative")
        self.assertEqual(b["proposed"]["identification_status"], "Not hazardous: below the threshold")

    def test_proposals_and_display_number_on_the_bronblad(self):
        idx = next(r["idx"] for r in self.s.view(self.rid, self.oid)["report"]["rows"] if r["raw_id"] == "MM-1")
        self.s.decide(self.rid, idx, "approve", BY, None, "")
        b = self.bb("B01")
        self.assertEqual(b["display_no"], "01")
        self.assertEqual(b["proposed"]["identification_status"], "Confirmed by laboratory analysis")
        self.assertEqual(b["proposed"]["ihm_reference"], "EU Annex I – Asbestos")
        self.assertEqual(b["application"], "")                          # nothing typed yet: the page shows the proposal

    def test_new_fields_are_checked_and_logged(self):
        self.s.update_source(self.oid, "B01", {"application": "Exhaust pipe insulation", "accessibility": "Accessible",
                                               "ihm_part": "I-2"}, BY)
        b = self.bb("B01")
        self.assertEqual((b["application"], b["accessibility"], b["ihm_part"]), ("Exhaust pipe insulation", "Accessible", "I-2"))
        log = self.s.store.register_log(self.oid)[-1]
        self.assertEqual((log["code"], log["action"]), ("B01", "source changed"))
        for bad in ({"accessibility": "Sometimes"}, {"ihm_part": "I-4"}):
            with self.assertRaises(ValueError):
                self.s.update_source(self.oid, "B01", bad, BY)

    def test_confirmed_equipment_without_a_sample_reaches_the_report_as_confirmed(self):
        from app.export_sources import record_rows
        oid = self.s.new_project({"name": "MV Test (fictitious)", "project": "26-T-002", "loc_port": "Testport", "kind": "Tanker"})
        self.s.add_sample({"code": "EI-1", "source": "09", "location": "Corridors", "part": "Smoke detector",
                           "material": "Ionisation chamber", "status": "not sampled",
                           "restriction": "Marking read on site"}, BY, oid)
        rec = lambda: next(s for s in self.s.source_model(oid) if s["no"] == "09")
        self.assertEqual(rec()["kind"], "pchm")                                   # no choice yet: careful default
        self.s.update_source(oid, "09", {"identification_status": "Confirmed by equipment documentation"}, BY)
        rows = dict(record_rows(rec()))
        self.assertEqual(rec()["kind"], "confirmed")
        self.assertEqual(rows["Identification method"],
                         "Equipment identification and review of manufacturer material information")
        self.assertEqual(rows["Sample / visual reference"], "EI-1 | Equipment identification; no material sample taken")
        self.assertNotIn("PCHM", rows["Analysis method / result"])

    def test_a_new_project_numbers_its_sources_like_rolf(self):
        oid = self.s.new_project({"name": "MV Test (fictitious)", "project": "26-T-001", "loc_port": "Testport", "kind": "Tanker"})
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, BY, oid)
        self.assertEqual(self.s.new_source(oid, "asbestos", ["MM-1"], [], BY), "01")
        self.s.add_sample({"code": "MM-2", "location": "Engine room", "material": "Rope"}, BY, oid)
        self.assertEqual(self.s.new_source(oid, "asbestos", ["MM-2"], [], BY), "02")


def schema_before_r4() -> str:
    """schema.sql as it was before R4: the source table without the Source Record fields."""
    with open(SCHEMA, encoding="utf-8") as f:
        sql = f.read()
    sql = re.sub(r"\n\s*-- Fields of the Source Record.*?\n(\s*updated_by)", r"\n\1", sql, flags=re.S)
    assert "photo_note" not in sql and "CREATE TABLE source" in sql
    return sql


class UpgradeAFileFromBeforeR4(unittest.TestCase):
    def test_the_new_columns_are_added_and_nothing_is_lost(self):
        path = old_file(schema_before_r4() + """
            INSERT INTO object (id, name, kind, ref, site, project) VALUES (1, 'Old ship (fictitious)', 'Ship', '', 'Yard', '26-OLD');
            INSERT INTO source (object_id, source_no, description, condition) VALUES (1, 'B01', 'Pipe insulation', 'Good');
        """)
        for _ in range(2):                                   # safe to open twice
            st = Store(path)
            src = st.sources(1)["B01"]
            self.assertEqual((src["description"], src["condition"]), ("Pipe insulation", "Good"))
            self.assertIsNone(src["application"])
            self.assertIsNone(src["photo_note"])
            st.db.close()


if __name__ == "__main__":
    unittest.main()
