"""Project details (was "Intake", 14 Dec 2026): proposals the inspector confirms, marks only where needed, the save
bar, the project menu and the Danger zone. Fictional data only. Page tests run the page's own code in Node."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from app.server import Service, intake_proposals, split_site

PAGE = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
BY = "Inspector Test"


def block(start: str, end: str) -> str:
    return PAGE[PAGE.index(start):PAGE.index(end)]


def func(name: str) -> str:
    m = re.search(r"(?:async )?function %s\(.*?\n}\n" % name, PAGE, re.S)
    assert m, name
    return m.group(0)


DATE_BITS = (re.search(r"const MONTHS = .*\n", PAGE).group(0) + re.search(r"const MONTH_WORDS = .*\n", PAGE).group(0)
             + func("showDate"))


def dates(expr: str):
    """Run the calendar helpers of the page in Node and return the value of one expression."""
    script = DATE_BITS + block("// Calendar fields (16 Dec 2026)", "let intakeSavedUntil") + f"console.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def render(state: dict, is_new=False) -> str:
    """intakePage() with a fictional project state."""
    script = (re.search(r"const esc = .*\n", PAGE).group(0) + "const localTime = (t) => t;\n" + func("pageHead") + DATE_BITS
              + block("// Project details (was", "// The Desk research tile")
              + re.search(r"const plural = .*\n", PAGE).group(0) + func("intakeStatus")
              + block("// A fold says what is inside", "function wireIntake(")
              + f"let S = {json.dumps(state)}; const route = {{ page: {json.dumps('new' if is_new else 'intake')} }};\n"
              + f"console.log(JSON.stringify(intakePage({json.dumps(is_new)})));")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def danger(preview: dict) -> str:
    script = (re.search(r"const plural = .*\n", PAGE).group(0) + func("dangerText")
              + f"console.log(JSON.stringify(dangerText({json.dumps(preview)})));")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def project(**info) -> dict:
    obj = {"project": "J-26-099", "name": "MV Example (fictitious)", "kind": "General cargo · NL", "ref": "", "site": "Shipyard, Rotterdam",
           "survey_date": "", "info": {"client": "Example Shipping B.V. (fictitious)", **info}}
    return {"object": obj, "register_log": [], "intake_proposals": intake_proposals(obj, obj["info"])}


class Proposals(unittest.TestCase):
    def test_flag_from_a_vessel_type_with_a_country_code(self):
        p = intake_proposals({"kind": "General cargo · NL"}, {})
        self.assertEqual(p[0]["fields"], {"flag": "NL", "kind": "General cargo"})

    def test_port_and_country_from_the_old_survey_location(self):
        self.assertEqual(split_site("Shipyard, Rotterdam"), {"loc_port": "Rotterdam", "loc_country": "Netherlands", "loc_yard": "Shipyard"})
        self.assertEqual(split_site("Quay 4, Ghent, Belgium"), {"loc_port": "Ghent", "loc_country": "Belgium", "loc_yard": "Quay 4"})
        self.assertEqual(split_site("Harlingen, NL"), {"loc_port": "Harlingen", "loc_country": "Netherlands"})

    def test_no_country_is_guessed_for_an_unknown_port(self):
        self.assertEqual(split_site("Somewhere, Bergen"), {"loc_port": "Bergen", "loc_yard": "Somewhere"})
        self.assertEqual(split_site(""), {})

    def test_only_for_empty_fields(self):
        self.assertEqual(intake_proposals({"kind": "General cargo · NL", "site": "Shipyard, Rotterdam"},
                                          {"flag": "PA", "loc_port": "Rotterdam"}), [])
        self.assertEqual(intake_proposals({"kind": "Tug", "site": ""}, {}), [])

    def test_showing_the_page_saves_nothing_and_saving_keeps_the_whole_old_location(self):
        s = Service(":memory:")                                    # the fictional demo: "General cargo · NL", "Shipyard, Rotterdam"
        oid = s.object_id
        before = (dict(s.store.object(oid)), s.store.project_info(oid), len(s.store.register_log(oid)))
        view = s.view(None, oid)
        self.assertEqual([p["id"] for p in view["intake_proposals"]], ["flag", "location"])
        for _ in range(2):
            s.view(None, oid)
        self.assertEqual((dict(s.store.object(oid)), s.store.project_info(oid), len(s.store.register_log(oid))), before)
        # the inspector presses Use on both and then Save: only then is anything stored
        fields = {k: v for p in view["intake_proposals"] for k, v in p["fields"].items()}
        s.update_project(fields, BY, object_id=oid)
        self.assertEqual(s.store.object(oid)["site"], "Shipyard, Rotterdam, Netherlands")   # "Shipyard" is not lost
        self.assertEqual(s.store.object(oid)["kind"], "General cargo")
        self.assertEqual(s.view(None, oid)["intake_proposals"], [])


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Form(unittest.TestCase):
    def test_marks_only_the_fields_that_are_not_in_the_report(self):
        html = render(project())
        self.assertNotIn('class="req">in the report', html)
        self.assertIn("unless marked ‘not in the report’", html)
        marked = re.findall(r'for="in-(\w+)">[^<]*<span class="not-rep">', html)
        self.assertEqual(sorted(marked), sorted(["contact", "reason", "scope", "planned_work", "survey_type", "yard", "operator", "loc_dates"]))

    def test_short_fields_share_a_row_and_addresses_get_a_full_row(self):
        html = render(project())
        for k in ("ref", "flag", "year_built"):
            self.assertIn(f'class="field w-s" for="in-{k}"', html)
        for k in ("client_address", "owner_address"):
            self.assertIn(f'class="field w-f" for="in-{k}"', html)
        self.assertIn("Technical responsible person", html)
        self.assertEqual(html.count('class="panel intake-form"'), 1)                # one wide form (Tasnim's choice)
        self.assertNotIn("intake-cols", PAGE)
        self.assertNotIn("max-width: 720px", PAGE)
        self.assertIn('$(".intake-wrap").addEventListener("input", showBar)', func("wireIntake"))   # a change in either column

    def test_missing_shows_under_the_empty_field_and_the_summary_links_to_it(self):
        html = render(project())
        self.assertIn('data-miss="client_address" >Missing', html)
        self.assertIn('data-miss="client" hidden>Missing', html)              # filled: no mark
        self.assertRegex(html, r'id="jump-missing"[^>]*>\d+ report fields missing</a>')
        wire = func("wireIntake")
        self.assertIn('first.closest("details"); if (fold) fold.open = true', wire)   # opens its fold

    def test_a_fold_says_what_is_inside_and_opens_with_a_missing_report_field(self):
        html = render(project())
        self.assertIn("<summary>More: contact person, reason for the survey, scope, planned work</summary>", html)
        self.assertNotIn('<details class="more" open>', html)                 # no report field is folded today
        self.assertIn("foldMissing", func("intakePage"))

    def test_proposals_are_grey_rows_with_use_and_replace_the_old_sentence(self):
        html = render(project())
        self.assertNotIn("Survey location now", html)
        self.assertIn('data-prop="flag"', html)
        self.assertIn("Flag <b>NL</b> · Vessel type <b>General cargo</b>", html)
        self.assertIn("Port <b>Rotterdam</b> · Country <b>Netherlands</b> · Yard / terminal <b>Shipyard</b>", html)
        self.assertIn('id="in-flag" value=""', html)                          # never filled in silently

    def test_use_fills_the_fields_and_sends_nothing(self):
        wire = func("wireIntake")
        use = wire[wire.index('[data-use]'):]
        use = use[:use.index("  });") + 5]
        self.assertIn("el.value = v", use)
        for call in ("post(", "api(", "fetch("):
            self.assertNotIn(call, use)

    def test_the_save_bar_appears_on_a_change_and_says_saved_afterwards(self):
        html = render(project())
        self.assertIn('id="savebar" hidden', html)
        self.assertIn('class="primary dark" id="in-save"', html)                # the dark primary style
        wire = func("wireIntake")
        self.assertIn("bar.hidden = !intakeDirty()", wire)
        self.assertIn("intakeSavedUntil = Date.now() + 3000", wire)
        self.assertIn(".savebar { position: sticky; bottom:", PAGE)
        self.assertIn(".savebar.saved button { display: none; }", PAGE)       # seen on a screenshot: buttons stayed

    def test_leaving_with_unsaved_changes_asks_first(self):
        self.assertIn('(route.page === "intake" && intakeDirty())', PAGE)            # closing the tab
        self.assertIn('intakeDirty()\n      && !confirm(', func("onRoute"))          # another page in James

    def test_a_new_project_has_no_save_bar_marks_or_danger_zone(self):
        html = render({"object": {}, "register_log": []}, is_new=True)
        for x in ("savebar", "danger-zone", "Missing", "Proposed"):
            self.assertNotIn(x, html)
        self.assertIn('id="in-create"', html)


@unittest.skipUnless(shutil.which("node"), "needs Node")
class DeleteProject(unittest.TestCase):
    def test_the_danger_zone_sentence_uses_the_preview_counts(self):
        pv = {"counts": {"samples": 8, "sources": 0, "photos": 12, "documents": 0, "lab reports": 2, "decisions": 30}, "signed": None}
        self.assertEqual(danger(pv), "Permanently deletes 8 samples, 12 photos, 2 lab reports and all decisions.")
        self.assertEqual(danger({"counts": {"samples": 1}}), "Permanently deletes 1 sample.")
        self.assertEqual(danger({"counts": {}}), "Permanently deletes the project.")

    def test_a_signed_report_is_named_in_the_danger_zone(self):
        text = danger({"counts": {"lab reports": 1, "decisions": 3}, "signed": "Lab A (fictitious)"})
        self.assertIn("signed report Lab A (fictitious)", text)

    def test_the_preview_says_which_report_is_signed(self):
        s = Service(":memory:")
        self.assertIsNone(s.project_delete_preview(s.object_id)["signed"])

    def test_the_danger_zone_is_on_the_page_and_the_menu_in_the_header(self):
        html = render(project())
        self.assertIn('<b>Delete project J-26-099</b>', html)
        self.assertIn('class="remove" data-delete-project>Delete project…', html)   # red text, outline: no red fill
        self.assertIn('<h2 class="danger-h">${WARN_ICON}Danger zone</h2>', func("intakePage"))   # red heading, outside the box
        self.assertIn('<p class="small danger-final">This can\'t be undone.</p>', html)        # its own line, bold
        self.assertIn(".danger-box { border-color: var(--bad); }", PAGE)                      # thin red border, no fill
        self.assertNotIn("danger-box { background", PAGE)
        top = func("topbar")
        self.assertIn('id="proj-menu"', top)
        self.assertIn('href("intake")}" data-menu-close>Project details</a>', top)
        self.assertIn('data-delete-project>Delete project…', top)
        self.assertIn('e.target.closest("[data-delete-project]")) { e.preventDefault(); openDelete(); }', PAGE)   # the same dialog

    def test_the_tab_is_called_project_details(self):
        self.assertIn('["intake", "Project details"]', PAGE)
        for old in ('["intake", "Intake"]', 'pageHead("Intake"', 'Save intake', 'Intake saved'):   # no visible "Intake" left
            self.assertNotIn(old, PAGE)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Calendars(unittest.TestCase):
    """Survey period and Survey date come from a calendar; the saved text keeps today's format."""

    def test_dates_become_the_same_text_as_before(self):
        for a, b, text in (("2026-12-01", "2026-12-02", "1–2 Dec 2026"), ("2026-11-28", "2026-12-02", "28 Nov – 2 Dec 2026"),
                           ("2026-12-30", "2027-01-02", "30 Dec 2026 – 2 Jan 2027"), ("2026-12-01", "", "1 Dec 2026"),
                           ("2026-12-01", "2026-12-01", "1 Dec 2026"), ("", "2026-12-03", "3 Dec 2026"), ("", "", "")):
            with self.subTest(a=a, b=b):
                self.assertEqual(dates(f"periodText({json.dumps(a)}, {json.dumps(b)})"), text)

    def test_saved_text_is_read_back_into_the_calendars(self):
        for text, pair in (("6–7 Oct 2026", ["2026-10-06", "2026-10-07"]), ("1–2 December 2026", ["2026-12-01", "2026-12-02"]),
                           ("28 Nov – 2 Dec 2026", ["2026-11-28", "2026-12-02"]), ("6-7 Oct 2026", ["2026-10-06", "2026-10-07"]),
                           ("30 Dec 2026 – 2 Jan 2027", ["2026-12-30", "2027-01-02"]), ("6 Oct 2026", ["2026-10-06", ""]),
                           ("2026-10-06", ["2026-10-06", ""]), ("", ["", ""])):
            with self.subTest(text=text):
                self.assertEqual(dates(f"periodDates({json.dumps(text)})"), pair)

    def test_text_that_is_not_a_date_is_not_guessed(self):
        for text in ("week 48", "31 Feb 2026", "7–6 Oct 2026", "early December"):
            with self.subTest(text=text):
                self.assertIsNone(dates(f"periodDates({json.dumps(text)})"))

    def test_the_page_shows_calendars_and_keeps_the_text_in_a_hidden_field(self):
        html = render(project(survey_period="6–7 Oct 2026"))
        self.assertIn('type="date" id="in-survey_period-from" value="2026-10-06"', html)
        self.assertIn('type="date" id="in-survey_period-to" value="2026-10-07"', html)
        self.assertIn('min="2026-10-06"', html)                                  # "to" cannot be before "from"
        self.assertRegex(html, r'<input id="in-survey_period" value="6–7 Oct 2026" hidden')
        self.assertIn('type="date" id="in-survey_date-day"', html)
        self.assertNotIn("date-old", html)

    def test_old_text_that_cannot_be_read_stays_and_is_shown(self):
        html = render(project(survey_period="week 48"))
        self.assertRegex(html, r'<input id="in-survey_period" value="week 48" hidden')
        self.assertIn("Saved as text: “week 48”. Pick dates to replace it.", html)

    def test_a_new_project_gets_the_calendars_too(self):
        html = render({"object": {}, "register_log": []}, is_new=True)
        self.assertIn('id="in-survey_period-from"', html)
        self.assertIn('id="in-survey_date-day"', html)

    def test_a_picked_date_fills_the_hidden_field_before_create_or_save(self):
        wire = func("wireIntake")
        self.assertLess(wire.index("data-date-for"), wire.index("if (isNew)"))    # the new-project page is wired too
        self.assertIn("periodText(from.value, to.value)", wire)
        self.assertIn('querySelector("input[type=date]")', wire)                 # "Missing" jumps to the first date
