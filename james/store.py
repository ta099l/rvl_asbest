"""Database layer: objects, samples, lab reports, inspector decisions, asset versions."""
import json
import os
import sqlite3
from datetime import datetime, timezone
import re
from typing import Callable, Dict, List, Optional, Tuple

from ai.james_ai.linker import alias_key
from .linker import Sample, link

SCHEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schema.sql")
STATES = ("approved", "corrected", "rejected")
NOT_SAMPLED = "not sampled"

# Columns added after the first version: a database file made before them gets them added.
_NEW_COLUMNS = {
    "object": [("survey_date", "TEXT"), ("info", "TEXT")],
    "sample": [("deck", "TEXT"), ("status", "TEXT NOT NULL DEFAULT 'sampled'"), ("restriction", "TEXT"),
               ("drawing", "TEXT"), ("quantity", "TEXT"), ("unit", "TEXT")],
    "lab_report": [("source_file", "TEXT"), ("source_sha256", "TEXT"), ("read_method", "TEXT"),
                   ("linker_version", "TEXT"), ("prompt_version", "TEXT"),
                   # soft removal (13 Dec 2026): hidden everywhere, kept with its lines and decisions until the
                   # whole project is deleted
                   ("removed_at", "TEXT"), ("removed_by", "TEXT"), ("removed_reason", "TEXT")],
    "lab_row": [("certificate", "TEXT"), ("method", "TEXT"), ("quantity", "TEXT"), ("remarks", "TEXT"),
                ("ai_code", "TEXT"), ("ai_confidence", "TEXT"), ("ai_reason", "TEXT"), ("ai_source", "TEXT"),
                ("ai_prompt_version", "TEXT"), ("ai_sent", "INTEGER")],
    "photo": [("proposed_sample", "TEXT"), ("proposed_source", "TEXT"), ("proposal_reason", "TEXT")],
    # R4: the Source Record fields of Rolf's sample report
    "source": [("application", "TEXT"), ("ihm_part", "TEXT"), ("ihm_reference", "TEXT"), ("hazardous_material", "TEXT"),
               ("identification_method", "TEXT"), ("identification_status", "TEXT"), ("accessibility", "TEXT"),
               ("visual_reference", "TEXT"), ("reporting_limit", "TEXT"), ("photo_note", "TEXT")],
}
# Tables added after the first version; on an old file they are created and filled once (see _upgrade).
_NEW_TABLES = ("source", "photo", "document", "consultation", "desk_finding", "deletion_log")
# What an inspector may change on a source (bronblad). The source number itself never changes.
SOURCE_FIELDS = ("substance_group", "description", "condition", "quantity", "unit", "assessment", "conclusion", "drawing",
                 # R4: the Source Record fields of Rolf's sample report
                 "application", "ihm_part", "ihm_reference", "hazardous_material", "identification_method",
                 "identification_status", "accessibility", "visual_reference", "reporting_limit", "photo_note")
ASSESSMENTS = ("confirmed", "not hazardous", "PCHM", "not accessible")
# register_log actions about sources, photos, link-check confirmations and certificates typed in by the
# inspector start with these words. They do not change what the linker reads, so they never mark lab
# proposals out of date (register_changed_at skips them), and they do not show in the Fieldwork log.
SOURCE_PHOTO_ACTIONS = ("source ", "photo ", "check ", "lab ", "document ", "consultation ", "desk ")
DOCUMENT_KINDS = ("ga_drawing", "previous_ihm", "sdoc_md", "sds", "maintenance_record", "other")
# Rows of the desk research page: table -> the fields an inspector fills in.
ROW_TABLES = {"consultation": ("consultation", "name_rank", "result"),
              "desk_finding": ("document_id", "document", "supplier_component", "hm_present", "remark")}
HM_PRESENT = ("yes", "no", "unknown")
DOCUMENT_STATUS = ("filed", "ask", "unreadable_lab")
PHOTO_EDITABLE = ("photo_no", "description", "sample_code", "source_no")
# Fields an inspector may change after registering a sample. The code itself never changes:
# lab results and decisions hang on it.
EDITABLE = ("source", "location", "part", "material", "notes", "photo", "deck", "status", "restriction", "drawing",
            "quantity", "unit")
# Intake fields kept in the object's info JSON (besides name, type, IMO, location, project number and date,
# which are columns). Old files simply lack the new keys: project_info() fills them in empty.
PROJECT_INFO = ("client", "client_address", "owner", "owner_address", "surveyor", "technical_responsible",
                "project_coordinator", "survey_period",
                # assignment
                "contact", "reason", "scope", "planned_work",
                # project
                "survey_type",
                # vessel (IMO number is the object's ref column)
                "flag", "year_built", "yard", "operator",
                # survey location, kept apart from the vessel (Rolf's work process); `site` is made from these
                "loc_port", "loc_yard", "loc_quay", "loc_dock", "loc_country", "loc_dates",
                # "yes" only for a project with real data; empty = fictional (CLAUDE.md rule 6). The server only
                # accepts "yes" while JAMES_REAL_DATA_ALLOWED=1 (Tasnim, 29 Dec 2026; Ivan: to review)
                "real_data")
# The parts of the survey location, in the order they are written in "Survey Location".
LOCATION_PARTS = ("loc_quay", "loc_dock", "loc_yard", "loc_port", "loc_country")
# Columns of the object table that the intake page may change.
OBJECT_FIELDS = ("name", "kind", "ref", "site", "project", "survey_date")
# register_log code for a change to the project details (not a sample, so no report goes out of date).
PROJECT_LOG_CODE = "(project)"


def check_sample(s: Sample) -> None:
    """The minimum a field registration needs before a lab result can be linked to it."""
    missing = [n for n, v in (("code", s.id), ("location", s.location), ("material", s.material)) if not (v or "").strip()]
    if missing:
        raise ValueError("a sample needs " + ", ".join(missing))
    if s.status not in ("sampled", NOT_SAMPLED):
        raise ValueError(f"status must be 'sampled' or '{NOT_SAMPLED}'")
    if s.status == NOT_SAMPLED and not (s.restriction or "").strip():
        raise ValueError("a place that was not sampled needs the reason (it goes to the survey limitations)")


