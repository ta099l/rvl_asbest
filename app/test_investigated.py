"""Chunk D (29 Dec 2026): "not investigated" is not "not found". Three states per substance, Rolf's terms.

Investigated = an approved lab result for THAT substance, or a source assessed for it without a lab.
"Not identified" only when every result for it is below the limit or not detected, and never for a
substance with a PCHM source. Fictional data only.
"""
import io
import re
import unittest
import zipfile

from app import export_sources as es
from app.export_odt import template_path
from app.server import Service

BY = "Inspector Test"
HAS_TEMPLATES = template_path("en").is_file() and template_path("nl").is_file()


class Project:
    def __init__(self, samples, lines, approve=None):
        """samples: (code, source, part, material, status); lines: lab lines; approve: indexes (default all)."""
        self.s = Service(":memory:")
        self.oid = self.s.new_project({"project": "J-26-995", "name": "MV Example (fictitious)",
                                       "loc_port": "Rotterdam", "loc_country": "Netherlands"})
        for code, src, part, material, status in samples:
            f = {"code": code, "source": src, "location": "Engine room", "part": part, "material": material,
                 "status": status, "quantity": "2", "unit": "m2"}
            if status == "not sampled":
                f["restriction"] = "No safe access (fictitious)"
            self.s.add_sample(f, BY, object_id=self.oid)
        self.rid = self.s.ingest("L-TEST-D", "---\n" + "\n".join(lines), object_id=self.oid)
        for i in (range(len(lines)) if approve is None else approve):
            self.s.decide(self.rid, i, "approve", BY, None, "")

    def states(self):
        return es.substance_states(self.s.source_model(self.oid))

    def text(self, lang):
        data, _ = self.s.export(self.rid, lang)
        xml = zipfile.ZipFile(io.BytesIO(data)).read("content.xml").decode()
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", xml)).replace("&amp;", "&")


def mixed():
    """Asbestos found once and not detected once; lead below the limit; PFOS registered but its lab line not
    approved; ODS confirmed from equipment identification (EI, no lab)."""
    p = Project([("MM-1", "01", "Exhaust pipe", "Insulation", "sampled"),
                 ("MM-2", "02", "Floor", "Floor tile", "sampled"),
                 ("HM-1", "03", "Railing", "Paint layer", "sampled"),
                 ("PFOS-1", "04", "Foam tank", "Firefighting foam", "sampled"),
                 ("EI-1", "05", "Refrigeration plant", "Refrigerant R22", "not sampled")],
                ["MM-1 | Exhaust pipe insulation | Chrysotile detected",
                 "MM-2 | Floor tile | Asbestos not detected",
                 "HM-1 | Railing paint | Lood (Pb) 40 mg/kg",
                 "PFOS-1 | Firefighting foam | PFOS 12 mg/kg"], approve=[0, 1, 2])   # PFOS still waits
    p.s.update_source(p.oid, "05", {"assessment": "confirmed", "hazardous_material": "Ozone depleting substances (ODS), R22"}, BY)
    return p


class States(unittest.TestCase):

    def test_three_states_per_substance(self):
        st = mixed().states()
        self.assertEqual(st["asbestos"], "identified")          # one found, one not detected
        self.assertEqual(st["pb"], "not identified")            # every result below the limit
        self.assertEqual(st["ods"], "identified")               # assessed without a lab (EI)
        for k in ("cd", "cr6", "hg", "pcb", "hbcdd", "radio", "tbt", "pah"):
            self.assertEqual(st[k], "not investigated", k)

    def test_a_registered_sample_or_a_waiting_lab_line_is_not_an_investigation(self):
        self.assertEqual(mixed().states()["pfos"], "not investigated")

    def test_a_substance_with_only_a_pchm_source_is_never_not_identified(self):
        p = Project([("MM-1", "01", "Pipe", "Pipe insulation", "not sampled")], ["--- | (no lab line) | -"], approve=[])
        self.assertIsNone(p.states()["asbestos"])
        self.assertEqual(es.state_lines("2.3.1", p.states()), [])

    def test_pchm_next_to_a_not_detected_result_is_still_not_not_identified(self):
        p = Project([("MM-1", "01", "Pipe", "Pipe insulation", "not sampled"),
                     ("MM-2", "02", "Floor", "Floor tile", "sampled")], ["MM-2 | Floor tile | Asbestos not detected"])
        self.assertIsNone(p.states()["asbestos"])

    def test_a_result_still_to_classify_is_neither_not_identified_nor_not_investigated(self):
        p = Project([("PAH-1", "01", "Deck", "Tar coating", "sampled")], ["PAH-1 | Deck tar coating | PAK 50 mg/kg"])
        self.assertIsNone(p.states()["pah"])                     # no threshold: the inspector decides

    def test_lines_of_one_section_in_english_and_dutch(self):
        st = mixed().states()
        self.assertEqual(es.state_lines("2.3.6", st), ["Lead (Pb): not identified.",
                                                       "Hexavalent Chromium (Cr VI): not investigated.",
                                                       "Cadmium (Cd): not investigated.", "Mercury (Hg): not investigated."])
        self.assertEqual(es.state_lines("2.3.6", st, "nl"), ["Lood (Pb): niet aangetroffen.",
                                                             "Chroom-6 (Cr VI): niet onderzocht.",
                                                             "Cadmium (Cd): niet onderzocht.", "Kwik (Hg): niet onderzocht."])
        self.assertEqual(es.state_lines("2.3.1", st), [])        # found: its sources speak, no line


