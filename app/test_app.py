"""Tests for the app service layer and the IHM reading (fictional demo data only)."""
import re
import unittest

from app.ihm import findings, part_i, section_2_3, sum_quantities, table_line
from app.server import Service

INSPECTOR = "Test Inspector"


def same_code(written, registered):
    """Same sample once case, hyphen, zero padding and the older M (= MM) are ignored."""
    def norm(c):
        m = re.match(r"([A-Za-z]+?)0*(\d+)$", c.replace("-", "").replace(" ", ""))
        pre = m.group(1).upper() if m else c
        return ("MM" if pre == "M" else pre) + (m.group(2) if m else "")
    return norm(written) == norm(registered)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.s = Service()

    def rep(self, rid=None):
        r = self.s.view(rid)["report"]
        return r, r["id"]

    def decide_all(self, rid, careful=True):
        """Approve every proposal; a careful reviewer rejects lines whose ID does not match the proposal."""
        for x in self.s.view(rid)["report"]["rows"]:
            p = x["proposal"]["sample"]
            ok = p and (not careful or same_code(x["raw_id"], p))
            self.s.decide(rid, x["idx"], "approve" if ok else "reject", INSPECTOR, None, "")

    def test_labels_match_the_demo_artifact(self):
        r, _ = self.rep()
        labels = [x["proposal"]["label"] for x in r["rows"]]
        self.assertEqual((labels.count("certain"), labels.count("check"), labels.count("none")), (7, 1, 1))

    def test_decision_needs_name(self):
        _, rid = self.rep()
        with self.assertRaises(ValueError):
            self.s.decide(rid, 0, "approve", "", None, "")

    def test_no_link_cannot_be_approved(self):
        r, rid = self.rep()
        idx = next(x["idx"] for x in r["rows"] if x["proposal"]["label"] == "none")
        with self.assertRaises(ValueError):
            self.s.decide(rid, idx, "approve", INSPECTOR, None, "")

    def test_lab_line_keeps_certificate_and_method(self):
        r, _ = self.rep()
        self.assertEqual((r["rows"][0]["certificate"], r["rows"][0]["method"]), ("C-4471-01", "Asbestos (NEN 5896)"))

    def test_completeness_flags_missing_certificate_photo_and_result(self):
        r, _ = self.rep()
        flags = {(f["kind"], f["ref"]) for f in r["flags"]}
        self.assertIn(("completeness", "HM-1"), flags)     # no certificate number (TC07)
        self.assertIn(("completeness", "ODS-1"), flags)    # no photo
        self.assertIn(("missing", "MM-4"), flags)           # sample without a lab result
        self.assertIn(("limitation", "MM-5"), flags)        # not sampled (TC08)

    def test_only_approved_lines_reach_the_report(self):
        _, rid = self.rep()
        self.s.decide(rid, 0, "approve", INSPECTOR, None, "")
        r, _ = self.rep(rid)
        samples = [s["sample"] for sec in r["ihm"]["sections"] for s in sec["samples"]]
        self.assertEqual(samples, ["MM-1"])
        self.assertEqual([x["line"] for x in r["ihm"]["table_a"] if x["found"]], ["A-1 Asbestos"])

    def test_report_sections_follow_the_rvl_template(self):
        _, rid = self.rep()
        self.decide_all(rid)
        ihm = self.rep(rid)[0]["ihm"]
        self.assertEqual([no for no, _ in [(s["no"], 0) for s in ihm["sections"]]][:7],
                         ["2.3.1", "2.3.2", "2.3.3", "2.3.4", "2.3.5", "2.3.6", "2.3.7"])
        found = {x["line"]: x for x in ihm["table_a"] + ihm["table_b"] if x["found"]}
        self.assertEqual(sorted(found), ["A-1 Asbestos", "A-2 Polychlorinated Biphenyls (PCB)",
                                         "A-3 Ozone Depleting Substances (ODS)", "B3 Lead – Paint"])
        self.assertEqual((found["A-2 Polychlorinated Biphenyls (PCB)"]["quantity"], found["A-2 Polychlorinated Biphenyls (PCB)"]["unit"]), (35, "kg"))
        self.assertIsNone(found["A-1 Asbestos"]["quantity"])        # m and pcs: not added up, the inspector fills it in
        self.assertEqual([x["sample"] for x in ihm["part1"]["I-1"]], ["HM-1"])      # paint
        self.assertEqual([x["sample"] for x in ihm["limitations"]], ["MM-5"])
        self.assertTrue(ihm["limitations"][0]["follow_up"].startswith("Treat as potentially containing hazardous"))
        record = ihm["sections"][0]["records"][0]
        self.assertEqual((record["source"], record["certificate"], record["quantity"]), ("B01", "C-4471-01", "12 m"))
        info = dict(ihm["project"])
        self.assertEqual((info["Contractor"], info["Report Status"]), ("James", "Draft"))

    def test_signing_sets_report_status_final(self):
        _, rid = self.rep()
        self.decide_all(rid)
        self.s.update_source(None, "B09", {"ihm_part": "I-3"}, "B. Reviewer")   # window rubber: part to confirm (chunk C)
        self.s.sign(rid, "B. Reviewer")
        info = dict(self.rep(rid)[0]["ihm"]["project"])
        self.assertEqual((info["Report Status"], info["Report Version"]), ("Final", "1.0"))

    def test_report_keeps_its_evidence(self):
        r, _ = self.rep()
        e = r["evidence"]
        self.assertEqual(e["source_file"], "demo report (built in)")
        self.assertEqual(len(e["sha256"]), 64)
        self.assertEqual(e["linker_version"], e["current_linker"])
        rid = self.s.ingest("Pasted", "---\nM01 | White insulation | Chrysotile 5%")
        self.assertEqual(self.rep(rid)[0]["evidence"]["read_method"], "pasted text")


    def test_not_sampled_place_never_gets_a_link(self):
        rid = self.s.ingest("Test", "---\nM05 | Pipe insulation, void space | Chrysotile 5%")
        r, _ = self.rep(rid)
        self.assertIsNone(r["rows"][0]["proposal"]["sample"])

    def test_signing_needs_all_decisions_then_locks_the_report(self):
        _, rid = self.rep()
        self.s.update_source(None, "B09", {"ihm_part": "I-3"}, INSPECTOR)     # window rubber: part to confirm (chunk C)
        with self.assertRaisesRegex(ValueError, "still need a decision"):
            self.s.sign(rid, INSPECTOR)
        self.decide_all(rid)
        self.s.sign(rid, INSPECTOR)
        r, _ = self.rep(rid)
        self.assertEqual(r["signed"]["by"], INSPECTOR)
        self.assertTrue(any("HM-1" in i for i in r["signed"]["open_items"]))
        with self.assertRaises(ValueError):
            self.s.decide(rid, 0, "reject", INSPECTOR, None, "")

    def test_processing_time_is_measured_when_all_lines_are_decided(self):
        _, rid = self.rep()
        self.assertIsNone(self.rep(rid)[0]["timing"]["minutes"])
        self.decide_all(rid)
        self.assertIsNotNone(self.rep(rid)[0]["timing"]["minutes"])

    def test_practice_review_scores_careful_and_careless_reviewers(self):
        rid = self.s.load_practice()
        r, _ = self.rep(rid)
        self.assertTrue(r["practice"])
        self.assertEqual(r["practice_score"], {"done": False, "seeded": 5})
        self.decide_all(rid, careful=True)
        self.assertEqual(self.rep(rid)[0]["practice_score"]["found"], 5)

        rid2 = self.s.load_practice()
        self.decide_all(rid2, careful=False)
        score = self.rep(rid2)[0]["practice_score"]
        self.assertEqual((score["found"], score["passed"]), (0, False))

    def test_practice_review_never_reaches_history_or_sign_off(self):
        rid = self.s.load_practice()
        self.decide_all(rid)
        with self.assertRaises(ValueError):
            self.s.sign(rid, INSPECTOR)
        with self.assertRaises(ValueError):
            self.s.save_history(rid, INSPECTOR)

    def test_seeded_lines_are_not_given_away_in_the_audit_log(self):
        rid = self.s.load_practice()
        self.decide_all(rid, careful=False)
        self.assertFalse(any("rules alone proposed" in e["text"] for e in self.rep(rid)[0]["audit"]))

    def test_follow_up_report_changes_the_history(self):
        _, rid = self.rep()
        self.decide_all(rid)
        self.s.save_history(rid, INSPECTOR)
        rid2 = self.s.load_demo("b2")
        self.decide_all(rid2)
        self.s.save_history(rid2, INSPECTOR)
        hist = self.s.view(rid2)["asset"]["samples"]["MM-3"]["history"]
        self.assertTrue(hist[-1]["changed"])


