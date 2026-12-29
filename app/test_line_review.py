"""app/line_review.py: one status and one sentence per lab line, built only from facts the line already has.

Every sentence template is triggered by a line made for it, and no template may say more than the facts
(no "matches" when the description score is low, no "code matches" when the lab wrote another notation).
Fictional data only."""
import unittest

from ai.james_ai.linker import Sample, score
from app import line_review as lr

REG = [Sample("MM-1", "B01", "Engine room", "Exhaust pipe", "Insulation", "white wrap"),
       Sample("MM-2", "B02", "Mess room", "Floor", "Floor tile", "beige"),
       Sample("HM-12", "B05", "Main deck", "Railing", "Paint layer", "red"),
       Sample("MM-12", "B06", "Main deck", "Railing", "Primer", "grey")]
BY = {s.id: s for s in REG}
GOOD = "insulation exhaust pipe engine room"           # matches MM-1 well
HALF = "insulation lagging, cargo hold"                  # shares one word with MM-1
NONE = "window rubber seal"                              # shares nothing with MM-1


class Sentences(unittest.TestCase):
    def why(self, raw, sample, kinds=(), desc=GOOD, reg=REG):
        return lr.why(raw, BY.get(sample) if sample else None, list(kinds), desc, reg)

    def test_the_descriptions_used_here_really_have_these_scores(self):
        self.assertGreaterEqual(score(GOOD, BY["MM-1"].text), lr.MATCHES)
        self.assertTrue(lr.PARTLY <= score(HALF, BY["MM-1"].text) < lr.MATCHES)
        self.assertLess(score(NONE, BY["MM-1"].text), lr.PARTLY)

    def test_exact_code(self):
        self.assertEqual(self.why("MM-1", "MM-1"), "The code matches MM-1, and the description matches.")
        self.assertEqual(self.why("MM-1", "MM-1", desc=HALF),
                         "The code matches MM-1, but the description only partly matches. Check that this is the right sample.")
        self.assertEqual(self.why("MM-1", "MM-1", desc=NONE),
                         "The code matches MM-1, but the description does not match. Check that this is the right sample.")

    def test_other_notations(self):
        self.assertEqual(self.why("M-01", "MM-1"),
                         "The lab wrote M-01 (older notation). The register has MM-1, and the description matches.")
        self.assertEqual(self.why("mm 1", "MM-1", desc=HALF),
                         "The lab wrote mm 1. The register has MM-1, but the description only partly matches. "
                         "Check that this is the right sample.")

    def test_no_code(self):
        self.assertEqual(self.why("", "MM-1"),
                         "This line has no sample code. The description matches MM-1; check that this is the right sample.")
        self.assertEqual(self.why("", None, desc=NONE), "This line has no sample code, and no sample clearly fits the description.")
        self.assertEqual(self.why("", None, kinds=["ambiguous"], desc="railing main deck"),
                         "This line has no sample code, and HM-12 and MM-12 fit the description equally.")

    def test_unknown_and_unregistered_codes(self):
        self.assertEqual(self.why("ZM-07", None, kinds=["unknown"]), "The lab code ZM-07 is not in the sample register.")
        self.assertEqual(self.why("MM-9", None, kinds=["unknown", "collision"]),
                         "The lab code MM-9 is not in the sample register. The description fits MM-1, which is already "
                         "linked to another line.")
        self.assertEqual(self.why("XY-3", "MM-1"),
                         "The lab code XY-3 is not in the sample register. The description matches MM-1; check that this is the right sample.")

    def test_conflicts(self):
        self.assertEqual(self.why("MM-2", None, kinds=["conflict"]),
                         "The code points to MM-2, but the description fits MM-1 better. Ask the lab which sample this is.")
        self.assertEqual(self.why("MM-12", None, kinds=["prefix_conflict"], desc="paint layer railing red"),
                         "The code points to MM-12, but the description fits HM-12 better. MM-12 and HM-12 differ only by "
                         "prefix, so the lab may have mixed up two tests. Ask the lab which sample this is.")
        self.assertEqual(self.why("MM-1", None, kinds=["duplicate"]), "Several lab lines point to MM-1. Choose which line belongs to it.")

    def test_empty_register(self):
        self.assertEqual(self.why("MM-1", None, kinds=["empty_register"], reg=[]),
                         "The sample register is empty: register the samples on Fieldwork first.")

    def test_no_template_says_more_than_the_facts(self):
        for raw, desc in (("MM-1", HALF), ("MM-1", NONE), ("M-01", HALF), ("mm 1", NONE), ("", HALF), ("XY-3", NONE)):
            with self.subTest(raw=raw, desc=desc):
                text = self.why(raw, "MM-1", desc=desc)
                self.assertNotIn("description matches", text)                  # the score is low
                self.assertIn("check that this is the right sample", text.lower())
        for raw in ("M-01", "mm 1", "XY-3", ""):
            with self.subTest(raw=raw):
                self.assertNotIn("code matches", self.why(raw, "MM-1"))        # the lab did not write the code exactly
        self.assertNotIn("matches", self.why("ZM-07", None, kinds=["unknown"]))

    def test_no_technical_words_in_any_sentence(self):
        cases = [("MM-1", "MM-1", (), GOOD), ("M-01", "MM-1", (), HALF), ("", None, ("ambiguous",), "railing main deck"),
                 ("MM-2", None, ("conflict",), GOOD), ("ZM-07", None, ("unknown",), GOOD)]
        for raw, sample, kinds, desc in cases:
            text = self.why(raw, sample, kinds, desc)
            for word in ("%", "AI", "score", "rules", "linker", "flag", "Description agrees"):
                self.assertNotIn(word, text)


