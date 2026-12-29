"""Chunk C (29 Dec 2026): Part I list I-1 / I-2 / I-3 from the application first, then the location.

Rolf's own examples (mail of 17 Dec, via Tasnim): flange gaskets I-2; thermal insulation on a generator
exhaust I-2; insulation on bulkheads, floor tiles, ceiling boards I-3; paints and primers I-1; polystyrene
panels on refrigeration equipment I-2. When James is not sure it proposes, marks "to confirm", and signing
waits for the inspector. Fictional data only. Tests check the actual list per source, not row counts.
"""
import unittest

from app import export_sources as es
from app.export_odt import template_path
from app.ihm import TO_CONFIRM, part_i_proposal
from app.server import Service

BY = "Inspector Test"


class TheRule(unittest.TestCase):

    def check(self, part, material, location, want, sure=True):
        got = part_i_proposal(material, part, location)
        self.assertEqual((got["part"], got["sure"]), (want, sure), f"{part} / {material} / {location}: {got}")

    def test_rolfs_examples(self):
        self.check("Flange", "Gasket", "Steering gear room, flange", "I-2")
        self.check("Generator exhaust", "Thermal insulation", "Engine room", "I-2")
        self.check("Exhaust pipe", "Thermal insulation", "Engine room, generator exhaust", "I-2")
        self.check("Bulkhead", "Insulation", "Accommodation", "I-3")
        self.check("Floor", "Floor tile", "Cabin 3.04", "I-3")
        self.check("Ceiling", "Ceiling board", "Mess room", "I-3")
        self.check("Railing", "Paint layer", "Main deck", "I-1")
        self.check("Hull", "Primer", "Hull", "I-1")
        self.check("Refrigeration equipment", "Polystyrene panel", "Galley", "I-2")

    def test_the_application_comes_before_the_room(self):
        self.check("Bulkhead", "Insulation", "Engine room", "I-3")          # Tasnim, answer 1
        self.check("Bulkhead", "Fire-resistant board", "Engine room, bulkhead", "I-3")
        self.check("Pump", "Packing", "Accommodation, deck 3", "I-2")

    def test_the_location_breaks_a_tie_but_the_inspector_still_confirms(self):
        # the room is weak evidence (Tasnim, 29 Dec): proposed from the location, always "to confirm"
        self.check("Bulkhead", "Pipe penetration seal", "Engine room", "I-2", sure=False)   # both in the application
        self.check("Bulkhead", "Pipe penetration seal", "Bridge deck", "I-3", sure=False)
        self.check("Window", "Window rubber", "Engine room", "I-2", sure=False)            # neither in the application
        self.check("Window", "Window rubber", "Wheelhouse, bulkhead", "I-3", sure=False)
        self.assertEqual(part_i_proposal("Pipe penetration seal", "Bulkhead", "Engine room")["why"], TO_CONFIRM)

    def test_both_or_neither_everywhere_is_marked_to_confirm(self):
        self.check("Window", "Window rubber", "Bridge", "I-3", sure=False)                       # neither
        self.check("Bulkhead", "Pipe penetration seal", "Engine room, bulkhead", "I-3", sure=False)  # both, twice
        self.assertEqual(part_i_proposal("Window rubber", "Window", "Bridge")["why"], TO_CONFIRM)

    def test_whole_words_only(self):
        self.check("Deck joint", "Sealant", "Main deck", "I-3")        # sealant is not a seal; deck is structure
        # fanlight is not a fan, so James is not sure; the guess is the old rule's (it saw "fan"), marked to confirm
        self.check("Fanlight", "Glazing putty", "Bridge", "I-2", sure=False)