class FieldRegistration(unittest.TestCase):
    def setUp(self):
        self.s = Service()
        self.s.new_project({"name": "MV Test (fictitious)", "site": "Test yard", "project": "J-26-099",
                            "client": "Test client (fictitious)"})

    def test_new_project_starts_empty_with_its_information(self):
        v = self.s.view(None)
        self.assertEqual((v["object"]["name"], v["register"], v["report"]), ("MV Test (fictitious)", [], None))
        self.assertEqual(self.s.store.project_info(self.s.object_id)["client"], "Test client (fictitious)")

    def test_a_project_needs_name_number_and_location(self):
        with self.assertRaises(ValueError):
            self.s.new_project({"name": "MV X", "site": "", "project": "J-1"})

    def test_register_a_sample_and_link_a_pasted_report(self):
        self.s.add_sample({"code": "MM-1", "deck": "Deck 2", "location": "Engine room", "material": "Gasket",
                           "quantity": "3", "unit": "pcs"}, INSPECTOR)
        rid = self.s.ingest("Lab", "---\nM01 | Gasket, engine room | Chrysotile 20%")
        r = self.s.view(rid)["report"]
        self.assertEqual(r["rows"][0]["proposal"]["sample"], "MM-1")

    def test_registration_needs_a_name_and_the_minimum_fields(self):
        with self.assertRaises(ValueError):
            self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, "")
        with self.assertRaises(ValueError):
            self.s.add_sample({"code": "MM-1", "location": "", "material": "Gasket"}, INSPECTOR)
        with self.assertRaises(ValueError):          # not sampled without a reason
            self.s.add_sample({"code": "MM-2", "location": "Void", "material": "Insulation", "status": "not sampled"}, INSPECTOR)

    def test_a_code_cannot_be_registered_twice(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR)
        with self.assertRaises(ValueError):
            self.s.add_sample({"code": "MM-1", "location": "Bridge", "material": "Tile"}, INSPECTOR)

    def test_changes_are_logged_and_the_code_never_changes(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR)
        self.s.update_sample("MM-1", {"photo": "F-001", "drawing": "GA-01 pos 1"}, "Other Inspector")
        log = self.s.view(None)["register_log"]
        self.assertEqual([(e["action"], e["by"]) for e in log], [("added", INSPECTOR), ("changed", "Other Inspector")])
        self.assertIn("photo: – -> F-001", log[-1]["detail"])
        with self.assertRaises(ValueError):
            self.s.store.update_sample(self.s.object_id, "MM-1", {"code": "M99"}, INSPECTOR)

    def test_a_changed_registration_marks_the_report_out_of_date_until_read_again(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR)
        rid = self.s.ingest("Lab", "---\nM02 | Floor tile, cabin | Chrysotile 2%")
        self.assertIsNone(self.s.view(rid)["report"]["rows"][0]["proposal"]["sample"])
        self.s.store.db.execute("UPDATE lab_report SET ingested_at='2000-01-01 00:00:00' WHERE id=?", (rid,))
        self.s.read_at[rid] = "2000-01-01 00:00:00"
        self.s.add_sample({"code": "MM-2", "location": "Cabin", "material": "Floor tile"}, INSPECTOR)
        self.assertTrue(self.s.view(rid)["report"]["stale"])
        self.s.reread(rid)
        r = self.s.view(rid)["report"]
        self.assertFalse(r["stale"])
        self.assertEqual(r["rows"][0]["proposal"]["sample"], "MM-2")

    def test_a_linked_sample_cannot_become_not_sampled(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR)
        rid = self.s.ingest("Lab", "---\nM01 | Gasket, engine room | Chrysotile 20%")
        self.s.decide(rid, 0, "approve", INSPECTOR, None, "")
        with self.assertRaises(ValueError):
            self.s.update_sample("MM-1", {"status": "not sampled", "restriction": "No access"}, INSPECTOR)

    def test_demo_reports_only_for_the_demo_ship(self):
        with self.assertRaises(ValueError):
            self.s.load_demo("b1")


