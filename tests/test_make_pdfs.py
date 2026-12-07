"""docs/report/make_pdfs.py: a Mermaid block becomes its rendered picture, never code; comments stay out."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

from PIL import Image as PILImage
from reportlab.platypus import Image, Paragraph

SPEC = importlib.util.spec_from_file_location(
    "make_pdfs", Path(__file__).resolve().parents[1] / "docs" / "report" / "make_pdfs.py")
make_pdfs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(make_pdfs)

MD = """# Test document

A sentence before the diagram.

<!-- To render the picture again: an instruction for editors, not for the PDF. -->

```mermaid
%% png: img/flow.png
flowchart TD
  A[Upload] --> B[Report]
```

A sentence after the diagram.
"""


class MermaidPictures(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "img").mkdir()
        self.md = self.dir / "05-test.md"
        self.md.write_text(MD, encoding="utf-8")

    def picture(self, size=(400, 300)):
        PILImage.new("RGB", size, "white").save(self.dir / "img" / "flow.png")

    def test_the_block_becomes_one_picture_and_no_code_or_comment_reaches_the_pdf(self):
        self.picture()
        parts = make_pdfs.flowables(MD, 500, self.dir)
        self.assertEqual(sum(isinstance(p, Image) for p in parts), 1)
        text = " ".join(p.getPlainText() for p in parts if isinstance(p, Paragraph))
        for gone in ("flowchart", "-->", "%%", "render the picture again"):
            self.assertNotIn(gone, text)
        self.assertIn("A sentence after the diagram.", text)

    def test_the_built_pdf_contains_the_picture(self):
        self.picture()
        pdf = self.dir / "05-test.pdf"
        make_pdfs.build(self.md, pdf)
        self.assertEqual(pdf.read_bytes().count(b"/Subtype /Image"), 1)

    def test_a_large_picture_is_scaled_to_the_text_width(self):
        self.picture((3000, 1000))
        pic = next(p for p in make_pdfs.flowables(MD, 500, self.dir) if isinstance(p, Image))
        self.assertAlmostEqual(pic.drawWidth, 500, places=3)

    def test_a_missing_picture_stops_the_build_with_a_clear_message(self):
        with self.assertRaisesRegex(ValueError, "picture for a mermaid block is missing"):
            make_pdfs.flowables(MD, 500, self.dir)

    def test_a_block_without_a_png_line_stops_the_build(self):
        with self.assertRaisesRegex(ValueError, "needs a line '%% png:"):
            make_pdfs.flowables(MD.replace("%% png: img/flow.png\n", ""), 500, self.dir)


if __name__ == "__main__":
    unittest.main()
