"""Chunk B (Rolf, 17 Dec 2026): a sample with several tests must not count its quantity twice.

Fictional project only. HM-1 is a railing paint of 40 m2 (source 06) with lead, cadmium, total chromium
and chromium-6 on four lab lines; every line is approved by a named inspector, one by one.
"""
import re
import unittest

from app import export_sources as es
from app.ihm import NAMES, findings, settle_total_chromium
from app.server import Service
from app import source_record


def keys_in(text: str):
    return [k for k, rx in NAMES.items() if re.search(rx, text, re.I)][:1]


class Project:
    def __init__(self, results, extra=None):
        self.s = Service(":memory:")
        self.oid = self.s.new_project({"project": "J-26-997", "name": "MV Example (fictitious)",
                                       "loc_port": "Rotterdam", "loc_country": "Netherlands"})
        self.s.add_sample({"code": "HM-1", "source": "06", "location": "Main deck, railing port side", "part": "Railing",
                           "material": "Paint layer", "notes": "white over red", "status": "sampled",
                           "quantity": "40", "unit": "m2"}, "Inspector Test", object_id=self.oid)
        lines = [f"HM-1 | Main deck railing port side, paint | {r}" for r in results]
        for code, src, qty, result in extra or []:
            self.s.add_sample({"code": code, "source": src, "location": "Aft deck", "part": "Bulwark",
                               "material": "Paint layer", "status": "sampled", "quantity": qty, "unit": "m2"},
                              "Inspector Test", object_id=self.oid)
            lines.append(f"{code} | Aft deck bulwark, paint | {result}")
        self.rid = self.s.ingest("L-TEST-B", "---\n" + "\n".join(lines), object_id=self.oid)
        for i in range(len(lines)):
            self.s.decide(self.rid, i, "approve", "Inspector Test", None, "")

    def ihm(self):
        return self.s.view(rid=self.rid, object_id=self.oid)["report"]["ihm"]

    def record(self, no="06"):
        return next(b for b in self.s.bronbladen(self.oid) if b["no"] == no)

    def model(self):
        return self.s.source_model(self.oid)


HIGH = ("Lood (Pb) 3200 mg/kg", "Cadmium (Cd) 900 mg/kg", "Chroom totaal (Cr) 450 mg/kg", "Chroom-6 Cr(VI) 2500 mg/kg")


class PartIOneRowPerSource(unittest.TestCase):
    """R5 (1 Dec): one Part I row per source, all its substances, its quantity once."""

    def test_screen_report_has_one_row_with_every_substance(self):
        rows = Project(HIGH).ihm()["part1"]["I-1"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["materials"], "Lead; Cadmium; Hexavalent chromium (Cr VI)")
        self.assertEqual(rows[0]["quantity"], "40 m2")
        self.assertEqual(rows[0]["sample"], "HM-1")

    def test_exported_part_i_has_one_row_too(self):
        rows = es.part1_items(Project(HIGH).model(), {})["I-1"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["cells"]["quantity"], "40 m²")


class TableBCountsASampleOncePerLine(unittest.TestCase):

    def test_cadmium_and_chromium6_of_one_sample_count_once_on_their_shared_line(self):
        lines = {x["line"]: x for x in Project(HIGH).ihm()["table_b"]}
        b12 = lines["B1 Hexavalent Chromium, B2 Cadmium"]
        self.assertEqual((b12["samples"], b12["quantity"], b12["unit"]), (["HM-1"], 40, "m2"))   # was 80 m2

    def test_a_source_on_two_lines_keeps_its_full_quantity_on_both(self):
        lines = {x["line"]: x for x in Project(HIGH).ihm()["table_b"]}
        self.assertEqual(lines["B3 Lead – Paint"]["quantity"], 40)
        self.assertEqual(lines["B1 Hexavalent Chromium, B2 Cadmium"]["quantity"], 40)

    def test_two_different_samples_on_one_line_still_add_up(self):
        p = Project(HIGH, extra=[("HM-2", "07", "10", "Lood (Pb) 900 mg/kg")])
        lead = next(x for x in p.ihm()["table_b"] if x["line"] == "B3 Lead – Paint")
        self.assertEqual((lead["samples"], lead["quantity"]), (["HM-1", "HM-2"], 50))

    def test_exported_table_16_lists_every_b_line_of_the_source(self):
        rows = es.table16_rows(Project(HIGH).model())
        self.assertEqual([(r[0], r[4], r[2]) for r in rows], [("06", "B-1", "40"), ("06", "B-2", "40"), ("06", "B-3", "40")])