class PerProjectState(unittest.TestCase):
    """The open project comes with each request (from the browser's URL), not from server memory:
    two windows on two projects must never change each other's project."""

    def setUp(self):
        self.s = Service()
        self.ship = self.s.demo_object
        self.a = self.s.new_project({"name": "MV Alpha (fictitious)", "site": "Yard A", "project": "J-26-101"})
        self.b = self.s.new_project({"name": "MV Bravo (fictitious)", "site": "Yard B", "project": "J-26-102"})

    def test_view_follows_the_object_asked_for_not_the_last_one_opened(self):
        self.assertEqual(self.s.object_id, self.b)                 # the last one created
        self.assertEqual(self.s.view(None, self.a)["object"]["name"], "MV Alpha (fictitious)")
        self.assertEqual(self.s.view(None, self.ship)["object"]["id"], self.ship)

    def test_two_projects_used_in_turn_do_not_affect_each_other(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR, self.a)
        self.s.add_sample({"code": "HM-1", "location": "Railing", "material": "Paint"}, INSPECTOR, self.b)
        ra = self.s.ingest("Lab A", "---\nMM-1 | Gasket, engine room | Chrysotile 20%", object_id=self.a)
        rb = self.s.ingest("Lab B", "---\nHM-1 | Railing paint | Lead 50 mg/kg", object_id=self.b)
        va, vb = self.s.view(None, self.a), self.s.view(None, self.b)
        self.assertEqual([x["code"] for x in va["register"]], ["MM-1"])
        self.assertEqual([x["code"] for x in vb["register"]], ["HM-1"])
        self.assertEqual(([r["id"] for r in va["reports"]], [r["id"] for r in vb["reports"]]), ([ra], [rb]))

    def test_a_report_of_another_project_is_never_shown(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR, self.a)
        ra = self.s.ingest("Lab A", "---\nMM-1 | Gasket, engine room | Chrysotile 20%", object_id=self.a)
        self.assertIsNone(self.s.view(ra, self.b)["report"])
        self.assertEqual(self.s.view(ra, self.a)["report"]["id"], ra)

    def test_unknown_project_is_refused(self):
        with self.assertRaises(ValueError):
            self.s.view(None, 9999)
        with self.assertRaises(ValueError):
            self.s.add_sample({"code": "MM-1", "location": "X", "material": "Y"}, INSPECTOR, "abc")

    def test_demo_reports_follow_the_object_asked_for(self):
        with self.assertRaises(ValueError):
            self.s.load_demo("b1", self.a)
        rid = self.s.load_demo("b2", self.ship)
        self.assertEqual(self.s.report_object(rid), self.ship)

    def test_open_lines_count_every_report_of_the_project(self):
        before = self.s.view(None, self.ship)["open_lines"]
        rid = self.s.load_demo("b2", self.ship)
        n = len(self.s.store.rows(rid))
        self.assertEqual(self.s.view(None, self.ship)["open_lines"], before + n)
        self.s.decide(rid, 0, "reject", INSPECTOR, None, "")
        self.assertEqual(self.s.view(None, self.ship)["open_lines"], before + n - 1)
        self.assertEqual(self.s.view(None, self.a)["open_lines"], 0)

    def test_intake_changes_project_details_with_a_log_and_no_stale_report(self):
        self.s.add_sample({"code": "MM-1", "location": "Engine room", "material": "Gasket"}, INSPECTOR, self.a)
        rid = self.s.ingest("Lab A", "---\nMM-1 | Gasket, engine room | Chrysotile 20%", object_id=self.a)
        self.s.update_project({"client": "Client A (fictitious)", "survey_date": "18 Nov 2026"}, INSPECTOR, self.a)
        v = self.s.view(rid, self.a)
        self.assertEqual((v["object"]["info"]["client"], v["object"]["survey_date"]), ("Client A (fictitious)", "18 Nov 2026"))
        self.assertIn("client: – -> Client A (fictitious)", v["register_log"][-1]["detail"])
        self.assertFalse(v["report"]["stale"])
        self.assertEqual(self.s.view(None, self.b)["object"]["info"]["client"], "")
        with self.assertRaises(ValueError):                     # the required fields stay required
            self.s.update_project({"name": ""}, INSPECTOR, self.a)
        with self.assertRaises(ValueError):                     # every change is signed
            self.s.update_project({"client": "X"}, "", self.a)
        with self.assertRaises(ValueError):                     # the store accepts only project fields
            self.s.store.update_object(self.a, {"id": "7"}, INSPECTOR)