class Project:
    """Five fictional sources with an approved result above the threshold, plus two the rule cannot place:
    06 (no clear word anywhere) and 07 (the room breaks the tie, still to confirm)."""
    SOURCES = [  # code, source, part, material, location, result
        ("MM-1", "01", "Flange", "Gasket", "Steering gear room, flange", "Chrysotile detected"),
        ("MM-2", "02", "Bulkhead", "Insulation", "Engine room", "Amosite detected"),
        ("MM-3", "03", "Floor", "Floor tile", "Cabin 3.04", "Chrysotile detected"),
        ("MM-4", "04", "Generator exhaust", "Thermal insulation", "Engine room", "Chrysotile detected"),
        ("HM-1", "05", "Railing", "Paint layer", "Main deck", "Lood (Pb) 3200 mg/kg"),
        ("PBS-1", "06", "Window", "Window rubber", "Bridge", "PCB 120 mg/kg"),
        ("MM-5", "07", "Bulkhead", "Pipe penetration seal", "Engine room", "Chrysotile detected"),
    ]

    def __init__(self):
        self.s = Service(":memory:")
        self.oid = self.s.new_project({"project": "J-26-996", "name": "MV Example (fictitious)",
                                       "loc_port": "Rotterdam", "loc_country": "Netherlands"})
        for code, src, part, material, location, _ in self.SOURCES:
            self.s.add_sample({"code": code, "source": src, "location": location, "part": part, "material": material,
                               "status": "sampled", "quantity": "2", "unit": "m2"}, BY, object_id=self.oid)
        text = "---\n" + "\n".join(f"{c} | {p}, {m}, {loc} | {r}" for c, _, p, m, loc, r in self.SOURCES)
        self.rid = self.s.ingest("L-TEST-C", text, object_id=self.oid)
        for i in range(len(self.SOURCES)):
            self.s.decide(self.rid, i, "approve", BY, None, "")
        self.src_of = {c: s for c, s, *_ in self.SOURCES}

    def screen(self):
        part1 = self.s.view(rid=self.rid, object_id=self.oid)["report"]["ihm"]["part1"]
        return {self.src_of[x["sample"].split(", ")[0]]: lst for lst, rows in part1.items() for x in rows}

    def export(self):
        items = es.part1_items(self.s.source_model(self.oid), {})
        return {x["cells"]["no"]: lst for lst, rows in items.items() for x in rows}

    def record(self, no):
        return next(b for b in self.s.bronbladen(self.oid) if b["no"] == no)

    def warnings(self):
        return [i for i in self.s.link_check(self.oid) if i["rule"] == "part_to_confirm"]


WANT = {"01": "I-2", "02": "I-3", "03": "I-3", "04": "I-2", "05": "I-1", "06": "I-3", "07": "I-2"}


class PartPerSourceOnBothPaths(unittest.TestCase):

    def setUp(self):
        self.p = Project()

    def test_every_source_is_on_the_right_list_on_screen_and_in_the_export(self):
        self.assertEqual(self.p.screen(), WANT)
        self.assertEqual(self.p.export(), WANT)

    def test_only_the_unsure_source_says_to_confirm(self):
        for no in ("06", "07"):
            self.assertEqual(self.p.record(no)["proposed"]["ihm_part_to_confirm"], TO_CONFIRM, no)
        for no in ("01", "02", "03", "04", "05"):
            self.assertEqual(self.p.record(no)["proposed"]["ihm_part_to_confirm"], "", no)
        w = self.p.warnings()
        self.assertEqual([(i["source"], i["severity"], i["fix"]) for i in w],
                         [(no, "warning", {"page": "bronbladen", "source": no}) for no in ("06", "07")])

    def test_the_inspectors_choice_wins_on_both_paths(self):
        self.p.s.update_source(self.p.oid, "01", {"ihm_part": "I-3"}, BY)       # even over a sure proposal
        self.p.s.update_source(self.p.oid, "06", {"ihm_part": "I-2"}, BY)
        self.p.s.update_source(self.p.oid, "07", {"ihm_part": "I-3"}, BY)       # the seal is part of the bulkhead
        want = dict(WANT, **{"01": "I-3", "06": "I-2", "07": "I-3"})
        self.assertEqual(self.p.screen(), want)
        self.assertEqual(self.p.export(), want)
        self.assertEqual(self.p.warnings(), [])
        self.assertEqual(self.p.record("06")["proposed"]["ihm_part_to_confirm"], "")


class SigningWaitsForTheInspector(unittest.TestCase):

    def setUp(self):
        self.p = Project()

    def test_signing_is_blocked_until_the_part_is_confirmed(self):
        with self.assertRaisesRegex(ValueError, "confirm the IHM part .* source 06, 07"):
            self.p.s.sign(self.p.rid, BY)
        self.p.s.update_source(self.p.oid, "06", {"ihm_part": "I-3"}, BY)      # the inspector keeps James's guess
        with self.assertRaisesRegex(ValueError, "source 07"):                  # one still open: still blocked
            self.p.s.sign(self.p.rid, BY)
        self.assertIsNone(self.p.s.store.signoff(self.p.rid))
        self.p.s.update_source(self.p.oid, "07", {"ihm_part": "I-2"}, BY)      # and accepts the room's proposal
        self.p.s.sign(self.p.rid, BY)
        self.assertEqual(self.p.s.store.signoff(self.p.rid)["by"], BY)

    def test_the_warning_is_an_open_item_on_the_report(self):
        items = self.p.s.view(rid=self.p.rid, object_id=self.p.oid)["report"]["open_items"]
        self.assertTrue(any("Source 06" in i and TO_CONFIRM in i for i in items), items)

    @unittest.skipUnless(template_path().is_file(), "RVL's IHM template is not on this computer")
    def test_a_draft_export_still_works_with_the_warning(self):
        data, name = self.p.s.export(self.p.rid, "en")
        self.assertTrue(data[:2] == b"PK" and name.endswith(".odt"))


if __name__ == "__main__":
    unittest.main()
