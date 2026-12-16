# Test kit: MV Zeemeeuw (fictional)

A complete made-up survey to rehearse James from an empty project to the final report. **Everything here is fictional**: the ship, the IMO number, the people, the results and the pictures (drawn by `make_kit.py`, not photographed). Nothing comes from RVL's or Rolf's files.

To make the files again: `.venv/bin/python demo/kit-zeemeeuw/make_kit.py`

## Files

| File | What it is | Where it goes in James |
| --- | --- | --- |
| `lab-report L-26-9001.pdf` | Lab report in our lab's two-table layout, 8 lines. Includes the older notation `M-02` (= MM-2), a "not detected" line (MM-3) and a "< DL" line (OS-1). | Upload |
| `lab-report L-26-9002.pdf` | A second lab report with **one** line, `MM-9`: a code that was never registered on this ship. James must show **no link** with the reason "The lab code MM-9 is not in the sample register." | Upload, after the first report (to show the safety rule) |
| `GA-01 general arrangement.png` | GA drawing, side view, positions 1–9 | Upload (James files it as a drawing because the name starts with "GA-") |
| `photos/*.jpg` | 11 pictures. 10 carry a sample code in the name; `IMG_0042.jpg` deliberately has none | Upload |
| `SDS deck coating (fictional).pdf` | A safety data sheet without a results table | Desk research, kind "SDS" |
| `make_kit.py` | Makes all files above. Also holds the sample list (`SAMPLES`) you type on Fieldwork | – |

## Order

1. Type your inspector name (top right).
2. **New project**, fill in the intake fields:
   - Project J-26-099
   - Vessel MV Zeemeeuw
   - IMO 9000001 (fictitious)
   - Port Rotterdam, Netherlands
   - Client Example Shipping B.V. (fictitious)
3. **Fieldwork**: register the 9 samples from `SAMPLES` in `make_kit.py`. EI-1, the smoke detectors, is "not sampled". Do this **before** uploading, so photo names can be matched to samples.
4. **Upload**: drop the lab report, the GA drawing and all photos in one go.
5. **Fieldwork → Photos**: accept the proposals. Link `IMG_0042.jpg` yourself.
6. **Desk research**: add the SDS with kind "SDS".
7. **Lab results**: check and approve the 8 lines. Fill in the certificate number L-26-9001. Mark the MM-1/HM-1 warning as checked.
8. **Source records**: fill in what is still empty (accessibility; for EI-1: hazardous material and status).
9. **Report**: sign, then download the .odt.

**Showing "no link" (optional, at the end):** upload `lab-report L-26-9002.pdf`. On Lab results, choose report L-26-9002: the MM-9 line shows **no link** and why. Then reject it (reason: "not sampled on this ship"), so nothing stays open. Point out that James did not guess the closest sample (MM-1 is also asbestos pipe insulation).

## The samples

| Code | Source | Where | Result in the lab report | Expected |
| --- | --- | --- | --- | --- |
| MM-1 | 01 | Engine room, exhaust pipe lagging | Chrysotile 10-15% | Confirmed |
| MM-2 | 02 | Steering gear room, flange gasket | Chrysotile 2-5% (lab writes `M-02`) | Confirmed, older notation read as MM-2 |
| MM-3 | 03 | Mess room, floor tile | Asbest niet aangetoond | Not hazardous |
| PBS-1 | 04 | Wheelhouse, cable sheathing | PCB 120 mg/kg | Confirmed (above 50) |
| OS-1 | 05 | Transformer oil | PCB < DL (DL 2 mg/kg) | Not hazardous |
| HM-1 | 06 | Railing paint, 3 coats | Lead 3200 mg/kg; Zinc 900 mg/kg | Confirmed (lead) |
| CR6-1 | 07 | Hatch coaming primer | Cr(VI) 1400 mg/kg | Confirmed (above 1000) |
| PAH-1 | 08 | Aft deck covering, bitumen | PAH 85 mg/kg | Inspector decides (not in Table A/B) |
| EI-1 | 09 | Smoke detectors, corridors | no lab sample | Identified from the marking |

MM-1 and HM-1 differ only by prefix. James warns about that on purpose.