class TwoWindowsOverHttp(unittest.TestCase):
    """The same through the real handler: each request names its project; nothing is shared."""

    @classmethod
    def setUpClass(cls):
        import threading
        from http.server import HTTPServer
        from app import server
        from app.auth import Auth
        cls.server = server
        ready = threading.Event()

        def run():
            server.AUTH = Auth({})
            server.SERVICE = Service(":memory:")
            cls.httpd = HTTPServer(("127.0.0.1", 0), server.Handler)
            cls.port = cls.httpd.server_address[1]
            ready.set()
            cls.httpd.serve_forever()

        threading.Thread(target=run, daemon=True).start()
        ready.wait(10)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, method, path, body=None):
        import http.client, json
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
        res = conn.getresponse()
        out = (res.status, json.loads(res.read() or b"{}"))
        conn.close()
        return out

    def test_an_action_in_one_project_never_moves_the_other_window(self):
        _, ship = self.call("GET", "/api/state")
        ship_id = ship["object"]["id"]
        _, new = self.call("POST", "/api/project", {"name": "MV Window (fictitious)", "site": "Yard", "project": "J-26-200"})
        new_id = new["object"]["id"]
        self.assertNotEqual(new_id, ship_id)
        # window 2 registers a sample in the new project; window 1 still sees the ship, with its report
        _, after = self.call("POST", "/api/sample", {"object": new_id, "code": "MM-1", "location": "Hold",
                                                     "material": "Gasket", "by": INSPECTOR})
        self.assertEqual(after["object"]["id"], new_id)
        status, w1 = self.call("GET", f"/api/state?object={ship_id}")
        self.assertEqual((status, w1["object"]["id"]), (200, ship_id))
        self.assertTrue(w1["reports"])
        self.assertEqual(self.call("GET", f"/api/state?object={new_id}")[1]["register"][0]["code"], "MM-1")
        self.assertEqual(self.call("GET", "/api/state?object=9999")[0], 400)