@unittest.skipUnless(HAS_TEMPLATES, "RVL's IHM templates are not on this computer")
class TheExportedReport(unittest.TestCase):

    def test_english(self):
        t = mixed().text("en")
        for line in ("Lead (Pb): not identified.", "Mercury (Hg): not investigated.", "PCB: not investigated.",
                     "PFOS: not investigated.", "Radioactive substances: not investigated."):
            self.assertIn(line, t)
        self.assertNotIn("Asbestos: not", t)
        self.assertNotIn(es.EMPTY_SECTION, t)                    # no group says "not found" without a reason
        note = es.INVESTIGATION_NOTE
        self.assertEqual(t.count(note), 1)
        self.assertLess(t.index("2.3 Visual Inspection & Sample Analysis Results", t.index(note) - 200), t.index(note))
        self.assertIn(es.TABLE_B_NONE_CONFIRMED, t)              # lead was investigated, nothing confirmed

    def test_dutch(self):
        t = mixed().text("nl")
        for line in ("Lood (Pb): niet aangetroffen.", "Kwik (Hg): niet onderzocht.", "PCB: niet onderzocht."):
            self.assertIn(line, t)
        self.assertEqual(t.count("Niet onderzocht: voor deze stof is geen monster genomen of beoordeling gedaan; "
                                 "de stof kan toch aanwezig zijn."), 1)
        self.assertIn("Geen bevestigde materialen uit Tabel B bij de onderzochte stoffen (zie 2.3).", t)

    def test_the_not_identified_explanation_in_english_and_dutch(self):
        t = mixed().text("en")                                     # lead is "not identified"
        self.assertEqual(t.count(es.IDENTIFIED_NOTE), 1)
        self.assertLess(t.index(es.INVESTIGATION_NOTE), t.index(es.IDENTIFIED_NOTE))   # both under 2.3, in this order
        self.assertLess(t.index(es.IDENTIFIED_NOTE), t.index("Lead (Pb): not identified."))
        nl = mixed().text("nl")
        self.assertEqual(nl.count("Niet aangetroffen: niet aangetoond in de bemonsterde of beoordeelde materialen; "
                                  "materialen die niet zijn onderzocht kunnen de stof toch bevatten."), 1)

    def test_no_not_identified_explanation_when_no_line_uses_it(self):
        p = Project([("MM-1", "01", "Pipe", "Pipe insulation", "not sampled")], ["--- | (no lab line) | -"], approve=[])
        t = p.text("en")
        self.assertNotIn(es.IDENTIFIED_NOTE, t)                    # nothing is "not identified" here
        self.assertNotIn("Niet aangetroffen:", p.text("nl"))
        self.assertIn(es.INVESTIGATION_NOTE, t)

    def test_pchm_asbestos_only_and_no_table_b_substance_investigated(self):
        p = Project([("MM-1", "01", "Pipe", "Pipe insulation", "not sampled")], ["--- | (no lab line) | -"], approve=[])
        t = p.text("en")
        self.assertNotIn("Asbestos: not identified", t)
        self.assertNotIn("Asbestos: not investigated", t)
        self.assertIn(es.TABLE_B_NOT_INVESTIGATED, t)


if __name__ == "__main__":
    unittest.main()
