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


class NoMatchIsRed(unittest.TestCase):
    """No match is red, Needs check stays amber, so the two can be told apart at a glance (16 Dec 2026)."""

    def css(self, selector: str) -> str:
        m = re.search(re.escape(selector) + r" \{([^}]*)\}", PAGE)
        assert m, selector
        return m.group(1)

    def test_no_match_label_and_card_are_red(self):
        self.assertIn("var(--bad)", self.css(".stat.no_match"))
        self.assertIn("var(--bad-soft)", self.css(".stat.no_match"))
        self.assertIn("var(--bad)", self.css(".stat-text.no_match"))
        self.assertIn("var(--bad)", self.css('.prop[data-status="no_match"]'))

    def test_needs_check_stays_amber_and_the_words_stay(self):
        self.assertIn("var(--warn)", self.css(".stat.needs_check"))
        self.assertNotIn(".stat.no_match { color: var(--warn)", PAGE)
        self.assertIn('no_match: "No match"', PAGE)
        self.assertIn('data-status="${x.status}"', js_function("prop"))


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


def fictional_view():
    """Three lab lines: one plain, one in older notation whose AI step failed, one with an unknown code."""
    from app.server import Service
    s = Service(":memory:")
    oid = s.new_project({"name": "MV Test (fictitious)", "project": "26-T", "loc_port": "Testport", "kind": "Ship"})
    for code, material, location in (("MM-1", "Exhaust insulation", "Engine room"), ("MM-2", "Floor tile", "Mess room")):
        s.add_sample({"code": code, "source": "B1", "location": location, "material": material}, "T", oid)
    rid = s.ingest("Demo lab (fictitious)", "Certificate: DEMO-0001\n---\nMM-1 | Exhaust insulation, engine room | Chrysotile 10%\n"
                   "M-02 | Floor tile mess room | Asbestos not detected\nZM-7 | Window seal | Not detected", object_id=oid)
    return s.view(rid, oid)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TechnicalTextOnlyInDebugMode(unittest.TestCase):
    """Inspectors see one sentence per line; the team sees the linker and AI details inside Details, in debug mode."""
    TECHNICAL = ["AI call failed", "NoRecordedAnswer", "rules (AI not used)", "Description agrees", "(100%)", "dda9ac4b"]

    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.view = fictional_view()
        cls.dir = tempfile.TemporaryDirectory()
        cls.file = Path(cls.dir.name) / "view.json"
        cls.file.write_text(json.dumps(cls.view), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def cards(self, debug):
        out = subprocess.run(["node", str(Path(__file__).parent / "render_cards.js"), str(self.file), debug],
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)

    def test_the_data_really_contains_an_ai_failure(self):
        self.assertIn("NoRecordedAnswer", json.dumps(self.view))

    def test_debug_off_shows_no_technical_text(self):
        for card in self.cards("off"):
            for word in self.TECHNICAL:
                self.assertNotIn(word, card)
        self.assertIn("The lab wrote M-02 (older notation).", self.cards("off")[1])

    def test_debug_on_shows_it_inside_details_only(self):
        html = Path(self.dir.name) / "cards.html"
        subprocess.run(["node", str(Path(__file__).parent / "render_cards.js"), str(self.file), "on", "light", str(html)],
                       check=True)
        cards = html.read_text(encoding="utf-8").split('<article class="prop"')[1:]
        card = cards[1]                                      # the line whose AI step failed
        details = card.index('<details class="line-details"')
        for word in ("NoRecordedAnswer", "rules (AI not used)", "Description agrees"):
            self.assertIn(word, card)
            self.assertGreater(card.index(word), details, word)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ThemeIsRemembered(unittest.TestCase):
    """The theme and debug switches are kept in the browser (localStorage) and read back after a reload."""

    def test_a_reload_reads_back_what_was_chosen(self):
        write = re.search(r"function writePref\(.*\n", PAGE).group(0)        # a one-line function
        script = js_function("readPref") + write + """
            const store = { d: {}, getItem(k) { return k in this.d ? this.d[k] : null; }, setItem(k, v) { this.d[k] = String(v); } };
            const out = [readPref(store, "james-theme", ["light", "dark"], "light")];     // first visit: light
            writePref(store, "james-theme", "dark");
            out.push(readPref(store, "james-theme", ["light", "dark"], "light"));          // after a reload: dark
            store.setItem("james-theme", "purple");
            out.push(readPref(store, "james-theme", ["light", "dark"], "light"));          // nonsense stored: light
            out.push(readPref({ getItem() { throw new Error("blocked"); } }, "james-debug", ["on", "off"], "off"));
            console.log(JSON.stringify(out));"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), ["light", "dark", "light", "off"])

    def test_the_page_uses_the_stored_theme_and_debug_is_off_by_default(self):
        self.assertIn('readPref(PREFS, "james-theme", ["light", "dark"], "light")', PAGE)
        self.assertIn('readPref(PREFS, "james-debug", ["on", "off"], "off")', PAGE)
        self.assertIn("document.documentElement.dataset.theme = theme", PAGE)


def tokens(theme: str) -> dict:
    """The colour variables of one theme: light is :root, dark adds its own on top."""
    light = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", re.search(r":root \{(.*?)\n  \}", PAGE, re.S).group(1)))
    if theme == "light":
        return light
    dark = re.search(r':root\[data-theme="dark"\] \{(.*?)\n  \}', PAGE, re.S).group(1)
    return {**light, **dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", dark))}


def contrast(a: str, b: str) -> float:
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class TopBarAndRemove(unittest.TestCase):
    """14 Dec 2026: a sun/moon button next to Settings, a calm Settings panel, and clear Remove buttons."""

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_the_button_shows_where_a_click_takes_you(self):
        script = js_function("nextTheme") + js_function("themeButton") + """
            console.log(JSON.stringify([nextTheme("light"), nextTheme("dark"), themeButton("light"), themeButton("dark")]));"""
        nxt_l, nxt_d, light, dark = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True,
                                                                check=True).stdout)
        self.assertEqual((nxt_l, nxt_d), ("dark", "light"))
        self.assertIn('aria-label="Switch to dark theme"', light)     # light theme: a moon (no circle)
        self.assertNotIn("<circle", light)
        self.assertIn('aria-label="Switch to light theme"', dark)     # dark theme: a sun (a circle with rays)
        self.assertIn("<circle", dark)
        for b in (light, dark):
            self.assertIn('id="theme-toggle"', b)
            self.assertIn('type="button"', b)

    def test_the_button_sits_next_to_settings_and_the_panel_has_no_theme_list(self):
        top = PAGE[PAGE.index('<div class="topbar-user">'):]
        self.assertLess(top.index("${themeButton(theme)}"), top.index('<details class="settings">'))
        self.assertNotIn('id="set-theme"', PAGE)
        self.assertIn('role="switch" class="switch" id="set-debug"', PAGE)
        self.assertIn('writePref(PREFS, "james-theme", theme)', js_function("wireTheme"))

    def test_every_remove_button_looks_the_same_and_only_the_dialog_is_solid_red(self):
        buttons = re.findall(r'<button class="([^"]*)" data-remove="(\w+)"', PAGE)
        self.assertEqual(sorted(k for _, k in buttons), ["document", "lab_report", "photo", "sample", "source"])
        self.assertEqual({c for c, _ in buttons}, {"remove"})
        self.assertIn('<button class="danger-solid" id="remove-ok">', PAGE)
        self.assertIn('<button class="danger-solid" id="delete-ok" disabled>', PAGE)

    def test_the_new_colours_are_readable_in_both_themes(self):
        for theme in ("light", "dark"):
            t = tokens(theme)
            with self.subTest(theme=theme):
                self.assertGreaterEqual(contrast(t["bad"], t["surface"]), 4.5)        # Remove… text
                self.assertGreaterEqual(contrast(t["bad"], t["bad-soft"]), 4.5)       # Remove… on hover
                self.assertGreaterEqual(contrast(t["on-bad"], t["bad"]), 4.5)         # the solid red button
                self.assertGreaterEqual(contrast(t["on-bad"], t["bad-hover"]), 4.5)
                self.assertGreaterEqual(contrast(t["brand"], t["bg"]), 3)             # the focus ring
                self.assertGreaterEqual(contrast(t["brand"], t["surface"]), 3)
                self.assertGreaterEqual(contrast(t["text-2"], t["surface"]), 4.5)     # the sun / moon icon


@unittest.skipUnless(shutil.which("node"), "needs Node")
class LabTableFitsItsColumn(unittest.TestCase):
    """14 Dec 2026: the lab table on Lab results was cut off on a laptop. One shared certificate goes above the table."""

    def render(self, certs):
        esc = re.search(r"const esc = .*\n", PAGE).group(0)
        labels = re.search(r"const STATUS_LABEL = \{.*?\};\n", PAGE, re.S).group(0)
        rows = [{"raw_id": f"MM-{i + 1}", "description": "Exhaust insulation", "result": "Chrysotile 10-15%",
                 "certificate": c, "status": "to_review"} for i, c in enumerate(certs)]
        script = esc + labels + js_function("labTable") + f"console.log(labTable({json.dumps(rows)}));"
        return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout

    def test_one_shared_certificate_is_shown_once_above_four_columns(self):
        html = self.render(["DEMO-2026-FW01"] * 3)
        self.assertEqual(html.count("DEMO-2026-FW01"), 1)
        self.assertLess(html.index("Certificate: <b>DEMO-2026-FW01</b>"), html.index("<table"))
        self.assertEqual(re.findall(r"<th>(.*?)</th>", html), ["Lab code", "Description", "Result", "Status"])

    def test_different_certificates_sit_under_each_code(self):
        html = self.render(["C-1", "C-2"])
        self.assertNotIn("lab-cert", html)
        self.assertEqual(re.findall(r"<th>(.*?)</th>", html), ["Lab code", "Description", "Result", "Status"])
        self.assertIn('MM-1<span class="sub">C-1</span>', html)
        self.assertIn('MM-2<span class="sub">C-2</span>', html)

    def test_a_missing_certificate_is_said_out_loud(self):
        html = self.render(["C-1", ""])
        self.assertIn('MM-1<span class="sub">C-1</span>', html)
        self.assertIn('MM-2<span class="sub miss">Certificate missing</span>', html)

    def test_codes_and_status_never_break(self):
        html = self.render(["C-1", "C-2"])
        self.assertIn('<td class="code nowrap">MM-1<span class="sub">C-1</span></td>', html)
        self.assertIn('<td class="nowrap"><span class="stat-text to_review">To review</span></td>', html)


class SoftLightTheme(unittest.TestCase):
    """14 Dec 2026: the light theme had pure white cards on an almost white page; it hurt the eyes."""

    def test_no_surface_is_pure_white(self):
        t = tokens("light")
        for name in ("bg", "surface", "surface-2"):
            self.assertNotEqual(t[name].lower(), "#ffffff", name)
        self.assertGreaterEqual(contrast(t["surface"], t["bg"]), 1.1)          # the cards stand out from the page

    def test_every_text_colour_is_readable_on_every_background(self):
        for theme in ("light", "dark"):
            t = tokens(theme)
            for fg in ("text", "text-2", "text-3", "ok", "warn", "bad", "brand", "info"):
                for bg in ("bg", "surface", "surface-2"):
                    with self.subTest(theme=theme, fg=fg, bg=bg):
                        self.assertGreaterEqual(contrast(t[fg], t[bg]), 4.5)
            for fg, bg in (("ok", "ok-soft"), ("warn", "warn-soft"), ("bad", "bad-soft"), ("brand", "brand-soft")):
                with self.subTest(theme=theme, fg=fg, bg=bg):
                    self.assertGreaterEqual(contrast(t[fg], t[bg]), 4.5)


if __name__ == "__main__":
    unittest.main()