class Statuses(unittest.TestCase):
    def status(self, raw="MM-1", sample="MM-1", desc=GOOD, confidence="high", source="rules", certificate="C-1",
               findings=(), decision=None):
        return lr.status(decision, BY.get(sample) if sample else None, raw, desc, confidence, source, certificate, list(findings))

    def test_to_review_only_when_nothing_disagrees(self):
        self.assertEqual(self.status(), "to_review")

    def test_each_thing_that_does_not_add_up_gives_needs_check(self):
        for change in ({"raw": "M-01"}, {"desc": HALF}, {"certificate": ""}, {"confidence": "medium"},
                       {"source": "ai"}, {"findings": [{"key": None, "status": "unknown"}]}):
            with self.subTest(**{k: str(v) for k, v in change.items()}):
                self.assertEqual(self.status(**change), "needs_check")

    def test_no_match_and_the_decided_statuses(self):
        self.assertEqual(self.status(sample=None), "no_match")
        self.assertEqual(self.status(decision={"state": "approved", "note": ""}), "approved")
        self.assertEqual(self.status(decision={"state": "corrected", "note": "lab typo"}), "approved")
        self.assertEqual(self.status(decision={"state": "rejected", "note": "not ours"}), "rejected")
        self.assertEqual(self.status(decision={"state": "rejected", "note": "withdrawn: report removed"}), "withdrawn")

    def test_an_ai_failure_is_only_in_debug(self):
        reason = "ID matches register exactly. Description agrees (100%). AI not used: AI call failed (NoRecordedAnswer: x)."
        d = lr.debug(reason, "rules (ai unusable)", "NEN 5896", "high", [], BY["MM-1"], GOOD)
        self.assertEqual(d["Decided by"], "rules (AI not used)")
        self.assertIn("NoRecordedAnswer", d["AI step"])
        self.assertEqual(self.status(source="rules (ai unusable)"), "to_review")    # the failure itself changes nothing


if __name__ == "__main__":
    unittest.main()


class SeveralTestsOfOneSample(unittest.TestCase):
    """Rolf, 17 Dec 2026: lead, cadmium, total chromium and chromium-6 of one paint (HM-1) must all link to HM-1.
    Through the real service: each line is proposed and approved on its own; nothing is approved by itself."""

    def setUp(self):
        from app.server import Service
        self.s = Service(":memory:")
        self.oid = self.s.new_project({"project": "J-26-998", "name": "MV Example (fictitious)",
                                       "loc_port": "Rotterdam", "loc_country": "Netherlands"})
        self.s.add_sample({"code": "HM-1", "source": "06", "location": "Main deck, railing port side", "part": "Railing",
                           "material": "Paint layer", "notes": "white over red", "status": "sampled"}, "Inspector Test",
                          object_id=self.oid)
        text = "---\n" + "\n".join(f"HM-1 | Main deck railing port side, paint | {r}" for r in (
            "Lood (Pb) 3200 mg/kg", "Cadmium (Cd) 12 mg/kg", "Chroom totaal (Cr) 450 mg/kg", "Chroom-6 Cr(VI) 80 mg/kg"))
        self.rid = self.s.ingest("L-TEST-4", text, object_id=self.oid)

    def rows(self):
        return self.s.view(rid=self.rid, object_id=self.oid)["report"]["rows"]

    def test_all_four_lines_propose_hm1_and_say_why(self):
        rows = self.rows()
        self.assertEqual([r["proposal"]["sample"] for r in rows], ["HM-1"] * 4)
        self.assertTrue(all("one of several tests of HM-1" in r["why"] for r in rows))
        self.assertTrue(all(r["decision"] is None for r in rows))          # nothing approved by itself

    def test_each_line_is_approved_on_its_own(self):
        self.s.decide(self.rid, 0, "approve", "Inspector Test", None, "")
        rows = self.rows()
        self.assertIsNotNone(rows[0]["decision"])
        self.assertTrue(all(r["decision"] is None for r in rows[1:]))       # the other three still wait
        for i in (1, 2, 3):
            self.s.decide(self.rid, i, "approve", "Inspector Test", None, "")
        self.assertEqual([r["decision"]["sample"] for r in self.rows()], ["HM-1"] * 4)
