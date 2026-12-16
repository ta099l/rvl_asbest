"""Build the fictional test kit for MV Zeemeeuw: lab report PDF, photos, a GA drawing and an SDS.

    .venv/bin/python demo/kit-zeemeeuw/make_kit.py

Why: to rehearse the whole James flow (upload -> link -> approve -> Source Records -> final report)
the way a real survey arrives, without any real data. Everything here is made up: the ship, the IMO
number, the results and the pictures (drawn by this script, not photographed). Nothing comes from
Rolf's files. Running it again writes the same files.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from ai.james_ai.make_lab_pdf import make_lab_pdf  # noqa: E402

# The lab's lines: "code as the lab wrote it | lab description | test: result".
# M-02 is the older notation of MM-2; OS-1 is a "< DL" result; MM-3 is "not detected".
LAB_LINES = [
    "MM-1 | Uitlaatleiding machinekamer, isolatie. Kleur: wit | Asbest (NEN 5896): Chrysotile 10-15%",
    "M-02 | Flensdichting stuurmachinekamer. Kleur: grijs | Asbest (NEN 5896): Chrysotile 2-5%",
    "MM-3 | Vloertegel messroom. Kleur: beige | Asbest (NEN 5896): Asbest niet aangetoond",
    "PBS-1 | Kabelmantel kabelgoot brug. Kleur: zwart | PCB's (7 congeners): PCB 120 mg/kg",
    "OS-1 | Transformatorolie hulpdiesel | PCB's (7 congeners): PCB < DL (DL 2 mg/kg)",
    "HM-1 | Reling hoofddek, verflaag. Kleur: wit, rood. Lagen: 3 | Elementen: Lood (Pb) 3200 mg/kg; Zink (Zn) 900 mg/kg",
    "CR6-1 | Luikhoofd ruim 1, primer. Kleur: geel | Chroom-6: Cr(VI) 1400 mg/kg",
    "PAH-1 | Dekbedekking achterschip, bitumen. Kleur: zwart | PAK: PAH 85 mg/kg",
]

# A second lab report with one line whose code is NOT in the register (MM-9 was never sampled on this ship).
# For the demo: James must show "no link" with its reason, never a guess (safety rules 2 and 3).
LAB_LINES_NO_LINK = [
    "MM-9 | Pijpisolatie ketelruim. Kleur: wit | Asbest (NEN 5896): Chrysotile 5%",
]

# What the inspector writes down on site (typed into Fieldwork). EI-1 is a source without a lab sample.
SAMPLES = [
    # code, source, deck, location, part, material, notes, drawing, qty, unit, condition, status, restriction
    ("MM-1", "01", "Tank top", "Engine room, exhaust pipe", "Exhaust pipe", "Insulation", "White, wrapped", "GA-01 pos 1", "14", "m", "Damaged", "sampled", ""),
    ("MM-2", "02", "Deck 1", "Steering gear room", "Flange", "Gasket", "Grey", "GA-01 pos 2", "6", "pcs", "Good", "sampled", ""),
    ("MM-3", "03", "Deck 2", "Mess room", "Floor", "Floor tile", "Beige", "GA-01 pos 3", "30", "m2", "Good", "sampled", ""),
    ("PBS-1", "04", "Bridge deck", "Wheelhouse, cable tray", "Cable bundle", "Cable sheathing", "Black", "GA-01 pos 4", "40", "m", "Good", "sampled", ""),
    ("OS-1", "05", "Tank top", "Engine room, auxiliary generator", "Transformer", "Cooling oil", "", "GA-01 pos 5", "1", "pcs", "Good", "sampled", ""),
    ("HM-1", "06", "Main deck", "Railing, port side", "Railing", "Paint layer (3 coats)", "White over red", "GA-01 pos 6", "25", "m", "Slightly deteriorated", "sampled", ""),
    ("CR6-1", "07", "Main deck", "Hatch coaming, hold 1", "Hatch coaming", "Primer", "Yellow", "GA-01 pos 7", "18", "m2", "Slightly deteriorated", "sampled", ""),
    ("PAH-1", "08", "Poop deck", "Aft deck covering", "Deck covering", "Bitumen", "Black", "GA-01 pos 8", "12", "m2", "Damaged", "sampled", ""),
    ("EI-1", "09", "Deck 2", "Accommodation corridors", "Smoke detector", "Ionisation chamber", "Marking on housing", "GA-01 pos 9", "6", "pcs", "Good", "not sampled",
     "Equipment identification: ionisation smoke detectors, marking read on site; not opened"),
]

# file name -> (colours, label). A drawn scene, clearly marked as fictional.
PHOTOS = {
    "MM-1 overview.jpg": ((70, 70, 75), (235, 235, 230), "MM-1 overview: exhaust pipe lagging"),
    "MM-1 detail.jpg": ((235, 235, 230), (120, 120, 120), "MM-1 detail: damaged wrap"),
    "MM-2.jpg": ((90, 95, 100), (150, 150, 150), "MM-2: flange gasket"),
    "MM-3.jpg": ((200, 190, 160), (170, 160, 130), "MM-3: floor tiles, mess room"),
    "PBS-1.jpg": ((60, 60, 60), (20, 20, 20), "PBS-1: cable bundle, wheelhouse"),
    "OS-1.jpg": ((80, 110, 90), (50, 60, 55), "OS-1: transformer, aux. generator"),
    "HM-1.jpg": ((240, 240, 240), (170, 40, 40), "HM-1: railing paint, 3 coats"),
    "CR6-1.jpg": ((120, 120, 110), (220, 200, 60), "CR6-1: hatch coaming primer"),
    "PAH-1.jpg": ((150, 140, 130), (25, 25, 25), "PAH-1: bitumen deck covering"),
    "EI-1 smoke detector.jpg": ((230, 230, 225), (250, 250, 250), "EI-1: smoke detector, corridor"),
    "IMG_0042.jpg": ((100, 130, 160), (180, 180, 170), "no code in the name"),
}


def photo(path: Path, back, front, label: str) -> None:
    img = Image.new("RGB", (1200, 900), back)
    d = ImageDraw.Draw(img)
    d.rectangle([200, 300, 1000, 650], fill=front, outline=(0, 0, 0), width=4)
    for x in range(230, 1000, 90):
        d.line([x, 310, x - 40, 640], fill=back, width=3)
    d.rectangle([0, 820, 1200, 900], fill=(255, 255, 255))
    d.text((20, 835), f"FICTIONAL TEST PICTURE  |  MV Zeemeeuw  |  {label}", fill=(0, 0, 0))
    img.save(path, "JPEG", quality=85)


def drawing(path: Path) -> None:
    """A simple GA side view with the nine positions."""
    img = Image.new("RGB", (2000, 800), "white")
    d = ImageDraw.Draw(img)
    d.polygon([(100, 500), (1800, 500), (1900, 350), (1850, 300), (150, 300), (60, 380)], outline="black", width=4)
    d.rectangle([250, 150, 550, 300], outline="black", width=3)          # accommodation
    d.text((270, 160), "Accommodation / wheelhouse", fill="black")
    d.line([100, 420, 1850, 420], fill="black", width=2)                # tank top
    for i, x in enumerate((420, 480, 330, 400, 600, 1200, 1000, 200, 300), start=1):
        y = 460 if i in (1, 5) else 330 if i in (6, 7) else 250 if i in (3, 4, 9) else 380
        d.ellipse([x - 18, y - 18, x + 18, y + 18], outline="red", width=3)
        d.text((x - 5, y - 7), str(i), fill="red")
    d.text((100, 40), "GA-01 General arrangement, side view  |  MV Zeemeeuw (FICTIONAL)  |  positions 1-9", fill="black")
    d.text((100, 720), "Test drawing made by make_kit.py. Not a real vessel.", fill="black")
    img.save(path, "PNG")


def sds(path: Path) -> None:
    st = getSampleStyleSheet()
    SimpleDocTemplate(str(path), pagesize=A4).build([
        Paragraph("Safety Data Sheet (FICTIONAL TEST DOCUMENT)", st["Title"]),
        Paragraph("Product: Example Deck Coating 100 (fictitious) | Supplier: Example Coatings Ltd. (fictitious)", st["Normal"]),
        Spacer(1, 12),
        Paragraph("Section 3, composition: no asbestos, no PCB, no lead compounds declared.", st["Normal"]),
        Paragraph("Made by make_kit.py for testing James. Not a real product.", st["Normal"]),
    ])


def main() -> None:
    (HERE / "photos").mkdir(exist_ok=True)
    make_lab_pdf(str(HERE / "lab-report L-26-9001.pdf"), LAB_LINES, "J-26-099", "L-26-9001 (fictional)")
    make_lab_pdf(str(HERE / "lab-report L-26-9002.pdf"), LAB_LINES_NO_LINK, "J-26-099", "L-26-9002 (fictional)")
    for name, (back, front, label) in PHOTOS.items():
        photo(HERE / "photos" / name, back, front, label)
    drawing(HERE / "GA-01 general arrangement.png")
    sds(HERE / "SDS deck coating (fictional).pdf")
    print(f"Kit written to {HERE}")


if __name__ == "__main__":
    main()