class CountingClient:
    """Passes prompts on to the real client and counts them; fail=True makes any call an error."""

    def __init__(self, inner=None, fail=False):
        self.inner, self.fail, self.calls = inner, fail, 0

    def complete(self, text):
        self.calls += 1
        if self.fail:
            raise AssertionError("the AI was called")
        return self.inner.complete(text)


class SavedProposals(unittest.TestCase):
    """After a restart the agent's proposals come from the database: no new AI call (replay provider)."""

    def setUp(self):
        import os, tempfile
        self.path = os.path.join(tempfile.mkdtemp(), "james.db")
        s = Service(self.path)
        self.oid = s.demo_object
        self.rid = s.view(None, self.oid)["report"]["id"]
        self.before = [x["proposal"] for x in s.view(self.rid, self.oid)["report"]["rows"]]
        self.ai_note = s.view(self.rid, self.oid)["report"]["ai_note"]
        self.assertTrue(any(p["sent_to_ai"] for p in self.before))      # the demo really used the AI step
        s.store.db.close()

    def test_restart_shows_the_same_proposals_without_calling_the_ai(self):
        s2 = Service(self.path)
        s2.client = CountingClient(fail=True)
        r = s2.view(self.rid, self.oid)["report"]
        self.assertEqual([x["proposal"] for x in r["rows"]], self.before)
        self.assertEqual(r["ai_note"], self.ai_note)
        self.assertEqual(s2.client.calls, 0)
        s2.decide(self.rid, 0, "approve", INSPECTOR, None, "")        # deciding works on the saved run
        s2.store.db.close()

    def test_read_again_still_asks_the_ai(self):
        s2 = Service(self.path)
        s2.client = CountingClient(inner=s2.client)
        s2.reread(self.rid)
        self.assertEqual(s2.client.calls, 1)
        s2.store.db.close()


