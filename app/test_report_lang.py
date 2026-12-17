"""The report in two languages, and the rule that a source is never lost without a word (fictional demo data).

Two kinds of tests:
- with the small fixture template (always run);
- with RVL's real English and Dutch templates in templates/ (git-ignored, Rolf's property): skipped when absent.
"""
import html
import io
import os
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from app import export_odt, export_sources as es, report_lang as L
from app.export_odt import ExportError
from app.server import Service
from app.test_export import make_template

BY = "Inspector Test"
ROOT = Path(__file__).resolve().parents[1]
REAL = {"en": ROOT / "templates" / "ihm-en.odt", "nl": ROOT / "templates" / "ihm-nl.odt"}
HAVE_REAL = all(p.is_file() for p in REAL.values())


def renamed(src: Path, old: str, new: str) -> Path:
    """A copy of a template with one piece of text changed in content.xml (as if someone renamed a heading)."""
    dst = Path(tempfile.mkdtemp()) / "renamed.odt"
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for i in zin.infolist():
            data = zin.read(i.filename)
            if i.filename == "content.xml":
                text = data.decode()
                assert old in text, f"{old!r} not in {src.name}"
                data = text.replace(old, new).encode()
            zout.writestr(i, data)
    return dst


def content(data: bytes, part: str = "content.xml") -> str:
    return zipfile.ZipFile(io.BytesIO(data)).read(part).decode()


class Demo(unittest.TestCase):
    """The demo ship with every line decided, exported through the app (so the full Source Record layout is used)."""

    def setUp(self):
        self.s = Service(":memory:", data_dir=tempfile.mkdtemp())
        self.oid = self.s.demo_object
        self.rid = self.s.view(None, self.oid)["report"]["id"]
        for x in self.s.view(self.rid, self.oid)["report"]["rows"]:
            self.s.decide(self.rid, x["idx"], "approve" if x["proposal"]["sample"] else "reject", BY, None, "")
        self.model = self.s.source_model(self.oid)
        self.want = {s["display_no"]: 1 for s in es.shown(self.model, export_odt.report_options())}

    def export(self, template: Path, lang: str):
        with mock.patch.dict(os.environ, {"JAMES_IHM_TEMPLATE_EN": str(template), "JAMES_IHM_TEMPLATE_NL": str(template)}):
            return self.s.export(self.rid, lang)


class WithFixtureTemplate(Demo):
    def setUp(self):
        super().setUp()
        self.tpl = Path(tempfile.mkdtemp()) / "t.odt"
        make_template(self.tpl)

    def test_every_shown_source_has_exactly_one_record(self):
        data, name = self.export(self.tpl, "en")
        self.assertTrue(name.endswith("_EN.odt"))
        self.assertGreaterEqual(len(self.want), 5)
        self.assertEqual(es.count_records(content(data), "en"), self.want)

    def test_a_renamed_heading_stops_the_export_and_names_the_source(self):
        # Source 07 (cold room insulation foam) belongs in 2.3.3; the heading loses its number.
        bad = renamed(self.tpl, '<text:h text:outline-level="3">2.3.3</text:h>',
                      '<text:h text:outline-level="3">Ozone</text:h>')
        with self.assertRaises(ExportError) as e:
            self.export(bad, "en")
        self.assertIn("Source 07", str(e.exception))
        self.assertIn("2.3.3", str(e.exception))
        self.assertIn("Nothing was exported", str(e.exception))

    def test_a_missing_table_15_stops_the_export(self):
        bad = renamed(self.tpl, "A-1 Asbestos", "Asbestos")
        with self.assertRaises(ExportError):
            self.export(bad, "en")


class CheckRecords(unittest.TestCase):
    """The last check before the file is made, on a hand-made report text."""

    def setUp(self):
        s = Service(":memory:", data_dir=tempfile.mkdtemp())
        self.model = s.source_model(s.demo_object)
        self.opts = export_odt.report_options()
        self.nos = sorted(x["display_no"] for x in es.shown(self.model, self.opts))

    def xml(self, nos, word="Source"):
        return "".join(f'<text:h text:style-name="JamesSourceH4" text:outline-level="4">{word} {n} – Something</text:h>'
                       for n in nos)

    def test_all_present_once_passes(self):
        es.check_records(self.xml(self.nos), self.model, self.opts, "en")
        es.check_records(self.xml(self.nos, "Bron"), self.model, self.opts, "nl")

    def test_a_missing_source_is_named(self):
        with self.assertRaises(ExportError) as e:
            es.check_records(self.xml(self.nos[1:]), self.model, self.opts, "en")
        self.assertIn(f"Source {self.nos[0]}", str(e.exception))
        self.assertIn("is missing", str(e.exception))

    def test_a_source_twice_is_named(self):
        with self.assertRaises(ExportError) as e:
            es.check_records(self.xml(self.nos + self.nos[:1]), self.model, self.opts, "en")
        self.assertIn(f"Source {self.nos[0]} appears 2 times", str(e.exception))

    def test_a_source_that_should_not_be_there_is_named(self):
        with self.assertRaises(ExportError) as e:
            es.check_records(self.xml(self.nos + ["99"]), self.model, self.opts, "en")
        self.assertIn("Source 99 is in the report but should not be", str(e.exception))

    def test_dutch_headings_are_counted_in_a_dutch_report_only(self):
        with self.assertRaises(ExportError):                  # 'Bron 01' is not 'Source 01'
            es.check_records(self.xml(self.nos, "Bron"), self.model, self.opts, "en")


