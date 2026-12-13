"""Lab results page: open lines first, decided lines in a folded pile, and the next open line after a decision.

The page is plain JavaScript in app/static/index.html. The rule for "which line comes next" is a small function,
run here with Node when it is installed (the test skips itself otherwise)."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PAGE = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


def js_function(name: str) -> str:
    m = re.search(r"function %s\(.*?\n}\n" % name, PAGE, re.S)
    assert m, name
    return m.group(0)


class LabPage(unittest.TestCase):
    def test_open_lines_come_first_and_decided_lines_fold_away(self):
        screen = js_function("screen")
        self.assertIn('id="to-decide"', screen)
        self.assertIn('<details id="decided"', screen)
        self.assertLess(screen.index('id="to-decide"'), screen.index('id="decided"'))
        self.assertIn("All ${r.rows.length} lines decided", screen)

    def test_there_is_no_approve_all(self):
        """One decision per line, signed (DPIA risk R2: over-trust). Not even for 'certain' lines."""
        self.assertNotRegex(PAGE, re.compile(r"approve[ -_]?all|bulk[ -_]?approve", re.I))

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_after_a_decision_the_next_open_line_comes_up(self):
        cases = [([3, 7, 9], 7, 9),      # the one below
                 ([3, 7, 9], 3, 7),
                 ([3, 7, 9], 9, 3),      # after the last one: back to the first open line
                 ([5], 5, None),         # nothing left
                 ([3, 7], 4, 3)]         # a line not in the list (e.g. from the decided pile): the first open one
        script = js_function("nextOpen") + "console.log(JSON.stringify(%s.map(([o, c]) => nextOpen(o, c))));" % \
            json.dumps([[o, c] for o, c, _ in cases])
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [want for _, _, want in cases])


class UploadIntoAnEmptyProject(unittest.TestCase):
    """Rolf's test on app.james.report gave "refused by the server (502)": James crashed on a project without samples."""

    def test_the_report_is_read_and_links_after_registering(self):
        from app.server import Service
        s = Service(":memory:")
        oid = s.new_project({"name": "MV Empty (fictitious)", "project": "26-EMPTY", "loc_port": "Testport", "kind": "Ship"})
        rid = s.ingest("Demo lab (fictitious)", "Certificate: DEMO-0001\n---\nMM-1 | Exhaust insulation | Chrysotile 10%",
                       object_id=oid)
        row = s.view(rid, oid)["report"]["rows"][0]
        self.assertIsNone(row["proposal"]["sample"])
        self.assertIn("register of this project is empty", row["proposal"]["reason"])
        s.add_sample({"code": "MM-1", "source": "B1", "location": "Engine room", "material": "Exhaust insulation"}, "T", oid)
        s.reread(rid)
        row = s.view(rid, oid)["report"]["rows"][0]
        self.assertEqual((row["proposal"]["sample"], row["certificate"]), ("MM-1", "DEMO-0001"))


if __name__ == "__main__":
    unittest.main()
