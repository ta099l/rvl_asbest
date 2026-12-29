"""Removing mistakes (phase 1, 13 Dec 2026): a photo, a document or drawing, a lab report.

Every removal needs a named inspector and a reason, writes one log line, and deletes the file only when no other
row still uses it. Decisions are never erased: a lab report with decisions is soft-removed. Fictional data only."""
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import photos, uploads
from app.server import Service

BY = "Test Inspector (fictitious)"


def confirm_parts(service, oid):
    """Chunk C: "Insulation" in the "Engine room" has no clear word in the application, so its IHM part is to
    confirm and signing waits. The inspector chooses it first."""
    for no in service.store.sources(oid):
        service.update_source(oid, no, {"ihm_part": "I-2"}, BY)


PDF = b"%PDF-1.4 fictitious drawing"


def jpeg(colour="red") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), colour).save(buf, "JPEG")
    return buf.getvalue()


class Removal(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.s = Service(":memory:", data_dir=str(self.dir))
        self.oid = self.s.new_project({"name": "MV Remove (fictitious)", "project": "26-RM", "loc_port": "Testport",
                                       "kind": "Ship"})
        self.s.add_sample({"code": "MM-1", "source": "B1", "location": "Engine room", "material": "Insulation"}, BY, self.oid)

    def log(self, action):
        return [e["detail"] for e in self.s.store.register_log(self.oid) if e["action"] == action]

    def photo(self, name="MM-1.jpg", colour="red"):
        self.s.upload_photo(self.oid, name, jpeg(colour), BY)
        row = self.s.store.photos(self.oid)[-1]
        return row, photos.photo_path(self.dir, self.oid, row["stored_name"]), \
            photos.photo_path(self.dir, self.oid, row["stored_name"], thumb=True)

    def report(self, text="---\nMM-1 | Insulation | Chrysotile 5%", label="Lab (fictitious)"):
        return self.s.ingest(label, text, object_id=self.oid)

    # ---------- photo ----------
    def test_a_photo_goes_with_its_file_and_thumbnail_and_one_log_line(self):
        row, full, thumb = self.photo()
        self.assertTrue(full.exists() and thumb.exists())
        self.s.remove_item(self.oid, "photo", row["id"], BY, "wrong ship")
        self.assertEqual(self.s.store.photos(self.oid), [])
        self.assertFalse(full.exists() or thumb.exists())
        self.assertEqual(len(self.log("photo removed")), 1)
        self.assertIn("reason: wrong ship", self.log("photo removed")[0])

    def test_a_file_still_used_by_another_row_is_kept(self):
        row, full, _ = self.photo()
        self.s.store.db.execute("INSERT INTO photo(object_id, photo_no, stored_name, sha256) VALUES (?,?,?,?)",
                                (self.oid, "F-999", row["stored_name"], "another-row"))      # two rows, one file
        self.s.remove_item(self.oid, "photo", row["id"], BY, "duplicate")
        self.assertTrue(full.exists())

    def test_moving_a_photo_to_the_drawings_no_longer_leaves_the_old_file(self):
        row, full, thumb = self.photo()
        self.s.move_file(self.oid, "photo", row["id"], BY)
        self.assertFalse(full.exists() or thumb.exists())
        self.assertEqual(len(self.s.store.documents(self.oid)), 1)

    # ---------- document ----------
    def test_a_document_goes_with_its_file_and_desk_findings_keep_their_text(self):
        out = self.s.upload_document(self.oid, "GA plan (fictitious).pdf", PDF, "ga_drawing", BY)
        doc = self.s.store.document(out["id"])
        path = uploads.document_path(self.dir, self.oid, doc["stored_name"])
        self.s.save_table_row("desk_finding", self.oid, {"document_id": doc["id"], "document": "GA plan",
                                                         "remark": "no hazardous materials named"}, BY)
        self.assertIn("1 desk finding(s)", " ".join(self.s.removal_preview(self.oid, "document", doc["id"])["items"]))
        self.s.remove_item(self.oid, "document", doc["id"], BY, "uploaded twice")
        self.assertEqual(self.s.store.documents(self.oid), [])
        self.assertFalse(path.exists())
        finding = self.s.view(None, self.oid)["desk_findings"][0]
        self.assertEqual((finding["document_id"], finding["remark"]), (None, "no hazardous materials named"))
        self.assertEqual(len(self.log("document removed")), 1)

    # ---------- lab report ----------
    def test_a_lab_report_without_decisions_is_deleted(self):
        rid = self.report()
        self.s.remove_item(self.oid, "lab_report", rid, BY, "wrong lab")
        self.assertIsNone(self.s.store.db.execute("SELECT 1 FROM lab_report WHERE id=?", (rid,)).fetchone())
        self.assertEqual(self.s.store.rows(rid), [])
        self.assertIn("no decisions", self.log("lab report removed")[0])

    def test_a_lab_report_with_decisions_is_hidden_and_its_approvals_withdrawn_never_erased(self):
        rid = self.report()
        self.s.decide(rid, 0, "approve", BY, None, "")
        self.s.remove_item(self.oid, "lab_report", rid, BY, "wrong lab")
        self.assertEqual(self.s.view(None, self.oid)["reports"], [])                   # gone from every screen
        self.assertEqual(len(self.s.store.rows(rid)), 1)                              # lines kept
        trail = [(d["state"], d["note"]) for d in self.s.store.audit_log(rid)]
        self.assertEqual(trail, [("approved", ""), ("rejected", "withdrawn: report removed – wrong lab")])
        self.assertEqual(self.s.view(None, self.oid)["open_lines"], 0)
        self.assertNotIn("MM-1", [i.get("sample") for i in self.s.link_check(self.oid)])

    def test_the_same_pdf_can_be_uploaded_again_after_a_soft_removal(self):
        rid = self.report()
        self.s.store.db.execute("UPDATE lab_report SET source_sha256='abc' WHERE id=?", (rid,))
        self.s.decide(rid, 0, "approve", BY, None, "")
        self.assertIsNotNone(self.s.store.lab_report_by_sha(self.oid, "abc"))
        self.s.remove_item(self.oid, "lab_report", rid, BY, "uploaded to the wrong project")
        self.assertIsNone(self.s.store.lab_report_by_sha(self.oid, "abc"))           # the duplicate check lets it in

    def test_a_soft_removed_report_changes_no_figure_of_another_report(self):
        keep = self.report(label="Kept report (fictitious)")
        self.s.decide(keep, 0, "approve", BY, None, "")
        gone = self.report("---\nMM-1 | Insulation | Not detected", label="Wrong report (fictitious)")
        self.s.decide(gone, 0, "reject", BY, None, "")
        before = self.s.view(keep, self.oid)["report"]["counts"]
        self.s.remove_item(self.oid, "lab_report", gone, BY, "wrong lab")
        after = self.s.view(keep, self.oid)
        self.assertEqual(after["report"]["counts"], before)
        self.assertEqual([r["id"] for r in after["reports"]], [keep])
        self.assertEqual(after["report"]["id"], keep)

    def test_a_removed_practice_report_gets_no_withdrawals(self):
        rid = self.report(label="Practice review (fictitious)")
        self.s.decide(rid, 0, "approve", BY, None, "")
        self.s.remove_item(self.oid, "lab_report", rid, BY, "practice done")
        self.assertEqual([d["state"] for d in self.s.store.audit_log(rid)], ["approved"])

    # ---------- protection, names and reasons ----------
    def test_after_signing_the_report_its_linked_photo_and_the_documents_are_protected(self):
        row, full, _ = self.photo()
        self.s.store.update_photo(self.oid, row["id"], {"sample_code": "MM-1", "source_no": "B1"}, BY)
        doc = self.s.upload_document(self.oid, "GA plan (fictitious).pdf", PDF, "ga_drawing", BY)
        rid = self.report()
        self.s.decide(rid, 0, "approve", BY, None, "")
        confirm_parts(self.s, self.oid)
        self.s.sign(rid, BY)
        for kind, item in (("lab_report", rid), ("photo", row["id"]), ("document", doc["id"])):
            with self.subTest(kind=kind):
                lock = self.s.removal_preview(self.oid, kind, item)["lock"]
                self.assertIn("Correcting a signed report is not possible in James yet: ask the team", lock)
                with self.assertRaisesRegex(ValueError, "ask the team"):
                    self.s.remove_item(self.oid, kind, item, BY, "mistake")
        self.assertTrue(full.exists())

    def test_without_a_name_nothing_is_removed(self):
        row, full, _ = self.photo()
        with self.assertRaisesRegex(ValueError, "inspector name"):
            self.s.remove_item(self.oid, "photo", row["id"], "", "wrong ship")
        self.assertTrue(full.exists())
        self.assertEqual(len(self.s.store.photos(self.oid)), 1)

    def test_a_reason_is_optional_and_the_log_line_then_has_none(self):
        """Tasnim, 13 Dec 2026: the reason field is optional; the named inspector stays required."""
        row, full, _ = self.photo()
        self.s.remove_item(self.oid, "photo", row["id"], BY, "  ")
        self.assertFalse(full.exists())
        self.assertEqual(self.log("photo removed"), ["MM-1.jpg"])                    # no "reason:" part
        rid = self.report()
        self.s.decide(rid, 0, "approve", BY, None, "")
        self.s.remove_item(self.oid, "lab_report", rid, BY, "")
        self.assertEqual(self.s.store.audit_log(rid)[-1]["note"], "withdrawn: report removed")

    def test_an_item_of_another_project_cannot_be_removed(self):
        row, _, _ = self.photo()
        other = self.s.new_project({"name": "MV Other (fictitious)", "project": "26-OT", "loc_port": "X", "kind": "Ship"})
        with self.assertRaisesRegex(ValueError, "unknown photo"):
            self.s.remove_item(other, "photo", row["id"], BY, "mistake")


class SamplesAndSources(unittest.TestCase):
    """Phase 2: remove a sample or a source. Fictional data only."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.s = Service(":memory:", data_dir=str(self.dir))
        self.oid = self.s.new_project({"name": "MV Phase 2 (fictitious)", "project": "26-P2", "loc_port": "Testport",
                                       "kind": "Ship"})
        for code, src in (("MM-1", "01"), ("MM-2", "02"), ("MM-3", "03")):
            self.s.add_sample({"code": code, "source": src, "location": "Engine room", "material": f"Insulation {code}"},
                              BY, self.oid)

    def log(self, action):
        return [e for e in self.s.store.register_log(self.oid) if e["action"] == action]

    def unlinked_photos(self):
        """What the 'Unlinked photos' list on the photos page shows: no sample and no source."""
        return [p["photo_no"] for p in self.s.view(None, self.oid)["photos"] if not p["sample"] and not p["source"]]

    def test_a_sample_goes_and_its_photo_stays_visible_under_unlinked_photos(self):
        self.s.upload_photo(self.oid, "MM-1.jpg", jpeg(), BY)
        self.s.accept_photo_proposals(self.oid, BY)
        no = self.s.store.photos(self.oid)[0]["photo_no"]
        self.assertNotIn(no, self.unlinked_photos())
        self.s.remove_item(self.oid, "sample", "MM-1", BY, "registered twice")
        self.assertNotIn("MM-1", [x.id for x in self.s.store.register(self.oid)])
        self.assertIn(no, self.unlinked_photos())
        self.assertTrue(photos.photo_path(self.dir, self.oid, self.s.store.photos(self.oid)[0]["stored_name"]).exists())
        self.assertEqual(len(self.log("sample removed")), 1)
        self.assertIn("reason: registered twice", self.log("sample removed")[0]["detail"])
        page = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Unlinked photos (${unlinked.length})", page)

    def test_a_photo_number_without_a_file_goes_with_its_sample(self):
        self.s.update_sample("MM-2", {"photo": "F-050"}, BY, self.oid)
        self.assertIn("F-050", [r["photo_no"] for r in self.s.store.photos(self.oid)])
        self.s.remove_item(self.oid, "sample", "MM-2", BY, "mistake")
        self.assertNotIn("F-050", [r["photo_no"] for r in self.s.store.photos(self.oid)])

    def test_a_linked_sample_is_protected_also_by_a_correction_on_another_line(self):
        rid = self.s.ingest("Lab (fictitious)", "---\nMM-1 | Insulation | Chrysotile 5%\nMM-2 | Insulation | Not detected\n"
                                                "MM-2 | Insulation | Chrysotile 2%", object_id=self.oid)
        self.s.decide(rid, 2, "correct", BY, "MM-1", "the lab wrote the wrong number")    # line 3: MM-2 -> MM-1
        lock = self.s.removal_preview(self.oid, "sample", "MM-1")["lock"]
        self.assertIn("line 3", lock)
        self.assertIn("Change decision", lock)
        with self.assertRaisesRegex(ValueError, "First withdraw"):
            self.s.remove_item(self.oid, "sample", "MM-1", BY, "mistake")
        self.s.decide(rid, 2, "reject", BY, None, "withdrawn")                            # withdrawn: free again
        self.s.remove_item(self.oid, "sample", "MM-1", BY, "mistake")

    def test_a_sample_in_a_signed_report_says_ask_the_team(self):
        rid = self.s.ingest("Lab (fictitious)", "---\nMM-1 | Insulation | Chrysotile 5%", object_id=self.oid)
        self.s.decide(rid, 0, "approve", BY, None, "")
        confirm_parts(self.s, self.oid)
        self.s.sign(rid, BY)
        with self.assertRaisesRegex(ValueError, "ask the team"):
            self.s.remove_item(self.oid, "sample", "MM-1", BY, "mistake")

    def test_a_proposal_for_a_removed_sample_marks_the_report_to_read_again(self):
        rid = self.s.ingest("Lab (fictitious)", "---\nMM-3 | Insulation | Chrysotile 5%", object_id=self.oid)
        self.assertFalse(self.s.view(rid, self.oid)["report"]["stale"])
        import time; time.sleep(1.1)                     # the log keeps whole seconds
        self.s.remove_item(self.oid, "sample", "MM-3", BY, "mistake")
        self.assertTrue(self.s.view(rid, self.oid)["report"]["stale"])

    def test_a_source_with_samples_moves_them_or_removes_them_and_needs_a_choice(self):
        with self.assertRaisesRegex(ValueError, "choose what happens"):
            self.s.remove_item(self.oid, "source", "02", BY, "mistake")
        self.s.remove_item(self.oid, "source", "02", BY, "merged", move_to="01")
        self.assertEqual({x.id: x.source for x in self.s.store.register(self.oid)}["MM-2"], "01")
        self.assertNotIn("02", self.s.store.sources(self.oid))
        self.s.remove_item(self.oid, "source", "03", BY, "wrong", remove_samples=True)
        self.assertNotIn("MM-3", [x.id for x in self.s.store.register(self.oid)])
        self.assertEqual([e["detail"][:24] for e in self.log("source removed")], ["1 sample(s) moved to 01;", "1 sample(s) removed too;"])

    def test_removing_the_samples_too_is_blocked_by_a_linked_sample_but_moving_is_not(self):
        rid = self.s.ingest("Lab (fictitious)", "---\nMM-2 | Insulation | Chrysotile 5%", object_id=self.oid)
        self.s.decide(rid, 0, "approve", BY, None, "")
        pv = self.s.removal_preview(self.oid, "source", "02")
        self.assertIsNone(pv["lock"])
        self.assertIn("MM-2 is linked to a lab result", pv["lock_remove_samples"])
        with self.assertRaisesRegex(ValueError, "move the samples to another source"):
            self.s.remove_item(self.oid, "source", "02", BY, "wrong", remove_samples=True)
        self.s.remove_item(self.oid, "source", "02", BY, "merged", move_to="01")

    def test_a_removed_source_number_is_never_given_out_again(self):
        self.s.remove_item(self.oid, "source", "03", BY, "mistake", remove_samples=True)
        self.assertEqual(self.s.new_source(self.oid, "asbestos", [], [], BY), "04")      # not 03: the report keeps the gap

    def test_a_removed_sample_code_is_not_suggested_but_may_be_typed_and_is_logged(self):
        self.s.remove_item(self.oid, "sample", "MM-3", BY, "mistake")
        nxt = next(g["next_code"] for g in self.s.view(None, self.oid)["groups"] if g["key"] == "asbestos")
        self.assertEqual(nxt, "MM-4")                                                     # MM-3 is not offered again
        self.s.add_sample({"code": "MM-3", "source": "03", "location": "Engine room", "material": "Rope"}, BY, self.oid)
        self.assertIn("code reused after removal", self.log("added")[-1]["detail"])

    def test_without_a_name_no_sample_or_source_is_removed_and_a_reason_is_optional(self):
        for kind, item in (("sample", "MM-1"), ("source", "01")):
            with self.assertRaisesRegex(ValueError, "inspector name"):
                self.s.remove_item(self.oid, kind, item, "", "x", move_to="02")
        self.assertIn("MM-1", [x.id for x in self.s.store.register(self.oid)])
        self.s.remove_item(self.oid, "sample", "MM-1", BY, "")
        self.assertNotIn("reason", self.log("sample removed")[-1]["detail"])


class DeleteProject(unittest.TestCase):
    """Phase 3: delete a whole project. Fictional data only."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.s = Service(":memory:", data_dir=str(self.dir))
        self.a = self.project("26-AAA", "MV Alpha (fictitious)")
        self.b = self.project("26-BBB", "MV Bravo (fictitious)")

    def project(self, number, name):
        oid = self.s.new_project({"name": name, "project": number, "loc_port": "Testport", "kind": "Ship"})
        self.s.add_sample({"code": "MM-1", "source": "01", "location": "Engine room", "material": "Insulation"}, BY, oid)
        self.s.upload_photo(oid, "MM-1.jpg", jpeg("red" if number.endswith("A") else "blue"), BY)
        self.s.upload_document(oid, f"GA {number} (fictitious).pdf", PDF + number.encode(), "ga_drawing", BY)
        rid = self.s.ingest("Lab (fictitious)", "---\nMM-1 | Insulation | Chrysotile 5%", object_id=oid)
        self.s.decide(rid, 0, "approve", BY, None, "")
        self.s.save_table_row("consultation", oid, {"consultation": "Interview on board"}, BY)
        return oid

    def rows_of(self, oid):
        db = self.s.store.db
        n = {t: db.execute(f"SELECT COUNT(*) FROM {t} WHERE object_id=?", (oid,)).fetchone()[0]
             for t in ("sample", "source", "photo", "document", "consultation", "desk_finding", "register_log",
                       "lab_report", "asset_version")}
        n["object"] = db.execute("SELECT COUNT(*) FROM object WHERE id=?", (oid,)).fetchone()[0]
        n["lab_row"] = db.execute("SELECT COUNT(*) FROM lab_row r JOIN lab_report l ON l.id = r.report_id "
                                  "WHERE l.object_id=?", (oid,)).fetchone()[0]
        return n

    def files_of(self, oid):
        return sorted(str(p.relative_to(self.dir)) for p in self.dir.rglob("*") if p.is_file()
                      and p.relative_to(self.dir).parts[1:2] == (str(oid),))

    def test_deleting_a_leaves_b_and_all_its_files_untouched(self):
        b_rows, b_files = self.rows_of(self.b), self.files_of(self.b)
        self.assertTrue(b_files)
        self.s.delete_project(self.a, BY, "26-AAA")
        self.assertEqual(self.rows_of(self.b), b_rows)
        self.assertEqual(self.files_of(self.b), b_files)

    def test_after_the_delete_no_row_or_file_of_the_project_remains(self):
        rids = [r["id"] for r in self.s.store.db.execute("SELECT id FROM lab_report WHERE object_id=?", (self.a,))]
        self.s.delete_project(self.a, BY, "26-AAA")
        self.assertEqual(set(self.rows_of(self.a).values()), {0})
        for t in ("decision", "signoff", "asset_entry"):
            col = "report_id" if t == "signoff" else "lab_row_id"
            self.assertEqual(self.s.store.db.execute(f"SELECT COUNT(*) FROM {t} WHERE {col} NOT IN "
                                                     f"(SELECT id FROM {'lab_report' if t == 'signoff' else 'lab_row'})").fetchone()[0], 0)
        self.assertEqual(self.files_of(self.a), [])
        self.assertFalse((self.dir / "photos" / str(self.a)).exists() or (self.dir / "docs" / str(self.a)).exists())
        self.assertFalse(any(r in self.s.runs for r in rids))

    def test_one_line_in_the_deletion_log_with_counts_and_nothing_else(self):
        self.s.delete_project(self.a, BY, "26-AAA")
        d = self.s.store.deletions()[0]
        self.assertEqual((d["project"], d["by"], d["had_signed"]), ("26-AAA", BY, False))
        self.assertEqual((d["counts"]["samples"], d["counts"]["lab reports"], d["counts"]["decisions"]), (1, 1, 1))
        row = dict(self.s.store.db.execute("SELECT * FROM deletion_log").fetchone())
        self.assertNotIn("Alpha", repr(row))                                   # no vessel name, no content
        self.assertEqual(self.s.view(None, self.b)["deleted_projects"][0]["project"], "26-AAA")

    def test_a_wrong_or_missing_project_number_or_name_deletes_nothing(self):
        before = self.rows_of(self.a)
        for by, typed, err in ((BY, "26-AA", "type the project number"), (BY, "", "type the project number"),
                               ("", "26-AAA", "inspector name")):
            with self.subTest(typed=typed, by=by):
                with self.assertRaisesRegex(ValueError, err):
                    self.s.delete_project(self.a, by, typed)
        self.assertEqual(self.rows_of(self.a), before)
        self.assertEqual(self.s.store.deletions(), [])

    def test_a_project_with_a_signed_report_warns_and_logs_it(self):
        rid = self.s.store.db.execute("SELECT id FROM lab_report WHERE object_id=?", (self.a,)).fetchone()[0]
        confirm_parts(self.s, self.a)
        self.s.sign(rid, BY)
        self.assertIn("signed report", " ".join(self.s.project_delete_preview(self.a)["warnings"]))
        self.s.delete_project(self.a, BY, "26-AAA")
        self.assertTrue(self.s.store.deletions()[0]["had_signed"])

    def test_a_deleted_project_number_is_never_given_to_a_new_project(self):
        newest = self.s.new_project({"name": "MV Charlie (fictitious)", "project": "26-CCC", "loc_port": "X", "kind": "Ship"})
        self.s.delete_project(newest, BY, "26-CCC")
        again = self.s.new_project({"name": "MV Delta (fictitious)", "project": "26-DDD", "loc_port": "X", "kind": "Ship"})
        self.assertGreater(again, newest)

    def test_the_fallback_project_moves_and_the_last_delete_brings_the_demo_back(self):
        self.s.object_id = self.a
        self.s.delete_project(self.a, BY, "26-AAA")
        self.assertNotEqual(self.s.object_id, self.a)
        for o in list(self.s.store.objects()):
            self.s.delete_project(o["id"], BY, o["project"])
        self.assertEqual(len(self.s.store.objects()), 1)                       # the demo ship, made again
        self.assertEqual(self.s.view()["object"]["id"], self.s.object_id)

    def test_a_second_inspector_on_the_deleted_project_gets_a_clear_message(self):
        from app.server import ProjectDeleted
        self.s.delete_project(self.a, "Ivan (fictitious)", "26-AAA")
        with self.assertRaisesRegex(ProjectDeleted, r"This project \(26-AAA\) was deleted by Ivan \(fictitious\) at "):
            self.s.view(None, self.a)


class DeletedProjectOverHttp(unittest.TestCase):
    """The second inspector's next request: 410 with the message and deleted: true, which sends the screen back
    to the projects list (no error page)."""

    def test_the_next_request_gets_410_with_who_and_when(self):
        import http.client, json as _json, threading
        from http.server import ThreadingHTTPServer
        from app import server
        from app.auth import Auth
        server.AUTH = Auth({})
        server.SERVICE = Service(":memory:", data_dir=tempfile.mkdtemp())
        oid = server.SERVICE.new_project({"name": "MV Echo (fictitious)", "project": "26-EEE", "loc_port": "X", "kind": "Ship"})
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
            conn.request("POST", "/api/project-delete", _json.dumps({"object": oid, "preview": True, "by": "T"}),
                         {"Content-Type": "application/json"})
            res = conn.getresponse()
            self.assertEqual((res.status, _json.loads(res.read())["preview"]["project"]), (200, "26-EEE"))   # the preview route
            conn.close()
            server.SERVICE.delete_project(oid, "Rolf (fictitious)", "26-EEE")
            for method, path, body in (("GET", f"/api/state?object={oid}", None),
                                       ("POST", "/api/sample", _json.dumps({"object": oid, "code": "MM-2", "by": "T"}))):
                conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
                conn.request(method, path, body, {"Content-Type": "application/json"})
                res = conn.getresponse()
                data = _json.loads(res.read())
                conn.close()
                with self.subTest(method=method):
                    self.assertEqual(res.status, 410)
                    self.assertTrue(data["deleted"])
                    self.assertIn("was deleted by Rolf (fictitious) at", data["error"])
        finally:
            httpd.shutdown()
            httpd.server_close()
        page = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data.deleted && location.hash !== "#/projects"', page)


class DemoStillWorks(unittest.TestCase):
    def test_the_demo_project_still_loads_and_exports(self):
        from app.test_export import make_template
        s = Service(":memory:", data_dir=tempfile.mkdtemp())
        rid = s.load_demo("b1")
        self.assertTrue(s.view(rid, s.object_id)["report"]["rows"])
        with tempfile.TemporaryDirectory() as d:
            tpl = Path(d) / "t.odt"
            make_template(tpl)
            import os
            os.environ["JAMES_IHM_TEMPLATE"] = str(tpl)
            try:
                data, name = s.export(rid)
            finally:
                os.environ.pop("JAMES_IHM_TEMPLATE", None)
        self.assertTrue(data.startswith(b"PK"))


if __name__ == "__main__":
    unittest.main()