class LanguageChoice(unittest.TestCase):
    def test_language_names(self):
        self.assertEqual([L.norm(x) for x in ("nl", "NL", "dutch", "Nederlands", "en", "", None, "fr")],
                         ["nl", "nl", "nl", "nl", "en", "en", "en", "en"])

    def test_each_language_has_its_own_template_setting(self):
        with mock.patch.dict(os.environ, {"JAMES_IHM_TEMPLATE_EN": "/x/en.odt", "JAMES_IHM_TEMPLATE_NL": "/x/nl.odt"}):
            self.assertEqual(export_odt.template_path("en"), Path("/x/en.odt"))
            self.assertEqual(export_odt.template_path("nl"), Path("/x/nl.odt"))

    def test_a_missing_dutch_template_says_which_setting_to_use(self):
        s = Service(":memory:", data_dir=tempfile.mkdtemp())
        rid = s.view(None, s.demo_object)["report"]["id"]
        with mock.patch.dict(os.environ, {"JAMES_IHM_TEMPLATE_NL": "/nowhere/ihm-nl.odt"}):
            with self.assertRaises(FileNotFoundError) as e:
                s.export(rid, "nl")
        self.assertIn("JAMES_IHM_TEMPLATE_NL", str(e.exception))

    def test_james_defaults_are_translated_but_typed_text_stays(self):
        self.assertEqual(L.value("EU Annex I – Asbestos", "nl"), "EU Bijlage I – Asbest")
        self.assertEqual(L.value("EU Annex I – Asbestos", "en"), "EU Annex I – Asbestos")
        self.assertEqual(L.value("Behind the galley stove, left side", "nl"), "Behind the galley stove, left side")


def paragraphs(xml: str):
    """The text of every paragraph, heading and table cell, the table of contents left out."""
    xml = re.sub(r"<text:table-of-content\b.*?</text:table-of-content>", "", xml, flags=re.S)
    for m in re.finditer(r"<text:([ph])\b[^>]*>.*?</text:\1>|<table:table-cell\b.*?</table:table-cell>", xml, re.S):
        yield html.unescape(re.sub(r"<[^>]+>", "", m.group(0))).strip()


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from strings(v)


@unittest.skipUnless(HAVE_REAL, "RVL's templates are not in templates/ (they are kept out of git)")
class WithRvlTemplates(Demo):
    def test_both_languages_show_every_source_once(self):
        for lang in ("en", "nl"):
            with self.subTest(lang=lang):
                data, name = self.export(REAL[lang], lang)
                self.assertTrue(name.endswith(f"_{lang.upper()}.odt"))
                self.assertEqual(es.count_records(content(data), lang), self.want)

    def test_no_placeholder_is_left_in_either_language(self):
        for lang in ("en", "nl"):
            with self.subTest(lang=lang):
                data, _ = self.export(REAL[lang], lang)
                for part in ("content.xml", "styles.xml"):
                    self.assertEqual(re.findall(r"&lt;\w+&gt;", content(data, part)), [], part)

    def test_a_renamed_heading_stops_the_export_in_both_languages(self):
        for lang in ("en", "nl"):
            with self.subTest(lang=lang):
                with self.assertRaises(ExportError) as e:
                    self.export(renamed(REAL[lang], "2.3.3", "2.3.X"), lang)
                self.assertIn("Source 07", str(e.exception))
                self.assertIn("2.3.3", str(e.exception))

    def test_dutch_report_has_no_english_that_james_wrote(self):
        """Rolf's own English in his Dutch template stays (we do not change his template), and so does what the
        inspector or the lab typed. Everything else James writes must be Dutch."""
        data, _ = self.export(REAL["nl"], "nl")
        template = set(paragraphs(zipfile.ZipFile(REAL["nl"]).read("content.xml").decode()))
        typed = sorted({v.strip() for v in strings(self.model) if len(v.strip()) > 6 and v.strip() not in L.NL}
                       | {v.split(" (")[0].strip() for v in strings(self.model) if " (" in v},
                       key=len, reverse=True)
        english = sorted({k for k, v in L.NL.items() if k != v and len(k) > 3}, key=len, reverse=True)
        patterns = [re.compile(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])") for w in english]
        patterns += [re.compile(p) for p in (r"\bSource \d", r"This concerns", r"Photographic Record", r"Source Record")]
        found = set()
        for p in paragraphs(content(data)):
            if not p or p in template:
                continue
            for t in typed:
                p = p.replace(t, " ")
            found |= {f"{r.pattern} in {p[:80]!r}" for r in patterns if r.search(p)}
        self.assertEqual(sorted(found), [])


if __name__ == "__main__":
    unittest.main()
