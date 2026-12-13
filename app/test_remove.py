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
        self.s.sign(rid, BY)
        for kind, item in (("lab_report", rid), ("photo", row["id"]), ("document", doc["id"])):
            with self.subTest(kind=kind):
                lock = self.s.removal_preview(self.oid, kind, item)["lock"]
                self.assertIn("Correcting a signed report is not possible in James yet: ask the team", lock)
                with self.assertRaisesRegex(ValueError, "ask the team"):
                    self.s.remove_item(self.oid, kind, item, BY, "mistake")
        self.assertTrue(full.exists())

    def test_without_a_name_or_a_reason_nothing_is_removed(self):
        row, full, _ = self.photo()
        with self.assertRaisesRegex(ValueError, "inspector name"):
            self.s.remove_item(self.oid, "photo", row["id"], "", "wrong ship")
        with self.assertRaisesRegex(ValueError, "reason"):
            self.s.remove_item(self.oid, "photo", row["id"], BY, "  ")
        self.assertTrue(full.exists())
        self.assertEqual(len(self.s.store.photos(self.oid)), 1)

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

    def test_without_a_name_or_a_reason_no_sample_or_source_is_removed(self):
        for kind, item in (("sample", "MM-1"), ("source", "01")):
            with self.assertRaisesRegex(ValueError, "inspector name"):
                self.s.remove_item(self.oid, kind, item, "", "x", move_to="02")
            with self.assertRaisesRegex(ValueError, "reason"):
                self.s.remove_item(self.oid, kind, item, BY, "", move_to="02")
        self.assertIn("MM-1", [x.id for x in self.s.store.register(self.oid)])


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