class TotalChromium(unittest.TestCase):
    """Total chromium is a screening value; chromium-6 decides. Without chromium-6 the inspector decides."""

    def test_names_tell_total_chromium_from_chromium6(self):
        self.assertEqual(keys_in("Chroom totaal (Cr) 450 mg/kg"), ["cr"])
        self.assertEqual(keys_in("Total chromium 450 mg/kg"), ["cr"])
        for text in ("Chroom-6 Cr(VI) 80 mg/kg", "Hexavalent chromium 80 mg/kg", "Cr (VI) 80 mg/kg",
                     "Chromium(VI) 80 mg/kg", "Chromium VI 80 mg/kg", "CrVI 80 mg/kg", "Cr6 80 mg/kg"):
            self.assertEqual(keys_in(text), ["cr6"], text)

    def test_next_to_chromium6_it_is_shown_once_in_2_3_6_and_never_listed(self):
        p = Project(HIGH)
        ihm = p.ihm()
        where = [sec["no"] for sec in ihm["sections"] for x in sec["records"] if "Chroom totaal" in x["result"]]
        self.assertEqual(where, ["2.3.6"])                         # was 2.3.x as well: the source twice
        self.assertEqual(ihm["manual"], [])
        self.assertEqual([s["source"] for sec in ihm["sections"] for s in sec["sources"]], ["06"])

    def test_with_every_other_result_below_the_source_is_not_hazardous(self):
        p = Project(("Lood (Pb) 40 mg/kg", "Cadmium (Cd) 12 mg/kg", "Chroom totaal (Cr) 450 mg/kg",
                     "Chroom-6 Cr(VI) 80 mg/kg"))
        self.assertEqual(p.record()["kind"], "negative")

    def test_without_chromium6_a_high_total_chromium_is_never_not_hazardous(self):
        p = Project(("Lood (Pb) 40 mg/kg", "Chroom totaal (Cr) 5000 mg/kg"))
        self.assertEqual(p.record()["kind"], "open")               # the inspector decides
        self.assertEqual(len(p.ihm()["manual"]), 1)

    def test_settle_works_on_the_findings_of_one_sample(self):
        alone = settle_total_chromium(findings("Chroom totaal (Cr) 450 mg/kg"))
        self.assertEqual(alone[0]["status"], "unknown")
        both = settle_total_chromium(findings("Chroom totaal (Cr) 450 mg/kg") + findings("Cr(VI) 80 mg/kg"))
        self.assertEqual([f["status"] for f in both], ["info", "below"])
        self.assertEqual(source_record.status_of(None, [{"status": "sampled"}], both), "negative")


class ScreenAndExportAgree(unittest.TestCase):
    """The Lab results screen (Service.ihm_sections) and the exported report (export_sources) are two code paths.
    For the same project they must give the same Part I rows and the same Table A/B quantities, so a change to
    one cannot silently differ from the other. Compared by source and substance, not by wording."""

    def setUp(self):
        self.p = Project(HIGH, extra=[("HM-2", "07", "10", "Lood (Pb) 900 mg/kg")])
        self.p.s.add_sample({"code": "MM-1", "source": "08", "location": "Engine room, exhaust pipe", "part": "Exhaust pipe",
                             "material": "Insulation", "status": "sampled", "quantity": "12", "unit": "m"},
                            "Inspector Test", object_id=self.p.oid)
        rid = self.p.s.ingest("L-TEST-B2", "---\nMM-1 | Engine room exhaust pipe, insulation | Chrysotile detected",
                              object_id=self.p.oid)
        self.p.s.decide(rid, 0, "approve", "Inspector Test", None, "")
        self.reg = {x.id: x for x in self.p.s.store.register(self.p.oid)}
        self.screen = [self.p.s.view(rid=r, object_id=self.p.oid)["report"]["ihm"] for r in (self.p.rid, rid)]
        self.model = self.p.model()

    @staticmethod
    def keys(materials: str):
        return frozenset(k for part in materials.split("; ") for k in keys_in(part))

    def test_part_i_rows_are_the_same(self):
        screen = {(lst, self.reg[x["sample"].split(", ")[0]].source, self.keys(x["materials"]), es.display_units(x["quantity"]))
                  for ihm in self.screen for lst, rows in ihm["part1"].items() for x in rows}
        export = {(lst, x["cells"]["no"], self.keys(x["cells"]["materials"]), x["cells"]["quantity"])
                  for lst, rows in es.part1_items(self.model, {}).items() for x in rows}
        self.assertEqual(screen, export)
        # the actual list per source, not only the count (chunk C: before, 08 was on I-3 and a comment said I-2)
        self.assertEqual({(lst, no) for lst, no, _, _ in export}, {("I-1", "06"), ("I-1", "07"), ("I-2", "08")})

    def test_table_a_b_quantities_are_the_same(self):
        from app.ihm import table_line
        key_of = {line: key for key, line in es.TABLE_B.items()}
        by_line = {}
        for no, _, qty, _, line in es.table16_rows(self.model):     # Table B in the export: one row per source per line
            smp = next(x for x in self.reg.values() if x.source == no)
            label = table_line(key_of[line], smp.material, smp.part)
            by_line.setdefault(label, {})[no] = float(qty)           # a source counts once per screen line
        screen = {x["line"]: x["quantity"] for ihm in self.screen for x in ihm["table_b"] if x["found"]}
        self.assertEqual(screen, {k: sum(v.values()) for k, v in by_line.items()})
        self.assertEqual(screen, {"B1 Hexavalent Chromium, B2 Cadmium": 40, "B3 Lead – Paint": 50})


if __name__ == "__main__":
    unittest.main()
