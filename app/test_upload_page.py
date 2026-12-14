"""The Upload page (14 Dec 2026): one row per uploaded file, with what James sorted it as and the result in one
plain phrase. The page's own uploadRows() runs in Node with a fictional project state."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PAGE = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


def js(name: str) -> str:
    m = re.search(r"function %s\(.*?\n}\n" % name, PAGE, re.S)
    assert m, name
    return m.group(0)


def rows(state: dict, session=None, queue=None) -> list:
    script = (re.search(r"const plural = .*\n", PAGE).group(0)
              + re.search(r"const DOC_KIND = \{.*?\};\n", PAGE, re.S).group(0)
              + js("uploadRows")
              + f"const S = {json.dumps(state)};\n"
              + f"console.log(JSON.stringify(uploadRows({json.dumps(session or [])}, {json.dumps(queue or [])})));")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


STATE = {  # one file of every kind (fictional names)
    "reports": [{"id": 7, "label": "lab-report L-26-9001.pdf", "ingested_at": "2026-12-14 10:00:05", "open": 3, "lines": 8},
                {"id": 6, "label": "older lab.pdf", "ingested_at": "2026-12-01 09:00:00", "open": 0, "lines": 2}],
    "photos": [{"id": 1, "photo_no": "F-001", "file": True, "original_name": "MM-1 detail.jpg", "sample": "MM-1", "source": None, "at": "2026-12-14 10:00:01"},
               {"id": 2, "photo_no": "F-002", "file": True, "original_name": "IMG_0042.jpg", "sample": None, "source": None, "at": "2026-12-14 10:00:02"},
               {"id": 3, "photo_no": "F-003", "file": True, "original_name": "EI-1 smoke detector.jpg", "sample": None, "source": "B11", "at": "2026-12-14 10:00:03"},
               {"id": 4, "photo_no": "F-004", "file": False, "original_name": "", "sample": "MM-2", "source": None, "at": ""}],
    "documents": [{"id": 1, "kind": "ga_drawing", "status": "filed", "name": "GA-01 general arrangement.png", "at": "2026-12-14 10:00:04"},
                  {"id": 2, "kind": "other", "status": "ask", "name": "SDS deck coating (fictional).pdf", "at": "2026-12-14 10:00:06"},
                  {"id": 3, "kind": "other", "status": "unreadable_lab", "name": "scan.pdf", "at": "2026-12-14 10:00:07"},
                  {"id": 4, "kind": "sds", "status": "filed", "name": "SDS paint.pdf", "at": "2026-12-14 09:00:00"}],
}


@unittest.skipUnless(shutil.which("node"), "needs Node")
class UploadedFiles(unittest.TestCase):
    def by_name(self, out):
        return {r["name"]: r for r in out}

    def test_every_kind_has_its_plain_phrase_colour_and_page(self):
        r = self.by_name(rows(STATE))
        self.assertEqual((r["lab-report L-26-9001.pdf"]["phrase"], r["lab-report L-26-9001.pdf"]["tone"]), ("8 lines read · 3 to review", "attention"))
        self.assertEqual(r["lab-report L-26-9001.pdf"]["go"], {"page": "lab", "rid": 7})
        self.assertEqual((r["older lab.pdf"]["phrase"], r["older lab.pdf"]["tone"]), ("2 lines read · all decided", ""))
        self.assertEqual((r["MM-1 detail.jpg"]["phrase"], r["MM-1 detail.jpg"]["tone"]), ("Linked to MM-1", ""))
        self.assertEqual(r["MM-1 detail.jpg"]["go"], {"page": "fieldwork", "photo": 1})
        self.assertEqual((r["IMG_0042.jpg"]["phrase"], r["IMG_0042.jpg"]["tone"]), ("No sample found · link it", "attention"))
        self.assertEqual(r["EI-1 smoke detector.jpg"]["phrase"], "Linked to source B11")
        self.assertEqual((r["GA-01 general arrangement.png"]["sorted"], r["GA-01 general arrangement.png"]["phrase"]), ("Drawing", "Filed as a drawing"))
        self.assertEqual(r["GA-01 general arrangement.png"]["move"]["label"], "Move to photos")
        sds = r["SDS deck coating (fictional).pdf"]
        self.assertEqual((sds["phrase"], sds["tone"], sds["ask"]), ("No results table found · lab report or drawing?", "attention", 2))
        self.assertEqual((r["scan.pdf"]["phrase"], r["scan.pdf"]["tone"]), ("Couldn't read the results table · stored for checking", "attention"))
        self.assertEqual(r["SDS paint.pdf"]["phrase"], "Filed as SDS")

    def test_a_photo_number_without_a_file_is_not_an_upload(self):
        self.assertNotIn("Photo F-004", self.by_name(rows(STATE)))

    def test_newest_first(self):
        names = [r["name"] for r in rows(STATE)]
        self.assertEqual(names[:3], ["scan.pdf", "SDS deck coating (fictional).pdf", "lab-report L-26-9001.pdf"])
        self.assertEqual(names[-1], "older lab.pdf")

    def test_session_only_rows_already_uploaded_and_refused(self):
        session = [{"kind": "skipped", "name": "MM-2.jpg", "at": "2026-12-14 11:00:00"},
                   {"kind": "photo", "skipped": True, "name": "MM-3.jpg", "at": "2026-12-14 11:00:01"},
                   {"kind": "refused", "name": "huge.pdf", "message": "Larger than 20 MB · not added", "at": "2026-12-14 11:00:02"},
                   {"kind": "lab", "name": "lab.pdf", "report": 7, "at": "2026-12-14 11:00:03"}]      # stored: shown from S.reports
        out = rows(STATE, session)
        r = self.by_name(out)
        self.assertEqual((r["MM-2.jpg"]["phrase"], r["MM-2.jpg"]["tone"]), ("Already uploaded · not added", "muted"))
        self.assertEqual(r["MM-3.jpg"]["phrase"], "Already uploaded · not added")
        self.assertEqual((r["huge.pdf"]["phrase"], r["huge.pdf"]["tone"]), ("Larger than 20 MB · not added", "refused"))
        self.assertNotIn("lab.pdf", r)                                        # never shown twice
        self.assertEqual(out[0]["name"], "huge.pdf")

    def test_while_uploading_each_file_has_its_own_row(self):
        queue = [{"name": "a.jpg", "state": "done"}, {"name": "b.jpg", "state": "uploading"}, {"name": "c.jpg", "state": "waiting"}]
        out = rows(STATE, [], queue)
        self.assertEqual([(r["name"], r["phrase"]) for r in out[:2]], [("b.jpg", "Uploading…"), ("c.jpg", "Waiting")])
        self.assertNotIn("a.jpg", self.by_name(out))                          # done: shown from what the server holds

    def test_session_rows_are_marked_so_the_count_is_only_stored_files(self):
        # Seen on the screenshot: a re-upload made it "15 files" while the project still held 14.
        session = [{"kind": "skipped", "name": "lab-report L-26-9001.pdf", "at": "2026-12-14 11:00:00"},
                   {"kind": "refused", "name": "huge.pdf", "message": "Larger than 20 MB · not added", "at": "2026-12-14 11:00:01"}]
        out = rows(STATE, session, [{"name": "b.jpg", "state": "uploading"}])
        self.assertEqual(sorted(r["name"] for r in out if r.get("session")), ["b.jpg", "huge.pdf", "lab-report L-26-9001.pdf"])
        self.assertIn("rows.filter(r => !r.session).length", js("uploadPage"))
        self.assertIn('if (route.page !== "upload") toast(', js("uploadFiles"))   # on Upload the list itself shows it


class PageText(unittest.TestCase):
    def test_no_fictitious_line_on_the_page_it_is_in_the_footer(self):
        upload = js("uploadPage")
        self.assertNotIn("Fictitious files only", upload)
        self.assertIn("fictitious data only", PAGE[PAGE.index('<footer class="app-foot'):][:200])

    def test_one_drop_area_with_choose_files_and_a_drag_highlight(self):
        upload = js("uploadPage")
        self.assertEqual(upload.count('class="dropzone"'), 1)
        self.assertNotIn("panel-body", upload[:upload.index("dropzone")])     # no box inside a box
        self.assertIn("Choose files", upload)
        self.assertIn('dz.classList.add("over")', js("wireUpload"))

    def test_no_spinner_on_the_upload_page_itself(self):
        self.assertIn('route.page === "upload"', js("renderBatch"))
        self.assertNotIn("<progress", js("renderBatch"))

    def test_the_theme_button_is_updated_in_place_so_a_click_leaves_no_ring(self):
        wire = js("wireTheme")
        self.assertNotIn("outerHTML", wire)
        self.assertNotIn(".focus()", wire)
        self.assertIn(":focus-visible { outline: var(--focus)", PAGE)


if __name__ == "__main__":
    unittest.main()