class ConditionOfASource(unittest.TestCase):
    def setUp(self):
        self.s = Service()
        self.oid = self.s.new_project({"name": "MV Condition (fictitious)", "site": "Yard", "project": "J-26-500"})

    def condition_of(self, code):
        return next(x["condition"] for x in self.s.view(None, self.oid)["register"] if x["code"] == code)

    def test_condition_is_saved_on_the_source(self):
        self.s.add_sample({"code": "MM-1", "source": "B01", "location": "Hold", "material": "Gasket", "condition": "Damaged"},
                          INSPECTOR, self.oid)
        self.assertEqual(self.s.store.sources(self.oid)["B01"]["condition"], "Damaged")
        self.s.add_sample({"code": "MM-2", "source": "B01", "location": "Hold", "material": "Gasket"}, INSPECTOR, self.oid)
        self.assertEqual(self.condition_of("MM-2"), "Damaged")            # same source, same condition
        self.s.update_sample("MM-2", {"condition": "Weathered"}, INSPECTOR, self.oid)
        self.assertEqual(self.condition_of("MM-1"), "Weathered")
        self.assertEqual(self.s.view(None, self.oid)["conditions"],
                         ["Generally intact", "Locally worn", "Slightly deteriorated", "Damaged", "Good", "Weathered", "Unknown"])

    def test_condition_needs_a_source_number_and_a_known_value(self):
        with self.assertRaisesRegex(ValueError, "enter the source number first"):
            self.s.add_sample({"code": "MM-1", "location": "Hold", "material": "Gasket", "condition": "Good"}, INSPECTOR, self.oid)
        self.assertEqual(self.s.view(None, self.oid)["register"], [])    # refused before anything was saved
        with self.assertRaises(ValueError):
            self.s.add_sample({"code": "MM-1", "source": "B01", "location": "Hold", "material": "Gasket", "condition": "Rusty"},
                              INSPECTOR, self.oid)

    def test_source_and_photo_lines_stay_out_of_the_fieldwork_log(self):
        self.s.add_sample({"code": "MM-1", "source": "B01", "photo": "F-1", "location": "Hold", "material": "Gasket"},
                          INSPECTOR, self.oid)
        log = self.s.view(None, self.oid)["register_log"]
        self.assertEqual([(e["code"], e["action"]) for e in log], [("MM-1", "added")])
        self.assertEqual(len(self.s.store.register_log(self.oid)), 3)      # source and photo are in the database


class RestartWithDatabaseFile(unittest.TestCase):
    """--db keeps data between runs: a restart must not copy the demo ship, and switching to a
    project whose report was read before the restart must still work."""

    def test_restart_keeps_one_demo_ship_and_old_reports_open(self):
        import os, tempfile
        path = os.path.join(tempfile.mkdtemp(), "james.db")
        s = Service(path)
        s.new_project({"name": "Demo bridge", "project": "DEV-X", "site": "Demo site"})
        s.add_sample({"code": "PAH-1", "location": "Pillar 4, bearing", "material": "Bitumen"}, "T. Test")
        rid = s.ingest("Lab", "---\nPac-01 | Pillar 4 bearing bitumen | PAH < 0,1 mg/kg")
        s.decide(rid, 0, "approve", "T. Test", None, "")
        s.store.db.close()

        s2 = Service(path)                                   # the app is started again
        names = [o["name"] for o in s2.store.objects()]
        self.assertEqual(names.count(names[0]), 1)            # still one demo ship
        oid = next(o["id"] for o in s2.store.objects() if o["project"] == "DEV-X")
        s2.select_object(oid)
        v = s2.view(rid)                                      # read again, no crash
        self.assertEqual(v["object"]["project"], "DEV-X")
        self.assertEqual(v["report"]["rows"][0]["decision"]["state"], "approved")   # decision kept