def _schema_table(name: str) -> str:
    """The CREATE TABLE statement for one table, taken from schema.sql, so old files get exactly the same table."""
    with open(SCHEMA, encoding="utf-8") as f:
        sql = re.sub(r"--[^\n]*", "", f.read())
    stmt = next(x for x in sql.split(";") if re.match(rf"\s*CREATE TABLE {name}\s*\(", x))
    return stmt.strip().replace(f"CREATE TABLE {name}", f"CREATE TABLE IF NOT EXISTS {name}", 1)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Store:
    def __init__(self, path: str = ":memory:", group_of: Optional[Callable[[str], Optional[str]]] = None):
        """group_of: sample code -> substance group (the app passes app.ihm.group_for_code); None leaves it empty."""
        self.group_of = group_of or (lambda code: None)
        # One connection shared by the server's threads; the server holds one lock around every Store call.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        exists = self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='object'").fetchone()
        if not exists:
            with open(SCHEMA, encoding="utf-8") as f:
                self.db.executescript(f.read())
        else:
            self._upgrade()

    def _upgrade(self) -> None:
        """Bring a database file from an older schema up to date, without losing data."""
        with self.db:
            tables = {r["name"] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            missing = [t for t in _NEW_TABLES if t not in tables]
            for t in missing:                               # the same CREATE TABLE as schema.sql, no copy
                self.db.execute(_schema_table(t))
            for table, cols in _NEW_COLUMNS.items():
                have = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})")}
                for name, typ in cols:
                    if name not in have:
                        self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")
            self.db.execute("CREATE TABLE IF NOT EXISTS register_log (id INTEGER PRIMARY KEY, "
                            "object_id INTEGER NOT NULL REFERENCES object(id), code TEXT NOT NULL, "
                            "action TEXT NOT NULL, detail TEXT NOT NULL, changed_by TEXT NOT NULL, "
                            "changed_at TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS signoff (id INTEGER PRIMARY KEY, "
                            "report_id INTEGER NOT NULL REFERENCES lab_report(id), signed_by TEXT NOT NULL, "
                            "signed_at TEXT NOT NULL, open_items TEXT NOT NULL)")
        if "source" in missing:
            # Filled ONCE, when the tables are new: running the upgrade again changes nothing, and a photo
            # an inspector unlinked later is never recreated from the old text field. Nothing is deleted.
            for o in self.objects():
                for smp in self.register(o["id"]):
                    self._sync_sample(o["id"], smp, "James (database upgrade)")

    # ---------- objects and samples ----------
    def add_object(self, name: str, kind: str, ref: str, site: str, project: str,
                   samples: List[Sample], survey_date: str = "", info: Optional[Dict[str, str]] = None) -> int:
        """Add an object with its sample register.

        A code that appears twice in the register is refused: the linker could
        only guess which of the two a lab result belongs to (test case TC04).
        """
        if not (name or "").strip() or not (project or "").strip() or not (site or "").strip():
            raise ValueError("a project needs a name, a project number and a survey location")
        for s in samples:
            check_sample(s)
        codes = [s.id for s in samples]
        dupes = sorted({c for c in codes if codes.count(c) > 1})
        if dupes:
            raise ValueError("the sample register has duplicate codes: " + ", ".join(dupes) +
                             ". Fix the field registration first; the system will not choose between them.")
        with self.db:
            # Never reuse the number of a deleted project: a window that still has it open must not land in a new one.
            oid = 1 + self.db.execute("SELECT MAX(n) FROM (SELECT COALESCE(MAX(id), 0) n FROM object "
                                      "UNION ALL SELECT COALESCE(MAX(object_id), 0) FROM deletion_log)").fetchone()[0]
            self.db.execute(
                "INSERT INTO object(id,name,kind,ref,site,project,survey_date,info) VALUES (?,?,?,?,?,?,?,?)",
                (oid, name.strip(), kind, ref, site.strip(), project.strip(), survey_date,
                 json.dumps({k: (info or {}).get(k, "") for k in PROJECT_INFO})))
            self.db.executemany(
                "INSERT INTO sample(object_id,code,source,location,part,material,notes,photo,deck,status,"
                "restriction,drawing,quantity,unit) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(oid, s.id, s.source, s.location, s.part, s.material, s.notes, s.photo, s.deck,
                  s.status or "sampled", s.restriction, s.drawing, s.quantity, s.unit) for s in samples])
        for s in samples:
            self._sync_sample(oid, s, "James (project created)")
        return oid

    def object(self, object_id: int) -> sqlite3.Row:
        return self.db.execute("SELECT * FROM object WHERE id=?", (object_id,)).fetchone()

    def register(self, object_id: int) -> List[Sample]:
        rows = self.db.execute("SELECT * FROM sample WHERE object_id=? ORDER BY rowid", (object_id,))
        return [Sample(r["code"], r["source"], r["location"], r["part"], r["material"],
                       r["notes"], r["photo"], r["deck"] or "", r["status"] or "sampled",
                       r["restriction"] or "", r["drawing"] or "", r["quantity"] or "", r["unit"] or "") for r in rows]

    def project_info(self, object_id: int) -> Dict[str, str]:
        raw = self.object(object_id)["info"]
        return {k: "" for k in PROJECT_INFO} | (json.loads(raw) if raw else {})

    def objects(self) -> List[sqlite3.Row]:
        return self.db.execute("SELECT * FROM object ORDER BY id").fetchall()

    def update_object(self, object_id: int, changes: Dict[str, str], by: str) -> None:
        """Change the project details (intake page). Logged old -> new under PROJECT_LOG_CODE, so the
        report keeps a trace of who changed what; it does not mark lab reports out of date."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        row = self.object(object_id)
        if row is None:
            raise ValueError("unknown project")
        bad = set(changes) - set(OBJECT_FIELDS) - set(PROJECT_INFO)
        if bad:
            raise ValueError("these fields cannot be changed: " + ", ".join(sorted(bad)))
        old = {k: row[k] or "" for k in OBJECT_FIELDS} | self.project_info(object_id)
        new = old | {k: (v or "").strip() for k, v in changes.items()}
        if not new["name"] or not new["project"] or not new["site"]:
            raise ValueError("a project needs a name, a project number and a survey location")
        diffs = [f"{k}: {old[k] or '–'} -> {new[k] or '–'}" for k in (*OBJECT_FIELDS, *PROJECT_INFO) if old[k] != new[k]]
        if not diffs:
            return
        with self.db:
            self.db.execute("UPDATE object SET " + ", ".join(f"{k}=?" for k in OBJECT_FIELDS) + ", info=? WHERE id=?",
                            [new[k] for k in OBJECT_FIELDS] + [json.dumps({k: new[k] for k in PROJECT_INFO}), object_id])
            self._log_register(object_id, PROJECT_LOG_CODE, "changed", "; ".join(diffs), by)

    # ---------- field registration ----------
    def add_sample(self, object_id: int, s: Sample, by: str) -> None:
        """Register one sample (or a place that could not be sampled). Logged with name and time."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        s.id = (s.id or "").strip()
        check_sample(s)
        if s.id in {x.id for x in self.register(object_id)}:
            raise ValueError(f"sample code {s.id} is already registered for this object; codes must be unique")
        same = next((x.id for x in self.register(object_id) if alias_key(x.id) and alias_key(x.id) == alias_key(s.id)), None)
        if same:
            raise ValueError(f"{s.id} is the same sample as {same} in another notation; use {same}")
        with self.db:
            self.db.execute(
                "INSERT INTO sample(object_id,code,source,location,part,material,notes,photo,deck,status,"
                "restriction,drawing,quantity,unit) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (object_id, s.id, s.source, s.location, s.part, s.material, s.notes, s.photo, s.deck,
                 s.status, s.restriction, s.drawing, s.quantity, s.unit))
            self._log_register(object_id, s.id, "added", f"{s.material} at {s.location}"
                               + (f" ({s.status}: {s.restriction})" if s.status == NOT_SAMPLED else "")
                               + ("; code reused after removal" if s.id in self.removed_codes(object_id) else ""), by)
        self._sync_sample(object_id, s, by)

    def update_sample(self, object_id: int, code: str, changes: Dict[str, str], by: str) -> None:
        """Change registered fields of a sample. The code never changes; every change is logged old -> new."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        bad = set(changes) - set(EDITABLE)
        if bad:
            raise ValueError("these fields cannot be changed: " + ", ".join(sorted(bad)))
        old = next((x for x in self.register(object_id) if x.id == code), None)
        if old is None:
            raise ValueError(f"unknown sample {code!r}")
        new = Sample(**{**old.__dict__, **{k: (v or "").strip() for k, v in changes.items()}})
        check_sample(new)
        if new.status == NOT_SAMPLED and old.status != NOT_SAMPLED and self._has_links(object_id, code):
            raise ValueError(f"{code} already has a linked lab result, so it cannot become 'not sampled'")
        diffs = [f"{k}: {getattr(old, k) or '–'} -> {getattr(new, k) or '–'}"
                 for k in EDITABLE if getattr(old, k) != getattr(new, k)]
        if not diffs:
            return
        with self.db:
            self.db.execute(
                "UPDATE sample SET " + ", ".join(f"{k}=?" for k in EDITABLE) + " WHERE object_id=? AND code=?",
                [getattr(new, k) for k in EDITABLE] + [object_id, code])
            self._log_register(object_id, code, "changed", "; ".join(diffs), by)
            if old.photo and old.photo != new.photo:         # unlink, never delete: the row and its file stay
                cur = self.db.execute("UPDATE photo SET sample_code=NULL WHERE object_id=? AND photo_no=? AND sample_code=?",
                                      (object_id, old.photo, code))
                if cur.rowcount:
                    self._log_register(object_id, old.photo, "photo unlinked", f"from sample {code}", by)
            if old.source != new.source:
                cur = self.db.execute("UPDATE photo SET source_no=? WHERE object_id=? AND sample_code=?",
                                      (new.source or None, object_id, code))
                if cur.rowcount:
                    self._log_register(object_id, code, "photo changed",
                                       f"photos of sample {code}: source {old.source or '–'} -> {new.source or '–'}", by)
        self._sync_sample(object_id, new, by)

    # ---------- sources (bronbladen) and photos ----------
    def _sync_sample(self, object_id: int, s: Sample, by: str) -> None:
        """Make sure the source and photo a sample names exist as rows. Adds, never overwrites:
        a new source copies quantity and unit from the first sample that names it."""
        with self.db:
            if (s.source or "").strip():
                cur = self.db.execute(
                    "INSERT OR IGNORE INTO source(object_id,source_no,substance_group,quantity,unit,updated_by,updated_at) "
                    "VALUES (?,?,?,?,?,?,?)", (object_id, s.source.strip(), self.group_of(s.id), s.quantity or None,
                                               s.unit or None, by.strip(), _now()))
                if cur.rowcount:
                    self._log_register(object_id, s.source.strip(), "source added", f"from sample {s.id}", by)
            if (s.photo or "").strip():
                no = s.photo.strip()
                row = self.db.execute("SELECT sample_code FROM photo WHERE object_id=? AND photo_no=?", (object_id, no)).fetchone()
                if row is None:
                    n = self.db.execute("SELECT COUNT(*) FROM photo WHERE object_id=?", (object_id,)).fetchone()[0]
                    self.db.execute("INSERT INTO photo(object_id,photo_no,source_no,sample_code,sort_order) VALUES (?,?,?,?,?)",
                                    (object_id, no, (s.source or "").strip() or None, s.id, n + 1))
                    self._log_register(object_id, no, "photo added", f"for sample {s.id}, no file yet", by)
                elif row["sample_code"] is None:
                    self.db.execute("UPDATE photo SET sample_code=?, source_no=? WHERE object_id=? AND photo_no=?",
                                    (s.id, (s.source or "").strip() or None, object_id, no))
                    self._log_register(object_id, no, "photo linked", f"to sample {s.id}", by)

    def sources(self, object_id: int) -> Dict[str, sqlite3.Row]:
        return {r["source_no"]: r for r in
                self.db.execute("SELECT * FROM source WHERE object_id=? ORDER BY source_no", (object_id,))}

    def photos(self, object_id: int) -> List[sqlite3.Row]:
        return self.db.execute("SELECT * FROM photo WHERE object_id=? ORDER BY sort_order, id", (object_id,)).fetchall()

    def photo(self, photo_id: int) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM photo WHERE id=?", (photo_id,)).fetchone()

    def photo_by_sha(self, object_id: int, sha: str) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM photo WHERE object_id=? AND sha256=?", (object_id, sha)).fetchone()

    def add_photo_file(self, object_id: int, f: Dict[str, object], by: str, fill_id: Optional[int] = None) -> int:
        """Record an uploaded file. fill_id: an existing photo row without a file (same photo number) that
        gets this file, so no duplicate row is made. Otherwise a new row with f['photo_no']."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        cols = ("stored_name", "original_name", "sha256", "mime", "width", "height")
        with self.db:
            if fill_id is not None:
                self.db.execute("UPDATE photo SET " + ", ".join(f"{c}=?" for c in cols) + ", uploaded_by=?, uploaded_at=? "
                                "WHERE id=? AND object_id=? AND stored_name IS NULL",
                                [f[c] for c in cols] + [by.strip(), _now(), fill_id, object_id])
                no = self.photo(fill_id)["photo_no"]
                self._log_register(object_id, no, "photo file added", f"{f['original_name']} (matched by photo number)", by)
                return fill_id
            n = self.db.execute("SELECT COALESCE(MAX(sort_order), 0) FROM photo WHERE object_id=?", (object_id,)).fetchone()[0]
            cur = self.db.execute(
                "INSERT INTO photo(object_id,photo_no," + ",".join(cols) + ",proposed_sample,proposed_source,proposal_reason,"
                "sort_order,uploaded_by,uploaded_at) VALUES (" + ",".join("?" * (len(cols) + 8)) + ")",
                [object_id, f["photo_no"], *[f[c] for c in cols], f.get("proposed_sample"), f.get("proposed_source"),
                 f.get("proposal_reason"), n + 1, by.strip(), _now()])
            self._log_register(object_id, f["photo_no"], "photo added",
                               f"{f['original_name']}; proposed: {f.get('proposed_sample') or f.get('proposed_source') or 'no link'}", by)
            return cur.lastrowid

    def update_photo(self, object_id: int, photo_id: int, changes: Dict[str, Optional[str]], by: str) -> None:
        """Change number, description or link of a photo. Logged old -> new; an unlink keeps the row."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        row = self.photo(photo_id)
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown photo in this project")
        bad = set(changes) - set(PHOTO_EDITABLE)
        if bad:
            raise ValueError("these fields cannot be changed: " + ", ".join(sorted(bad)))
        new = {k: (v or "").strip() or None for k, v in changes.items()}
        if "photo_no" in new:
            if not new["photo_no"]:
                raise ValueError("a photo needs a number")
            clash = self.db.execute("SELECT 1 FROM photo WHERE object_id=? AND photo_no=? AND id<>?",
                                    (object_id, new["photo_no"], photo_id)).fetchone()
            if clash:
                raise ValueError(f"photo number {new['photo_no']} is already used in this project")
        if new.get("sample_code") and new["sample_code"] not in {s.id for s in self.register(object_id)}:
            raise ValueError(f"unknown sample {new['sample_code']!r}")
        if new.get("source_no") and new["source_no"] not in self.sources(object_id):
            raise ValueError(f"unknown source {new['source_no']!r}")
        diffs = [f"{k}: {row[k] or '–'} -> {v or '–'}" for k, v in new.items() if (row[k] or None) != v]
        if not diffs:
            return
        linked = {"sample_code", "source_no"} & set(new)
        action = ("photo unlinked" if linked and not (new.get("sample_code") or new.get("source_no"))
                  else "photo linked" if linked else "photo changed")
        with self.db:
            self.db.execute("UPDATE photo SET " + ", ".join(f"{k}=?" for k in new) + " WHERE id=?", [*new.values(), photo_id])
            self._log_register(object_id, new.get("photo_no") or row["photo_no"], action, "; ".join(diffs), by)

    # ---------- documents (drawings now; previous IHMs, SDoC/MD and SDS later) ----------
    def add_document(self, object_id: int, f: Dict[str, object], by: str) -> int:
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        if f["kind"] not in DOCUMENT_KINDS or f.get("status", "filed") not in DOCUMENT_STATUS:
            raise ValueError("unknown document kind or status")
        with self.db:
            cur = self.db.execute(
                "INSERT INTO document(object_id,kind,status,stored_name,original_name,sha256,mime,size,uploaded_by,uploaded_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (object_id, f["kind"], f.get("status", "filed"), f["stored_name"], f["original_name"], f["sha256"],
                 f["mime"], f["size"], by.strip(), _now()))
            self._log_register(object_id, str(f["original_name"]), "document added", f"{f['kind']} ({f.get('status', 'filed')})", by)
            return cur.lastrowid

    def document(self, doc_id: int) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM document WHERE id=?", (doc_id,)).fetchone()

    def document_by_sha(self, object_id: int, sha: str) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM document WHERE object_id=? AND sha256=?", (object_id, sha)).fetchone()

    def documents(self, object_id: int) -> List[sqlite3.Row]:
        return self.db.execute("SELECT * FROM document WHERE object_id=? ORDER BY id", (object_id,)).fetchall()

    def update_document(self, object_id: int, doc_id: int, kind: str, status: str, by: str) -> None:
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        row = self.document(doc_id)
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown document in this project")
        if kind not in DOCUMENT_KINDS or status not in DOCUMENT_STATUS:
            raise ValueError("unknown document kind or status")
        with self.db:
            self.db.execute("UPDATE document SET kind=?, status=? WHERE id=?", (kind, status, doc_id))
            self._log_register(object_id, row["original_name"] or str(doc_id), "document changed",
                               f"{row['kind']} ({row['status']}) -> {kind} ({status})", by)

    def remove_document(self, object_id: int, doc_id: int, by: str, why: str) -> None:
        """Only to move a wrongly sorted file to the photos; the move is logged (the file itself stays)."""
        row = self.document(doc_id)
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown document in this project")
        with self.db:
            self.db.execute("DELETE FROM document WHERE id=?", (doc_id,))
            self._log_register(object_id, row["original_name"] or str(doc_id), "document moved", why, by)

    def remove_photo(self, object_id: int, photo_id: int, by: str, why: str) -> None:
        """Only to move a wrongly sorted file to the drawings; the move is logged (the file itself stays).
        A photo number that was registered before the upload (no proposal of its own) keeps its row: only the
        file is taken off it again, so the number stays known as "photo missing"."""
        row = self.photo(photo_id)
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown photo in this project")
        with self.db:
            if row["proposal_reason"] is None:            # filled a registered number: keep the number
                self.db.execute("UPDATE photo SET stored_name=NULL, original_name=NULL, sha256=NULL, mime=NULL, "
                                "width=NULL, height=NULL, uploaded_by=NULL, uploaded_at=NULL WHERE id=?", (photo_id,))
            else:
                self.db.execute("DELETE FROM photo WHERE id=?", (photo_id,))
            self._log_register(object_id, row["photo_no"], "photo moved", why, by)

    # ---------- desk research rows: consultation (2.2) and desk findings ----------
    def table_rows(self, table: str, object_id: int) -> List[sqlite3.Row]:
        if table not in ROW_TABLES:
            raise ValueError("unknown table")
        return self.db.execute(f"SELECT * FROM {table} WHERE object_id=? ORDER BY sort_order, id", (object_id,)).fetchall()

    def save_row(self, table: str, object_id: int, row_id: Optional[int], fields: Dict[str, object], by: str) -> int:
        """Add a row (row_id None) or change one; logged old -> new. Only the listed fields can be set."""
        if table not in ROW_TABLES:
            raise ValueError("unknown table")
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        allowed = ROW_TABLES[table]
        bad = set(fields) - set(allowed)
        if bad:
            raise ValueError("these fields cannot be changed: " + ", ".join(sorted(bad)))
        new = {k: (v.strip() if isinstance(v, str) else v) or None for k, v in fields.items()}
        if new.get("hm_present") and new["hm_present"] not in HM_PRESENT:
            raise ValueError("hazardous material present must be yes, no or unknown")
        if new.get("document_id"):
            doc = self.document(int(new["document_id"]))
            if doc is None or doc["object_id"] != object_id:
                raise ValueError("unknown document in this project")
        label = "consultation" if table == "consultation" else "desk finding"
        with self.db:
            if row_id is None:
                n = self.db.execute(f"SELECT COALESCE(MAX(sort_order), 0) FROM {table} WHERE object_id=?", (object_id,)).fetchone()[0]
                cols = ["object_id", *new, "sort_order", "updated_by", "updated_at"]
                cur = self.db.execute(f"INSERT INTO {table}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                                      [object_id, *new.values(), n + 1, by.strip(), _now()])
                self._log_register(object_id, label, f"{label} added", "; ".join(f"{k}: {v}" for k, v in new.items() if v) or "empty row", by)
                return cur.lastrowid
            row = self.db.execute(f"SELECT * FROM {table} WHERE id=?", (row_id,)).fetchone()
            if row is None or row["object_id"] != object_id:
                raise ValueError("unknown row in this project")
            diffs = [f"{k}: {row[k] or '–'} -> {v or '–'}" for k, v in new.items() if (row[k] or None) != v]
            if diffs:
                self.db.execute(f"UPDATE {table} SET " + ", ".join(f"{k}=?" for k in new) + ", updated_by=?, updated_at=? WHERE id=?",
                                [*new.values(), by.strip(), _now(), row_id])
                self._log_register(object_id, label, f"{label} changed", "; ".join(diffs), by)
            return row_id

    def delete_row(self, table: str, object_id: int, row_id: int, by: str) -> None:
        if table not in ROW_TABLES:
            raise ValueError("unknown table")
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        row = self.db.execute(f"SELECT * FROM {table} WHERE id=?", (row_id,)).fetchone()
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown row in this project")
        label = "consultation" if table == "consultation" else "desk finding"
        with self.db:
            self.db.execute(f"DELETE FROM {table} WHERE id=?", (row_id,))
            self._log_register(object_id, label, f"{label} removed",
                               "; ".join(f"{k}: {row[k]}" for k in ROW_TABLES[table] if row[k]) or "empty row", by)

    def lab_report_by_sha(self, object_id: int, sha: str) -> Optional[sqlite3.Row]:
        """A removed report does not count: the same PDF may be uploaded again."""
        return self.db.execute("SELECT * FROM lab_report WHERE object_id=? AND source_sha256=? AND removed_at IS NULL",
                               (object_id, sha)).fetchone()

    # ---------- removing mistakes (13 Dec 2026): a named inspector and a reason, one log line each ----------
    SIGNED_LOCK = ("is in the signed report {label} and can no longer change. Correcting a signed report is not "
                   "possible in James yet: ask the team.")

    def live_reports(self, object_id: int) -> List[sqlite3.Row]:
        """The lab reports of a project that are not removed, oldest first."""
        return self.db.execute("SELECT * FROM lab_report WHERE object_id=? AND removed_at IS NULL ORDER BY id",
                               (object_id,)).fetchall()

    def signed_report(self, object_id: int) -> Optional[sqlite3.Row]:
        """The first signed report of a project that is not removed, or None."""
        return self.db.execute("SELECT l.* FROM lab_report l WHERE l.object_id=? AND l.removed_at IS NULL AND EXISTS "
                               "(SELECT 1 FROM signoff s WHERE s.report_id = l.id) ORDER BY l.id LIMIT 1",
                               (object_id,)).fetchone()

    @staticmethod
    def _who_why(by: str, why: str) -> Tuple[str, str]:
        """A named inspector is required; a reason is optional (Tasnim, 13 Dec 2026)."""
        if not (by or "").strip():
            raise ValueError("enter the inspector name first: every removal is signed")
        return by.strip(), (why or "").strip()

    @staticmethod
    def _because(why: str, sep: str = "; reason: ") -> str:
        """The reason part of a log line, or nothing when no reason was given."""
        return f"{sep}{why}" if why else ""

    def photo_lock(self, object_id: int, row: sqlite3.Row) -> Optional[str]:
        """Why a photo cannot be removed, or None. A linked photo is part of a signed report's Source Records."""
        signed = self.signed_report(object_id)
        if signed is not None and (row["sample_code"] or row["source_no"]):
            return f"Photo {row['photo_no']} " + self.SIGNED_LOCK.format(label=signed["label"])
        return None

    def document_lock(self, object_id: int, row: sqlite3.Row) -> Optional[str]:
        """Appendix C of a signed report lists every document of the project."""
        signed = self.signed_report(object_id)
        if signed is not None:
            return f"Document {row['original_name'] or row['id']} " + self.SIGNED_LOCK.format(label=signed["label"])
        return None

    def report_lock(self, report: sqlite3.Row) -> Optional[str]:
        if self.signoff(report["id"]):
            return f"Lab report {report['label']} is signed and can no longer change. Correcting a signed report " \
                   "is not possible in James yet: ask the team."
        return None

    def remove_photo_item(self, object_id: int, photo_id: int, by: str, why: str) -> Optional[str]:
        """Remove a photo row. Returns its stored file name, for the caller to delete the file when unused."""
        by, why = self._who_why(by, why)
        row = self.photo(photo_id)
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown photo in this project")
        lock = self.photo_lock(object_id, row)
        if lock:
            raise ValueError(lock)
        with self.db:
            self.db.execute("DELETE FROM photo WHERE id=?", (photo_id,))
            self._log_register(object_id, row["photo_no"], "photo removed",
                               f"{row['original_name'] or 'no file'}" + self._because(why), by)
        return row["stored_name"]

    def remove_document_item(self, object_id: int, doc_id: int, by: str, why: str) -> str:
        """Remove a document row; desk findings keep their text but lose the link. Returns the stored file name."""
        by, why = self._who_why(by, why)
        row = self.document(doc_id)
        if row is None or row["object_id"] != object_id:
            raise ValueError("unknown document in this project")
        lock = self.document_lock(object_id, row)
        if lock:
            raise ValueError(lock)
        with self.db:
            n = self.db.execute("UPDATE desk_finding SET document_id=NULL WHERE object_id=? AND document_id=?",
                                (object_id, doc_id)).rowcount
            self.db.execute("DELETE FROM document WHERE id=?", (doc_id,))
            self._log_register(object_id, row["original_name"] or str(doc_id), "document removed",
                               f"{row['kind']}" + (f"; {n} desk finding(s) keep their text, link cleared" if n else "")
                               + self._because(why), by)
        return row["stored_name"]

    def removed_codes(self, object_id: int) -> set:
        """Sample codes that were removed from this project: never suggested again (the inspector may type one)."""
        return {r["code"] for r in self.db.execute(
            "SELECT code FROM register_log WHERE object_id=? AND action='sample removed'", (object_id,))}

    def removed_sources(self, object_id: int) -> set:
        """Source numbers that were removed: never given out again, so the report keeps the gap (R4)."""
        return {r["code"] for r in self.db.execute(
            "SELECT code FROM register_log WHERE object_id=? AND action='source removed'", (object_id,))}

    def sample_lock(self, object_id: int, code: str) -> Optional[str]:
        """Why a sample cannot be removed: ANY current decision (approved or corrected, on a report that is not
        removed) links to it, also a correction made on another lab line."""
        for rep in self.live_reports(object_id):
            for d in self.current_decisions(rep["id"]).values():
                if d["state"] in ("approved", "corrected") and d["sample_code"] == code:
                    if self.signoff(rep["id"]):
                        return (f"{code} is in the signed report {rep['label']} and can no longer change. Correcting "
                                "a signed report is not possible in James yet: ask the team.")
                    return (f"{code} is linked to a lab result (line {d['idx'] + 1} of {rep['label']}). First withdraw "
                            "that: Lab results → Change decision → Reject or link elsewhere.")
        return None

    def remove_sample_item(self, object_id: int, code: str, by: str, why: str) -> dict:
        """Remove a sample. Its photos are unlinked (they stay, under Unlinked photos); a 'photo missing' row that
        exists only because this sample named that number goes too. The source stays."""
        by, why = self._who_why(by, why)
        smp = next((x for x in self.register(object_id) if x.id == code), None)
        if smp is None:
            raise ValueError(f"unknown sample {code!r} in this project")
        lock = self.sample_lock(object_id, code)
        if lock:
            raise ValueError(lock)
        with self.db:
            placeholders = self.db.execute("DELETE FROM photo WHERE object_id=? AND sample_code=? AND stored_name IS NULL",
                                           (object_id, code)).rowcount
            unlinked = self.db.execute("UPDATE photo SET sample_code=NULL, source_no=NULL WHERE object_id=? AND sample_code=?",
                                       (object_id, code)).rowcount
            self.db.execute("DELETE FROM sample WHERE object_id=? AND code=?", (object_id, code))
            self._log_register(object_id, code, "sample removed",
                               f"{smp.material or '–'} at {smp.location or '–'}"
                               + (f"; {unlinked} photo(s) unlinked" if unlinked else "")
                               + (f"; {placeholders} photo number(s) without a file removed" if placeholders else "")
                               + self._because(why), by)
        return {"unlinked": unlinked, "placeholders": placeholders}

    def source_lock(self, object_id: int, source_no: str, remove_samples: bool) -> Optional[str]:
        """A source with a sample in a signed report cannot change at all. Removing its samples too needs every one
        of them free; moving them to another source is still possible then."""
        for code in [x.id for x in self.register(object_id) if (x.source or "").strip() == source_no]:
            lock = self.sample_lock(object_id, code)
            if lock and "signed report" in lock:
                return f"Source {source_no}: {lock}"
            if lock and remove_samples:
                return (f"Source {source_no} cannot be removed together with its samples: {lock} "
                        "Or choose to move the samples to another source.")
        return None

    def remove_source_item(self, object_id: int, source_no: str, by: str, why: str, move_to: Optional[str]) -> dict:
        """Remove a source. Its samples move to `move_to` (another source) or, with move_to None, are removed too.
        Photos linked only to this source are unlinked. The number is never given out again."""
        by, why = self._who_why(by, why)
        if source_no not in self.sources(object_id):
            raise ValueError(f"unknown source {source_no!r} in this project")
        codes = [x.id for x in self.register(object_id) if (x.source or "").strip() == source_no]
        if move_to is not None:
            move_to = move_to.strip()
            if move_to == source_no or move_to not in self.sources(object_id):
                raise ValueError("choose another existing source to move the samples to")
        lock = self.source_lock(object_id, source_no, remove_samples=bool(codes) and move_to is None)
        if lock:
            raise ValueError(lock)
        for code in codes:                         # each step logged on its own, as for any other change
            if move_to is None:
                self.remove_sample_item(object_id, code, by, f"removed with source {source_no}" + self._because(why, ": "))
            else:
                self.update_sample(object_id, code, {"source": move_to}, by)
        with self.db:
            unlinked = self.db.execute("UPDATE photo SET source_no=NULL WHERE object_id=? AND source_no=? AND sample_code IS NULL",
                                       (object_id, source_no)).rowcount
            self.db.execute("DELETE FROM source WHERE object_id=? AND source_no=?", (object_id, source_no))
            self._log_register(object_id, source_no, "source removed",
                               (f"{len(codes)} sample(s) " + (f"moved to {move_to}" if move_to else "removed too") if codes
                                else "no samples") + (f"; {unlinked} photo(s) unlinked" if unlinked else "")
                               + self._because(why), by)
        return {"samples": len(codes), "unlinked": unlinked}

    # ---------- deleting a whole project (13 Dec 2026) ----------
    def project_counts(self, object_id: int) -> Dict[str, int]:
        q = lambda sql: self.db.execute(sql, (object_id,)).fetchone()[0]
        return {"samples": q("SELECT COUNT(*) FROM sample WHERE object_id=?"),
                "sources": q("SELECT COUNT(*) FROM source WHERE object_id=?"),
                "photos": q("SELECT COUNT(*) FROM photo WHERE object_id=?"),
                "documents": q("SELECT COUNT(*) FROM document WHERE object_id=?"),
                "lab reports": q("SELECT COUNT(*) FROM lab_report WHERE object_id=?"),
                "decisions": q("SELECT COUNT(*) FROM decision d JOIN lab_row r ON r.id = d.lab_row_id "
                               "JOIN lab_report l ON l.id = r.report_id WHERE l.object_id=?")}

    def had_signed(self, object_id: int) -> bool:
        return self.db.execute("SELECT 1 FROM signoff s JOIN lab_report l ON l.id = s.report_id WHERE l.object_id=? "
                               "LIMIT 1", (object_id,)).fetchone() is not None

    def delete_project(self, object_id: int, by: str, typed_project: str) -> List[int]:
        """Delete every row of a project in one transaction, after one line in deletion_log (number, who, when,
        counts, signed: nothing else). Returns the ids of its lab reports, so the caller can clear its memory."""
        if not (by or "").strip():
            raise ValueError("enter the inspector name first: every delete is signed")
        obj = self.object(object_id)
        if obj is None:
            raise ValueError("unknown project")
        if (typed_project or "").strip() != obj["project"].strip():
            raise ValueError(f"type the project number {obj['project']} exactly to confirm; nothing was deleted")
        reports = [r["id"] for r in self.db.execute("SELECT id FROM lab_report WHERE object_id=?", (object_id,))]
        rows = "SELECT id FROM lab_row WHERE report_id IN (SELECT id FROM lab_report WHERE object_id=?)"
        with self.db:
            self.db.execute("INSERT INTO deletion_log(object_id,project,deleted_by,deleted_at,counts,had_signed) "
                            "VALUES (?,?,?,?,?,?)", (object_id, obj["project"], by.strip(), _now(),
                                                    json.dumps(self.project_counts(object_id)), int(self.had_signed(object_id))))
            self.db.execute(f"DELETE FROM decision WHERE lab_row_id IN ({rows})", (object_id,))
            self.db.execute("DELETE FROM asset_entry WHERE version_id IN (SELECT id FROM asset_version WHERE object_id=?)",
                            (object_id,))
            self.db.execute(f"DELETE FROM asset_entry WHERE lab_row_id IN ({rows})", (object_id,))
            self.db.execute("DELETE FROM signoff WHERE report_id IN (SELECT id FROM lab_report WHERE object_id=?)", (object_id,))
            self.db.execute("DELETE FROM lab_row WHERE report_id IN (SELECT id FROM lab_report WHERE object_id=?)", (object_id,))
            for table in ("lab_report", "asset_version", "photo", "document", "consultation", "desk_finding", "source",
                          "sample", "register_log"):
                self.db.execute(f"DELETE FROM {table} WHERE object_id=?", (object_id,))
            self.db.execute("DELETE FROM object WHERE id=?", (object_id,))
        return reports

    def deletions(self) -> List[dict]:
        return [{"project": r["project"], "by": r["deleted_by"], "at": r["deleted_at"], "counts": json.loads(r["counts"]),
                 "had_signed": bool(r["had_signed"])}
                for r in self.db.execute("SELECT * FROM deletion_log ORDER BY id DESC")]

    def deletion_of(self, object_id: int) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM deletion_log WHERE object_id=? ORDER BY id DESC LIMIT 1",
                               (object_id,)).fetchone()

    def remove_lab_report(self, object_id: int, report_id: int, by: str, why: str, practice: bool = False) -> str:
        """'deleted' when no line was decided; else 'soft': hidden, every approved or corrected line withdrawn by a
        new decision (never erased), lines and decisions kept until the whole project is deleted."""
        by, why = self._who_why(by, why)
        rep = self.db.execute("SELECT * FROM lab_report WHERE id=?", (report_id,)).fetchone()
        if rep is None or rep["object_id"] != object_id or rep["removed_at"]:
            raise ValueError("unknown lab report in this project")
        lock = self.report_lock(rep)
        if lock:
            raise ValueError(lock)
        current = self.current_decisions(report_id)
        with self.db:
            if not current:
                self.db.execute("DELETE FROM lab_row WHERE report_id=?", (report_id,))
                self.db.execute("DELETE FROM lab_report WHERE id=?", (report_id,))
                kind = "deleted"
            else:
                withdrawn = 0
                if not practice:
                    for d in current.values():
                        if d["state"] in ("approved", "corrected"):
                            self.db.execute("INSERT INTO decision(lab_row_id,state,sample_code,decided_by,decided_at,note) "
                                            "VALUES (?,?,?,?,?,?)", (d["lab_row_id"], "rejected", None, by, _now(),
                                                                     "withdrawn: report removed" + self._because(why, " – ")))
                            withdrawn += 1
                self.db.execute("UPDATE lab_report SET removed_at=?, removed_by=?, removed_reason=? WHERE id=?",
                                (_now(), by, why, report_id))
                kind = "soft"
            self._log_register(object_id, rep["label"], "lab report removed",
                               (f"{len(current)} decided line(s) kept" + (f", {withdrawn} approval(s) withdrawn"
                                if kind == "soft" and not practice else "") if kind == "soft" else "no decisions; lines deleted")
                               + self._because(why), by)
        return kind

    def set_certificate(self, report_id: int, idx: int, certificate: str, by: str) -> None:
        """The inspector types the certificate number of a lab line that has none (read from the certificate
        itself). Only an EMPTY number is filled: what the lab wrote is never overwritten. Logged."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        cert = (certificate or "").strip()
        if not cert:
            raise ValueError("enter the certificate number")
        row = self.db.execute("SELECT r.*, l.object_id FROM lab_row r JOIN lab_report l ON l.id = r.report_id "
                              "WHERE r.report_id=? AND r.idx=?", (report_id, idx)).fetchone()
        if row is None:
            raise ValueError(f"no lab row {idx} in report {report_id}")
        if (row["certificate"] or "").strip():
            raise ValueError("this lab line already has a certificate number from the lab; it is not changed")
        with self.db:
            self.db.execute("UPDATE lab_row SET certificate=? WHERE id=?", (cert, row["id"]))
            self._log_register(row["object_id"], row["raw_id"] or f"line {idx + 1}", "lab certificate added",
                               f"report {report_id}, line {idx + 1}: {cert} (typed by the inspector)", by)

    def confirm_check(self, object_id: int, key: str, text: str, by: str) -> None:
        """The inspector checked a link-check warning (e.g. MM-12 and HM-12 are really two samples). Logged."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        with self.db:
            self._log_register(object_id, key, "check confirmed", text, by)

    def confirmed_checks(self, object_id: int) -> set:
        return {r["code"] for r in self.db.execute(
            "SELECT code FROM register_log WHERE object_id=? AND action='check confirmed'", (object_id,))}

    def create_source(self, object_id: int, source_no: str, substance_group: Optional[str], by: str) -> None:
        """A new, empty source (bronblad). Its number is new in this project; logged."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        no = (source_no or "").strip()
        if not no:
            raise ValueError("a source needs a number")
        if no in self.sources(object_id):
            raise ValueError(f"source {no} already exists in this project")
        with self.db:
            self.db.execute("INSERT INTO source(object_id,source_no,substance_group,updated_by,updated_at) VALUES (?,?,?,?,?)",
                            (object_id, no, substance_group, by.strip(), _now()))
            self._log_register(object_id, no, "source added", f"new source ({substance_group or 'no group'})", by)

    def update_source(self, object_id: int, source_no: str, changes: Dict[str, str], by: str) -> None:
        """Change the details of a source (bronblad). Logged old -> new; the source number never changes."""
        if not (by or "").strip():
            raise ValueError("a named inspector is required")
        bad = set(changes) - set(SOURCE_FIELDS)
        if bad:
            raise ValueError("these fields cannot be changed: " + ", ".join(sorted(bad)))
        row = self.db.execute("SELECT * FROM source WHERE object_id=? AND source_no=?", (object_id, source_no)).fetchone()
        if row is None:
            raise ValueError(f"unknown source {source_no!r}")
        new = {k: (v or "").strip() or None for k, v in changes.items()}
        if new.get("assessment") and new["assessment"] not in ASSESSMENTS:
            raise ValueError("assessment must be one of: " + ", ".join(ASSESSMENTS))
        diffs = [f"{k}: {row[k] or '–'} -> {v or '–'}" for k, v in new.items() if (row[k] or None) != v]
        if not diffs:
            return
        with self.db:
            self.db.execute("UPDATE source SET " + ", ".join(f"{k}=?" for k in new) + ", updated_by=?, updated_at=? "
                            "WHERE object_id=? AND source_no=?", [*new.values(), by.strip(), _now(), object_id, source_no])
            self._log_register(object_id, source_no, "source changed", "; ".join(diffs), by)

    def _has_links(self, object_id: int, code: str) -> bool:
        q = """SELECT 1 FROM decision d JOIN lab_row r ON r.id = d.lab_row_id JOIN lab_report l ON l.id = r.report_id
               WHERE l.object_id=? AND l.removed_at IS NULL AND d.sample_code=? AND d.state IN ('approved','corrected')
               LIMIT 1"""
        return self.db.execute(q, (object_id, code)).fetchone() is not None

    def _log_register(self, object_id: int, code: str, action: str, detail: str, by: str) -> None:
        self.db.execute("INSERT INTO register_log(object_id,code,action,detail,changed_by,changed_at) "
                        "VALUES (?,?,?,?,?,?)", (object_id, code, action, detail, by.strip(), _now()))

    def register_log(self, object_id: int) -> List[sqlite3.Row]:
        return self.db.execute("SELECT * FROM register_log WHERE object_id=? ORDER BY id", (object_id,)).fetchall()

    def register_changed_at(self, object_id: int) -> Optional[str]:
        skip = " ".join("AND action NOT LIKE ?" for _ in SOURCE_PHOTO_ACTIONS)
        r = self.db.execute(f"SELECT MAX(changed_at) m FROM register_log WHERE object_id=? AND code<>? {skip}",
                            (object_id, PROJECT_LOG_CODE, *[a + "%" for a in SOURCE_PHOTO_ACTIONS])).fetchone()
        return r["m"]

    def sampled(self, object_id: int) -> List[Sample]:
        """The register a lab result may link to: samples that were really taken."""
        return [s for s in self.register(object_id) if s.status != NOT_SAMPLED]

    def limitations(self, object_id: int) -> List[Sample]:
        """Places that could not be sampled: survey limitations, treated as potentially hazardous."""
        return [s for s in self.register(object_id) if s.status == NOT_SAMPLED]

    # ---------- lab reports ----------
    def ingest_report(self, object_id: int, label: str, text: str, evidence: Optional[Dict[str, str]] = None) -> int:
        """Store the report text, run the linker, store every proposal with its reason.

        evidence: where the text came from (source_file, source_sha256, read_method,
        linker_version), kept with the report so every proposal can be traced back.
        """
        ev = evidence or {}
        obj = self.object(object_id)
        run = link(obj["project"], self.sampled(object_id), text)
        with self.db:
            cur = self.db.execute(
                "INSERT INTO lab_report(object_id,label,report_ref,lab,header_project,raw_text,ingested_at,"
                "source_file,source_sha256,read_method,linker_version) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (object_id, label, run.head.get("report"), run.head.get("lab"),
                 run.head.get("project"), text, _now(), ev.get("source_file"), ev.get("source_sha256"),
                 ev.get("read_method"), ev.get("linker_version")))
            rid = cur.lastrowid
            for p in run.proposals:
                self.db.execute(
                    "INSERT INTO lab_row(report_id,idx,raw_line,raw_id,description,result,certificate,"
                    "method,quantity,remarks,proposed_code,confidence,reason,flags) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (rid, p.index, p.row.raw, p.row.raw_id, p.row.desc, p.row.result,
                     p.row.extra.get("certificate"), p.row.extra.get("method"),
                     p.row.extra.get("quantity"), p.row.extra.get("remarks"),
                     p.sample_id, p.confidence, p.reason, ",".join(p.flags)))
        return rid

    def relink(self, report_id: int) -> None:
        """Run the linker again on a stored report, for example after the field registration changed.

        Only the proposals are refreshed. Inspector decisions stay as they are (append-only).
        """
        rep = self.db.execute("SELECT * FROM lab_report WHERE id=?", (report_id,)).fetchone()
        obj = self.object(rep["object_id"])
        run = link(obj["project"], self.sampled(rep["object_id"]), rep["raw_text"])
        with self.db:
            for p in run.proposals:
                self.db.execute("UPDATE lab_row SET proposed_code=?, confidence=?, reason=?, flags=? "
                                "WHERE report_id=? AND idx=?",
                                (p.sample_id, p.confidence, p.reason, ",".join(p.flags), report_id, p.index))

    def save_ai(self, report_id: int, lines: List[dict], prompt_version: Optional[str]) -> None:
        """Save the agent's proposal per lab line (rules first, AI second), so a restart shows it again
        without a new AI call. lines: {idx, sample, confidence, reason, source, sent}."""
        with self.db:
            self.db.executemany(
                "UPDATE lab_row SET ai_code=?, ai_confidence=?, ai_reason=?, ai_source=?, ai_prompt_version=?, ai_sent=? "
                "WHERE report_id=? AND idx=?",
                [(x["sample"], x["confidence"], x["reason"], x["source"], prompt_version, int(bool(x["sent"])),
                  report_id, x["idx"]) for x in lines])

    def saved_ai(self, report_id: int) -> Optional[List[sqlite3.Row]]:
        """The saved proposals, or None when this report was read before they were saved (read it again)."""
        rows = self.rows(report_id)
        return rows if rows and all(r["ai_source"] is not None for r in rows) else None

    def set_prompt_version(self, report_id: int, version: Optional[str]) -> None:
        """Record which prompt the AI step used for this report (None when the AI was not asked)."""
        with self.db:
            self.db.execute("UPDATE lab_report SET prompt_version=? WHERE id=?", (version, report_id))

    def header_flags(self, report_id: int) -> List[str]:
        rep = self.db.execute("SELECT * FROM lab_report WHERE id=?", (report_id,)).fetchone()
        obj = self.object(rep["object_id"])
        run = link(obj["project"], self.sampled(rep["object_id"]), rep["raw_text"])
        return run.header_flags

    def rows(self, report_id: int) -> List[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM lab_row WHERE report_id=? ORDER BY idx", (report_id,)).fetchall()

    # ---------- decisions ----------
    def decide(self, report_id: int, idx: int, state: str, by: str,
               sample_code: Optional[str] = None, note: str = "") -> None:
        """Record an inspector decision. Never overwrites: a new decision supersedes the old one."""
        if state not in STATES:
            raise ValueError(f"state must be one of {STATES}")
        if not by or not by.strip():
            raise ValueError("a named inspector is required")
        row = self.db.execute("SELECT * FROM lab_row WHERE report_id=? AND idx=?",
                              (report_id, idx)).fetchone()
        if row is None:
            raise ValueError(f"no lab row {idx} in report {report_id}")
        rep = self.db.execute("SELECT object_id FROM lab_report WHERE id=?", (report_id,)).fetchone()
        codes = {s.id for s in self.sampled(rep["object_id"])}
        if state == "approved":
            if row["proposed_code"] is None:
                raise ValueError("nothing was proposed for this row, so it cannot be approved; "
                                 "use 'corrected' to link it by hand or 'rejected'")
            sample_code = row["proposed_code"]
        elif state == "corrected":
            if sample_code not in codes:
                raise ValueError(f"unknown sample {sample_code!r}, or a place that was not sampled")
        else:
            sample_code = None
        with self.db:
            self.db.execute(
                "INSERT INTO decision(lab_row_id,state,sample_code,decided_by,decided_at,note) "
                "VALUES (?,?,?,?,?,?)", (row["id"], state, sample_code, by.strip(), _now(), note))

    def current_decisions(self, report_id: int) -> Dict[int, sqlite3.Row]:
        q = """SELECT d.*, r.idx FROM decision d JOIN lab_row r ON r.id = d.lab_row_id
               WHERE r.report_id=? ORDER BY d.id"""
        out: Dict[int, sqlite3.Row] = {}
        for d in self.db.execute(q, (report_id,)):
            out[d["idx"]] = d          # later decisions replace earlier ones
        return out

    def audit_log(self, report_id: Optional[int] = None) -> List[sqlite3.Row]:
        q = """SELECT d.id, d.decided_at, d.decided_by, d.state, d.sample_code, d.note,
                      r.idx, r.raw_id, r.proposed_code, r.report_id
               FROM decision d JOIN lab_row r ON r.id = d.lab_row_id"""
        if report_id is None:
            return self.db.execute(q + " ORDER BY d.id").fetchall()
        return self.db.execute(q + " WHERE r.report_id=? ORDER BY d.id", (report_id,)).fetchall()

    # ---------- draft report ----------
    def draft_report(self, report_id: int) -> dict:
        rep = self.db.execute("SELECT * FROM lab_report WHERE id=?", (report_id,)).fetchone()
        obj = self.object(rep["object_id"])
        reg = {s.id: s for s in self.register(rep["object_id"])}
        dec = self.current_decisions(report_id)
        linked, open_items = [], []
        linked_codes = set()
        for r in self.rows(report_id):
            d = dec.get(r["idx"])
            if d is not None and d["state"] in ("approved", "corrected"):
                s = reg[d["sample_code"]]
                linked_codes.add(s.id)
                linked.append({"location": s.location, "sample": s.id, "source": s.source,
                               "material": f"{s.material}, {s.notes}", "result": r["result"],
                               "linked_by": d["decided_by"], "via": d["state"]})
            elif d is None:
                open_items.append(f"Lab row {r['idx'] + 1} ({r['raw_id'] or 'no ID'}): not yet reviewed")
            else:
                open_items.append(f"Lab row {r['idx'] + 1} ({r['raw_id'] or 'no ID'}): inspector decided no link")
        for code, s in reg.items():
            if code not in linked_codes and s.status != NOT_SAMPLED:
                open_items.append(f"Sample {code} ({s.location}) has no linked result")
        open_items += self.header_flags(report_id)
        linked.sort(key=lambda x: x["location"])
        return {"object": obj["name"], "site": obj["site"], "project": obj["project"],
                "report": rep["report_ref"], "status": "DRAFT" if open_items else "COMPLETE",
                "linked": linked, "open_items": open_items}

    # ---------- sign-off ----------
    def sign(self, report_id: int, by: str, open_items: List[str]) -> None:
        """Sign the report sections. Every lab row needs a decision first; open items are recorded."""
        if not by or not by.strip():
            raise ValueError("a named inspector is required")
        undecided = len(self.rows(report_id)) - len(self.current_decisions(report_id))
        if undecided:
            raise ValueError(f"{undecided} lab line(s) still need a decision before signing")
        with self.db:
            self.db.execute("INSERT INTO signoff(report_id,signed_by,signed_at,open_items) VALUES (?,?,?,?)",
                            (report_id, by.strip(), _now(), json.dumps(open_items)))

    def signoff(self, report_id: int) -> Optional[dict]:
        """The latest signature for a report, or None."""
        r = self.db.execute("SELECT * FROM signoff WHERE report_id=? ORDER BY id DESC LIMIT 1",
                            (report_id,)).fetchone()
        return None if r is None else {"by": r["signed_by"], "at": r["signed_at"],
                                       "open_items": json.loads(r["open_items"])}

    # ---------- asset file ----------
    def save_asset_version(self, object_id: int, report_id: int, by: str) -> int:
        dec = self.current_decisions(report_id)
        links = {i: d for i, d in dec.items() if d["state"] in ("approved", "corrected")}
        if not links:
            raise ValueError("no approved links to save")
        prev = self.asset(object_id)["samples"]
        with self.db:
            ver = (self.db.execute("SELECT COALESCE(MAX(version),0) m FROM asset_version WHERE object_id=?",
                                   (object_id,)).fetchone()["m"]) + 1
            cur = self.db.execute(
                "INSERT INTO asset_version(object_id,version,created_at,created_by,summary) VALUES (?,?,?,?,?)",
                (object_id, ver, _now(), by, f"{len(links)} link(s) saved from report {report_id}"))
            vid = cur.lastrowid
            for idx, d in sorted(links.items()):
                r = self.db.execute("SELECT * FROM lab_row WHERE report_id=? AND idx=?",
                                    (report_id, idx)).fetchone()
                old = prev.get(d["sample_code"], {}).get("history", [])
                changed = 1 if old and old[-1]["result"] != r["result"] else 0
                self.db.execute(
                    "INSERT INTO asset_entry(version_id,sample_code,lab_row_id,result,approved_by,"
                    "approved_at,via,changed) VALUES (?,?,?,?,?,?,?,?)",
                    (vid, d["sample_code"], r["id"], r["result"], d["decided_by"], d["decided_at"],
                     d["state"], changed))
        return ver

    def asset(self, object_id: int) -> dict:
        obj = self.object(object_id)
        reg = {s.id: s for s in self.register(object_id)}
        q = """SELECT e.*, v.version FROM asset_entry e JOIN asset_version v ON v.id = e.version_id
               WHERE v.object_id=? ORDER BY v.version, e.id"""
        samples: Dict[str, dict] = {}
        for e in self.db.execute(q, (object_id,)):
            s = reg[e["sample_code"]]
            samples.setdefault(e["sample_code"], {"source": s.source, "location": s.location,
                                                  "history": []})["history"].append(
                {"version": e["version"], "result": e["result"], "approved_by": e["approved_by"],
                 "approved_at": e["approved_at"], "via": e["via"], "changed": bool(e["changed"])})
        latest = self.db.execute("SELECT COALESCE(MAX(version),0) m FROM asset_version WHERE object_id=?",
                                 (object_id,)).fetchone()["m"]
        return {"object": obj["name"], "site": obj["site"], "version": latest, "samples": samples}
