"""The dashboard (14 Dec 2026): the "Next step" logic, and the rule that every number comes from one function.

The page's own JavaScript runs in Node with a fictional project state (or the real view of the fictional demo).
Without Node these tests skip.
"""
import copy
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.server import Service

PAGE = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
STEPS_JS = PAGE[PAGE.index("// ---------- Step status"):PAGE.index("// Dates as")]
DATES_JS = PAGE[PAGE.index("// Dates as"):PAGE.index("const STEP_ICON")]
HARNESS = """
let S = null; const route = { page: "dashboard" };
const INTAKE_REQUIRED = [["name", "Vessel name", 1], ["flag", "Flag", 1]];
const intakeValue = (k) => (S.object || {})[k] || "";
"""
BY = "Inspector Test"


def run(state: dict) -> dict:
    script = HARNESS + STEPS_JS + f"""
        S = {json.dumps(state)};
        const steps = dashboardSteps();
        console.log(JSON.stringify({{ steps, next: nextStep(steps, labStatus().noMatch), lab: labStatus(),
                                     links: linkSummary(S.link_check) }}));"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def done_project() -> dict:
    """A fictional project where every step is done and the report is a draft: ready to sign."""
    return {"object": {"name": "MV Example (fictitious)", "flag": "NL"},
            "documents": [{"status": "filed"}], "consultation": [{"id": 1}], "desk_findings": [],
            "register": [{"code": "MM-1", "missing": [], "group": {"unknown": 0}}],
            "reports": [{"id": 1, "label": "Lab A", "report_ref": "L-1", "open": 0}], "open_lines": 0,
            "report": {"signed": None, "counts": {"no_match": 0, "decided": 1, "total": 1}},
            "link_check": [], "bronbladen": [{"no": "01"}]}


def with_problems() -> dict:
    """Every kind of problem at once; the tests take them away one by one, most urgent first."""
    s = done_project()
    s["reports"][0]["open"] = s["open_lines"] = 2                                  # lab lines without a decision
    s["link_check"] = [{"rule": "photo_unlinked", "severity": "error"}] * 3 + [{"rule": "sample_no_source", "severity": "error"}]
    s["register"][0]["missing"] = ["photo"]                                         # a fieldwork gap
    s["documents"] = [{"status": "ask"}]                                            # a file to sort
    s["object"]["flag"] = ""                                                        # a project detail missing
    return s


@unittest.skipUnless(shutil.which("node"), "needs Node")
class NextStep(unittest.TestCase):
    def test_1_lab_lines_without_a_decision_come_first(self):
        n = run(with_problems())["next"]
        self.assertEqual((n["id"], n["rid"]), ("lab", 1))
        self.assertEqual(n["text"], "2 lab lines in L-1 still need a decision.")

    def test_2_then_source_record_problems_in_plain_words(self):
        s = with_problems(); s["reports"][0]["open"] = s["open_lines"] = 0
        n = run(s)["next"]
        self.assertEqual(n["id"], "bronbladen")
        self.assertEqual(n["detail"], "3 photos not linked · 1 sample without a source")

    def test_3_then_fieldwork_gaps(self):
        s = with_problems(); s["reports"][0]["open"] = s["open_lines"] = 0; s["link_check"] = []
        n = run(s)["next"]
        self.assertEqual((n["id"], n["detail"]), ("fieldwork", "1 without a photo"))

    def test_4_then_desk_research(self):
        s = with_problems(); s["reports"][0]["open"] = s["open_lines"] = 0; s["link_check"] = []; s["register"][0]["missing"] = []
        n = run(s)["next"]
        self.assertEqual((n["id"], n["text"]), ("desk-research", "Sort 1 file: lab report or drawing?"))

    def test_5_then_project_details(self):
        s = done_project(); s["object"]["flag"] = ""
        n = run(s)["next"]
        self.assertEqual((n["id"], n["text"], n["detail"]), ("intake", "Fill in the project details.", "1 report field missing: Flag"))

    def test_6_then_the_report_ready_to_sign(self):
        out = run(done_project())
        self.assertTrue(out["next"]["ready"])
        self.assertEqual((out["next"]["id"], out["next"]["text"]), ("report", "Ready to sign."))
        self.assertEqual([x["status"] for x in out["steps"]], ["Done", "Done", "Done", "Done", "Done", "Draft"])

    def test_a_signed_report_says_so(self):
        s = done_project(); s["report"]["signed"] = {"by": BY}
        self.assertEqual(run(s)["next"]["text"], "The report is signed and final.")

    def test_without_problems_the_first_step_not_started_comes_next(self):
        s = done_project()
        s.update(documents=[], consultation=[], register=[], reports=[], open_lines=0, report=None, bronbladen=[])
        n = run(s)["next"]
        self.assertEqual((n["id"], n["text"]), ("desk-research", "Add the desk research."))    # project details are complete
        s["object"]["flag"] = ""
        self.assertEqual(run(s)["next"]["id"], "intake")                                         # a new project: details first

    def test_amber_only_for_steps_that_need_attention(self):
        out = run(with_problems())
        self.assertEqual({x["id"]: x["state"] for x in out["steps"]},
                         {"intake": "todo", "desk-research": "attention", "fieldwork": "attention", "lab": "attention",
                          "bronbladen": "attention", "report": "todo"})
        self.assertEqual(out["steps"][3]["status"], "2 to review")


@unittest.skipUnless(shutil.which("node"), "needs Node")
class NoMatchException(unittest.TestCase):
    """Lab lines with No match cannot be linked until their samples exist: then Fieldwork comes first."""

    def lab_open_with_no_match(self):
        s = done_project(); s["reports"][0]["open"] = s["open_lines"] = 1; s["report"]["counts"]["no_match"] = 1
        return s

    def test_no_match_and_samples_with_missing_fields_point_to_fieldwork(self):
        s = self.lab_open_with_no_match(); s["register"][0]["missing"] = ["drawing"]
        n = run(s)["next"]
        self.assertEqual((n["id"], n["text"]), ("fieldwork", "Register the missing samples, then review the lab lines."))

    def test_no_match_and_an_empty_register_point_to_fieldwork(self):
        s = self.lab_open_with_no_match(); s["register"] = []
        self.assertEqual(run(s)["next"]["id"], "fieldwork")

    def test_no_match_with_a_complete_register_stays_on_lab_results(self):
        self.assertEqual(run(self.lab_open_with_no_match())["next"]["id"], "lab")


@unittest.skipUnless(shutil.which("node"), "needs Node")
class AllLabReportsCount(unittest.TestCase):
    """Undecided lines in ANY lab report of the project block 'Ready to sign', not only the selected one."""

    def test_older_report_open_newest_decided_fictional_state(self):
        s = done_project()
        s["reports"] = [{"id": 1, "label": "Older lab", "report_ref": "L-OLD", "open": 1},
                        {"id": 2, "label": "Newest lab", "report_ref": "L-NEW", "open": 0}]
        s["open_lines"] = 1                                     # the selected report (the newest) is fully decided
        n = run(s)["next"]
        self.assertFalse(n.get("ready"))
        self.assertEqual((n["id"], n["rid"]), ("lab", 1))
        self.assertIn("L-OLD", n["text"])

    def test_older_report_open_newest_decided_real_app(self):
        svc = Service(":memory:", data_dir=tempfile.mkdtemp())
        oid = svc.new_project({"name": "MV Two Reports (fictitious)", "project": "J-26-900", "site": "Exampleport"})
        old = svc.ingest("Older lab (fictitious)", "---\nMM-1 | Insulation | Chrysotile 5%\nMM-2 | Gasket | Not detected", object_id=oid)
        new = svc.ingest("Newest lab (fictitious)", "---\nMM-1 | Insulation | Chrysotile 5%", object_id=oid)
        svc.decide(old, 0, "reject", BY, None, "test")                                     # one line of the older report open
        for x in svc.view(new, oid)["report"]["rows"]:
            svc.decide(new, x["idx"], "reject", BY, None, "test")
        view = svc.view(new, oid)
        per = {r["id"]: r["open"] for r in view["reports"]}
        self.assertEqual((per[old], per[new]), (1, 0))
        self.assertEqual(view["open_lines"], sum(per.values()))
        n = run(view)["next"]
        self.assertFalse(n.get("ready"))
        self.assertEqual((n["id"], n["rid"]), ("lab", old))


@unittest.skipUnless(shutil.which("node"), "needs Node")
class OneNumberOneFunction(unittest.TestCase):
    """Every number on the dashboard comes from the same function as on its own page: never counted twice."""

    def test_on_the_real_demo_the_numbers_match_the_view(self):
        svc = Service(":memory:", data_dir=tempfile.mkdtemp())
        view = svc.view(None, svc.demo_object)
        out = run(view)
        self.assertEqual(out["lab"]["open"], view["open_lines"])                       # the Lab results tab badge
        self.assertEqual(view["open_lines"], sum(r["open"] for r in view["reports"]))
        self.assertEqual(out["links"]["total"], len(view["link_check"]))
        parts = [int(p.split(" ")[0]) for p in out["links"]["text"].split(" · ") if p]
        self.assertEqual(sum(parts), len(view["link_check"]))                          # every problem named once

    def test_the_pages_call_the_same_functions(self):
        self.assertIn("dashboardSteps()[2].text", PAGE)        # Fieldwork page: the same sentence as the dashboard row
        intake = PAGE[PAGE.index("function intakePage"):]
        self.assertIn("intakeStatus()", intake[:intake.index("\nfunction ")])   # Project details: the same count as the dashboard
        for page in ("function bronbladenPage", "function reportCard"):      # (the Upload summary is a file list since 14 Dec)
            body = PAGE[PAGE.index(page):]
            body = body[:body.index("\nfunction ")]
            self.assertIn("linkSummary(", body, page)

    def test_nothing_counts_the_link_check_itself(self):
        self.assertNotIn("S.link_check.length", PAGE)
        outside = PAGE.replace(PAGE[PAGE.index("function linkSummary"):PAGE.index("// Lab lines without a decision over ALL")], "")
        self.assertNotIn('filter(i => i.severity === "error")', outside)      # counting errors: only in linkSummary
        self.assertEqual(PAGE.count("S.open_lines"), 2)        # the tab badge and labStatus, nothing else


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Dates(unittest.TestCase):
    def test_dates_read_as_1_jan_2027_but_other_text_stays(self):
        script = DATES_JS + """console.log(JSON.stringify(["1 jan 2027", "2027-01-01", "01-01-2027", "3 mei 2027", "14 December 2026",
            "6–7 Oct 2026", "next week"].map(showDate)));"""
        out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, ["1 Jan 2027", "1 Jan 2027", "1 Jan 2027", "3 May 2027", "14 Dec 2026", "6–7 Oct 2026", "next week"])


class EnglishScreens(unittest.TestCase):
    def test_the_tab_says_source_records_and_the_address_stays(self):
        self.assertIn('["bronbladen", "Source records"]', PAGE)
        self.assertNotRegex(PAGE, r">\s*Bronbladen\s*<|\"Bronbladen\"|pageHead\(\"Bronbladen")

    def test_no_prototype_marks_in_the_frame(self):
        self.assertNotIn("brand-mark", PAGE)
        self.assertNotIn('class="notice"', PAGE)
        self.assertIn('<footer class="app-foot container">Concept prototype', PAGE)
        self.assertNotIn("status-grid", PAGE)


if __name__ == "__main__":
    unittest.main()