class IhmReading(unittest.TestCase):
    def one(self, result, method="", code=""):
        f = findings(result, method, code)
        self.assertEqual(len(f), 1)
        return f[0]

    def test_asbestos(self):
        self.assertEqual(self.one("Chrysotile 10–15%")["status"], "above")
        self.assertEqual(self.one("Asbestos not detected")["status"], "below")
        self.assertEqual(self.one("Chrysotile detected")["status"], "above")

    def test_substance_from_method_or_code_prefix(self):
        self.assertEqual(self.one("85 mg/kg", method="PCB (7 congeners)")["key"], "pcb")
        self.assertEqual(self.one("85 mg/kg", code="PBS-1")["key"], "pcb")

    def test_a_named_unknown_substance_is_never_guessed_from_the_code(self):
        # zinc on a CR6 sample must not be reported as chromium-6
        f = findings("Lood (Pb) 95 mg/kg; Zink (Zn) 18000 mg/kg", code="CR6-2")
        self.assertEqual([x["key"] for x in f], ["pb", None])
        self.assertEqual(f[1]["name"], "Unknown substance")

    def test_cybutryne_is_its_own_substance_with_its_own_threshold(self):
        f = self.one("Cybutryne: 1850 mg/kg dry paint", code="AF-2")
        self.assertEqual((f["key"], f["status"], f["table"]), ("cybutryne", "above", "A"))   # 1,000 mg/kg, not TBT's 2,500
        f = self.one("Cybutryne: 1,850 mg/kg dry paint", code="AF-2")                       # 1.85 or 1850? never guessed
        self.assertEqual((f["key"], f["status"]), ("cybutryne", "unknown"))
        self.assertEqual(self.one("Irgarol 1051 800 mg/kg")["key"], "cybutryne")
        self.assertEqual(self.one("Irgarol 1051 800 mg/kg")["status"], "below")
        self.assertEqual(self.one("TBT 3200 mg/kg", code="AF-1")["key"], "tbt")             # TBT still works

    def test_the_letters_nd_inside_a_word_are_not_a_not_detected_result(self):
        """'and', 'found', 'band' once read as 'n.d.': HBCDD at 1500 mg/kg came out 'not hazardous' (8 Dec 2026)."""
        f = self.one("Total HBCDD (a-, b- and g-HBCDD): 1500 mg/kg")
        self.assertEqual((f["key"], f["status"]), ("hbcdd", "above"))
        self.assertEqual(self.one("Chrysotile found in band 5%")["status"], "above")
        for text in ("Asbest niet aangetoond", "Asbestos not detected", "No asbestos detected", "PCB n.d.",
                     "PCB nd", "PCB N.D.", "Asbestos absent"):
            with self.subTest(text=text):
                self.assertEqual(self.one(text)["status"], "below")

    def test_a_percent_value_is_read_as_mg_per_kg(self):
        """1 % w/w = 10,000 mg/kg. A second number on the line must agree, and it can settle a comma."""
        f = self.one("Total Pb: 98.0% w/w (980,000 mg/kg)")
        self.assertEqual((f["key"], f["status"], f["value"], f["unit"]), ("pb", "above", 980000, "mg/kg"))
        f = self.one("Total Pb: 38,500 mg/kg (3.85% w/w)")                  # 38,500 alone would be unclear
        self.assertEqual((f["status"], f["value"]), ("above", 38500))
        self.assertEqual(self.one("SCCP (C10–C13): 21,000 mg/kg (2.10% w/w)")["status"], "above")   # limit 10,000
        self.assertEqual(self.one("Total Cd: <0.001% w/w")["status"], "below")                        # 10 < 100
        f = self.one("Total Pb: 38,500 mg/kg (0.39% w/w)")                  # the two numbers disagree
        self.assertEqual(f["status"], "unknown")
        self.assertIn("do not agree", f["note"])
        self.assertEqual(self.one("Total Pb: 38,500 mg/kg")["status"], "unknown")            # no %: still unclear
        self.assertEqual(self.one("PFOS: <0.010 mg/kg")["status"], "below")                  # a leading 0 is never thousands
        f = self.one("Chrysotile 2–5%")                                      # asbestos stays in %
        self.assertEqual((f["status"], f["unit"]), ("above", "%"))

    def test_an_anti_fouling_code_alone_never_means_tbt(self):
        """AF can be TBT or cybutryne: without a substance in the result, the inspector classifies."""
        f = self.one("3200 mg/kg", code="AF-1")
        self.assertEqual((f["key"], f["status"]), (None, "unknown"))
        self.assertEqual(self.one("3200 mg/kg", code="TBT-1")["key"], "tbt")               # a TBT code still says it

    def test_pah_is_read_but_never_listed_as_ihm_material(self):
        f = self.one("Bepaling Poly-aromatische koolwaterstoffen: all 16 parameters <0,1 mg/Kg")
        self.assertEqual((f["key"], f["status"], f["table"]), ("pah", "below", None))
        f = self.one("PAK 85 mg/kg")
        self.assertEqual((f["key"], f["status"]), ("pah", "unknown"))       # a value: the inspector decides

    def test_dutch_names(self):
        self.assertEqual(self.one("Chroom-6: <10 mg/kg")["key"], "cr6")
        self.assertEqual(self.one("Lood (Pb) 150 mg/kg")["key"], "pb")

    def test_below_detection_limit(self):
        self.assertEqual(self.one("< 2 mg/kg (DL 2)", method="PCB")["status"], "below")

    def test_exactly_on_threshold_is_listed_and_flagged(self):
        f = self.one("Lead 100 mg/kg")          # the RVL template says lead 100 mg/kg (to confirm)
        self.assertEqual((f["table"], f["status"], f["value"]), ("B", "at", 100.0))

    def test_template_table_lines(self):
        self.assertEqual(table_line("pb", "Paint layer", "Railing"), "B3 Lead – Paint")
        self.assertEqual(table_line("pb", "Lead-acid", "Battery bank"), "B3 Lead – Batteries")
        self.assertIsNone(table_line("pb", "Cable sheathing", "Cable"))      # no template line: inspector
        self.assertIsNone(table_line("pfos", "Foam", "Fire system"))
        self.assertEqual(section_2_3("hg"), "2.3.6")

    def test_quantities_are_added_only_in_one_unit(self):
        self.assertEqual(sum_quantities([("12", "m"), ("3,5", "m")]), (15.5, "m"))
        self.assertEqual(sum_quantities([("12", "m"), ("4", "pcs")]), (None, ""))
        self.assertEqual(sum_quantities([("12", "m"), ("", "m")]), (None, ""))

    def test_ambiguous_number_is_not_guessed(self):
        self.assertEqual(self.one("Lead 1,400 mg/kg")["status"], "unknown")
        self.assertEqual(self.one("Lead 1.000 mg/kg")["status"], "unknown")

    def test_mixed_result_gives_one_finding_per_substance(self):
        f = findings("Cr(VI) 8 mg/kg; Pb 2100 mg/kg")
        self.assertEqual([(x["key"], x["status"]) for x in f], [("cr6", "below"), ("pb", "above")])

    def test_unreadable_result_goes_to_the_inspector(self):
        self.assertEqual(self.one("see attachment")["status"], "unknown")

    def test_part_i_list(self):
        self.assertEqual(part_i("Paint layer (3 coats)", "Railing"), "I-1")
        self.assertEqual(part_i("Cooling oil", "Transformer"), "I-2")
        self.assertEqual(part_i("Fire-resistant board", "Bulkhead", "Engine room, bulkhead"), "I-3")


if __name__ == "__main__":
    unittest.main()
