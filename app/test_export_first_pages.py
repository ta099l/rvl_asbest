"""R3: what Rolf sees first. Cover page, footer, units, the Appendix C text and the vessel type.

Fictional data only; small XML pieces built here copy the structure of RVL's template.
"""
import unittest

from app.export_odt import add_appendix_c, display_units, fill_cover_page, fill_styles
from app.server import Service, split_vessel_type

COVER = ('<text:p text:style-name="P14">Inventory of Hazardous Materials</text:p>'
         '<text:p text:style-name="P15">Object<text:s/></text:p>'
         '<text:p text:style-name="P16">Interne autorisatie:</text:p>'
         '<text:p text:style-name="P58"><text:bookmark-start text:name="S2"/><text:bookmark-end text:name="S2"/>'
         '<text:soft-page-break/>Titelblad</text:p>'
         '<text:p text:style-name="P160"><text:span text:style-name="T161"><text:s/>On behalf of James:</text:span></text:p>'
         '<table:table><table:table-row><table:table-cell><text:p><text:span text:style-name="T174">Date:</text:span></text:p>'
         '</table:table-cell><table:table-cell table:style-name="C"><text:p text:style-name="P176"/></table:table-cell>'
         '</table:table-row></table:table>')

FOOTER = ('<style:footer><text:p text:style-name="P5"><text:span text:style-name="T6">Project nr. &lt;26&gt;</text:span>'
          '<text:span text:style-name="T7"><text:tab/>&lt;Vessel&gt;</text:span><text:span text:style-name="T8"><text:tab/>'
          '&lt;Type&gt;</text:span><text:span text:style-name="T9"><text:tab/></text:span><text:span text:style-name="T10">'
          '<text:page-number text:fixed="false">1</text:page-number></text:span></text:p></style:footer>')


class FirstPages(unittest.TestCase):
    def test_cover_shows_the_vessel_and_english_label(self):
        out = fill_cover_page(COVER, "MV Example (fictional)", "A. Reviewer (fictional)", "2026-11-20")
        self.assertIn(">MV Example (fictional)</text:p>", out)
        self.assertNotIn(">Object", out)
        self.assertIn(">Internal Authorization:<", out)
        self.assertNotIn("Interne autorisatie", out)
        self.assertNotIn("Titelblad", out)
        self.assertIn("<text:soft-page-break/>", out)            # the page break before it stays
        self.assertIn("On behalf of James: A. Reviewer (fictional)", out)
        self.assertIn(">2026-11-20</text:p>", out)

    def test_unsigned_report_leaves_the_date_empty(self):
        out = fill_cover_page(COVER, "MV Example", "", "")
        self.assertIn('<text:p text:style-name="P176"/>', out)
        self.assertIn("On behalf of James:</text:span>", out)

    def test_footer_has_separators_and_keeps_the_page_number(self):
        report = {"ihm": {"project": [("Project Number", "26-X-001"), ("Vessel Name", "MV Example"), ("Vessel Type", "Tanker")]}}
        out = fill_styles(FOOTER, report)
        self.assertIn(">Project nr. 26-X-001 | MV Example | Tanker</text:span>", out)
        self.assertIn("<text:page-number", out)
        self.assertNotIn("&lt;", out)

    def test_units_as_rolf_writes_them(self):
        self.assertEqual(display_units("40 m2"), "40 m²")
        self.assertEqual(display_units("3 m3"), "3 m³")
        self.assertEqual(display_units("420 l"), "420 L")
        self.assertEqual(display_units("l"), "L")
        self.assertEqual(display_units("12 pcs"), "12 pcs")
        self.assertEqual(display_units("CO2 m2x"), "CO2 m2x")      # words and codes are left alone

    def test_appendix_c_text_goes_under_appendix_c_not_an_empty_heading(self):
        xml = ('<text:h text:style-name="H" text:outline-level="2"/><text:p text:style-name="P">1.2 Hazardous Materials</text:p>'
               '<text:h text:style-name="H" text:outline-level="3">Appendix C. Desk research documentation</text:h>'
               '<text:p text:style-name="Body"/>')
        out = add_appendix_c(xml, [])
        import xml.etree.ElementTree as ET
        ET.fromstring('<r xmlns:text="t">' + out + "</r>")             # still well-formed
        self.assertLess(out.find("Appendix C"), out.find("No desk research documents recorded."))
        self.assertGreater(out.find("No desk research documents recorded."), out.find("</text:h>"))

    def test_flag_is_kept_out_of_vessel_type(self):
        self.assertEqual(split_vessel_type("General cargo · NL"), ("General cargo", "NL"))
        self.assertEqual(split_vessel_type("General cargo · NL", "MT"), ("General cargo", "MT"))
        self.assertEqual(split_vessel_type("Offshore support vessel"), ("Offshore support vessel", ""))

    def test_project_information_of_the_demo(self):
        s = Service()
        rid = s.load_demo("b1")
        project = dict(s.view(rid)["report"]["ihm"]["project"])
        self.assertEqual(project["Vessel Type"], "General cargo")
        self.assertEqual(project["Flag"], "NL")
        self.assertEqual(project["Report Version"], "1.0")


if __name__ == "__main__":
    unittest.main()
