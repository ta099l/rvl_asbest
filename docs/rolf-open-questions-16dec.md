# Open questions from the meeting with Rolf: answers (16 December 2026)

Four questions came up in the meeting. Below: a short answer for each, what James does today, and what we need from Rolf. Everything was checked against the code on branch `tasnim/ai` on 16 December 2026. All examples are fictional.

---

## 1. Can James fill in the fieldwork registration from the photos?

**Short answer:** partly today, and the biggest win is something else: importing the sample list.

**The biggest win is the sample list, not the photos.** Most of the typing is in fieldwork. In the Zeemeeuw test run (fictional project, 7–8 Dec) fieldwork was **78 of the 112 typed fields** (source: `docs/report/06-how-james-works.md`). If James can read the list Rolf already fills in on site (VSCP or Excel), most of those 78 fields no longer need typing. This import is already on our task list.

**What already works with photos:** James reads the **file name** of a photo. If the name has a sample code, for example `CR6-2.jpg`, James proposes linking the photo to sample CR6-2. The inspector checks the proposal and accepts or changes it. This uses fixed rules, no AI.

**What does not work:** James cannot read what is **in** the picture: a label on the sample bag or a handwritten field note. That needs an AI that can look at images, and no such tool is approved yet.

**If photo reading is built one day**, three things are needed first:
- the approved AI tool (photos would be sent to an outside service);
- an update of the privacy check (DPIA), because photos can show people's faces;
- the same rule as for lab results: James only proposes, the inspector confirms.

**A small step we can take now (proposal, not built yet):** if a photo is called `CR6-3.jpg` and sample CR6-3 is not registered yet, James shows a grey suggestion "Register sample CR6-3?". Pressing "Use" opens the new-sample form with the code filled in and the photo linked. The inspector fills in deck, location and material and saves. Nothing is created without that Save.

**Fixed already (16 Dec):** before, such a photo got the message "no sample or source code in the file name", which was wrong. It now says: "CR6-3 is in the file name but not in the register: register the sample first". The photo still gets no link.

---

## 2. Can one sample have several photos? Should they be numbered CR6-2.1, CR6-2.2?

**Short answer:** several photos per sample already works. We advise keeping the photo number as it is and showing the sample code next to it.

**What works today:**
- `CR6-2.jpg`, `CR6-2.1.jpg`, `CR6-2_1.jpg` and `CR6-2 (2).jpg` all link to sample CR6-2.
- The old notation also works: `CH6-02.1.jpg` links to CR6-2.
- Each photo gets a number for the whole project (F-012, F-013, …), in the order it is uploaded.

**Two options:**

| | A. Keep the project number (F-013), show the sample code next to it | B. Make the sample code the photo number (CR6-2.1) |
|---|---|---|
| Overview photos, visual inspection, photos of a source without a sample | Get a number like any other photo | Need a separate scheme (for example per source), so two numbering systems |
| A sample that gets a new code, or a photo linked to the wrong sample | The photo number stays the same; only the link changes | The photo number must change too, and older references break |
| What the report shows | "F-013 (CR6-2)" | "CR6-2.1" |
| Work in James | Already built | New numbering rules and tests |

**What RVL's template asks for:** each Source Record ends with a grid of **4 photos**, each with the caption "Foto | sample number". So the report wants the **sample code** under each photo; it does not prescribe a photo-number format. James now writes "F-013 (CR6-2)".

**Our advice:** option A. The file name can still be `CR6-2.1.jpg` (that is the best way to name them, see below). The report caption shows the sample code, as the template asks.

**Question for Rolf:** the template has room for 4 photos per Source Record, and James warns when a source has more. Is 4 a real limit, or should a source be able to show more photos?

---

## 3. How can Rolf make changes to the website himself?

**Short answer:** we first need to know which changes Rolf wants. Our advice is a settings screen for frequent changes, plus a request route for everything else. This is Ivan's part of the project; below is a proposal for Ivan, nothing is built.

**First, questions for Rolf:** which changes does he expect to make?
- texts on the screens (labels, help texts)?
- the fixed wording in the report (for example the PCB health text)?
- the list of sample codes and their names?
- thresholds (for example lead 100 or 1000 mg/kg)?
- layout or new features?

**The options:**

| | Pros | Risks |
|---|---|---|
| **A. A chat agent in the website** that makes small edits | Easy to use, no technical knowledge needed | Changes go live **without anyone checking them**. It needs an AI key on the server. It could change the safety rules by accident (for example "James only proposes"). The AI tool is not approved. |
| **B. Rolf pushes changes via GitHub** | Every change is recorded and can be undone | Rolf is not technical; a small mistake can break the website. |
| **C. Settings screen + request route** | Rolf changes texts, code lists and thresholds himself, safely inside the app. Other changes go through a request (a form or a GitHub issue); Ivan or Claude turns it into a proposed change, and Ivan checks it before it goes live. | Takes some building work; bigger changes are not instant. |

**Our advice:** option C. The settings screen covers the changes Rolf makes often, and the request route keeps a human check on everything that changes how James works.

---

## 4. Does the agent learn by itself?

**Short answer:** no. This is a deliberate choice.

**What we checked in the code:**
- The instructions for the AI ("prompts") are fixed versions, stored as files (`ai/prompts/`, versions v1 to v3). They only change when we write a new version.
- The AI model itself is never trained by us. We only send it instructions and the lab lines.
- Every approve, correct or reject by an inspector is stored and never overwritten. But these decisions are **not** sent back to the AI. What James sends to the AI is only the sample register and the lab lines of the report.
- James can **reuse recorded answers** (replay mode, and a small memory during a comparison run) to save calls and costs. That does not change how the AI answers, so it is not learning.

**Why this is on purpose:**
- James behaves the same way every time, so its results are predictable.
- Every proposal can be traced back to one known prompt version.
- One wrong correction cannot spread to other reports.
- It fits the basic rule: James only proposes, a person decides.

**How James does get better:** people look at its mistakes and fix them on purpose.
1. An inspector corrects or rejects a proposal.
2. We turn the pattern into a new fictional test case (for example "the lab writes M-03 for MM-3").
3. We write a new prompt version or add the old notation to the code list.
4. We measure the new version on our test sets, and once on a set we never tune on.
5. Only if it is better does it go live.

**In one sentence:** James gets better because people check its mistakes and fix them on purpose, measured before and after; it never changes itself.

---

## Photo naming: instruction for Rolf

Name each photo after the sample it shows, in RVL standard notation:

- **One sample:** `CR6-2.jpg`
- **More photos of the same sample:** `CR6-2.1.jpg`, `CR6-2.2.jpg`, …
- **A source without a sample (overview photo):** use the source number, for example `B04 overview.jpg`
- **Use the RVL standard:** `CR6-2`, not `CH6-02`; `MM-1`, not `M01`. The old notations are still recognised, but the standard avoids mix-ups.
- **One code per file name.** `MM-1 HM-12.jpg` names two samples, so James does not guess and links nothing.
- Extra words are fine: `CR6-2 railing deck 3.jpg`.

What happens when the name is not right:

| File name | What James does |
|---|---|
| `CR6-2.1.jpg` (CR6-2 is registered) | Proposes a link to CR6-2 |
| `CR6-3.jpg` (CR6-3 not registered yet) | No link; message "CR6-3 is in the file name but not in the register: register the sample first" |
| `MM-1 HM-12.jpg` | No link; message "the file name names more than one sample: choose one" |
| `IMG_4471.jpg` (camera name) | No link; message "no sample or source code in the file name". Link it by hand. |

Every proposed link still has to be checked by the inspector.

---

## Questions for Rolf

1. Which file do you fill in on site for the samples (VSCP, Excel, paper)? Can you send one fictional example?
2. Is 4 photos per Source Record a real limit, or should a source be able to show more?
3. Which changes do you want to make to the website yourself (screen texts, report wording, sample codes, thresholds, layout)?
4. Is `ZM` (zware metalen) the old notation for heavy metals, so `ZM-4` is the same as `HM-4`? James reads it that way now.
5. Is it all right that James does not learn by itself, and that improvements only go live after we have measured them?

## Questions for Rolf from his mail of 17 December (added 29 Dec, chunk B)

6. **Table B (Table 16):** a paint with lead, cadmium and chromium-6 above the limit now appears on B-1, B-2 and B-3, each time with its full quantity (40 m²). Within one line it counts once. Is that how RVL reports it, or should a source appear on one Table B line only?
7. **Part I (I-1/I-2/I-3):** that same paint is now one row: "Lead; Cadmium; Hexavalent chromium", 40 m², as agreed for one row per source (R5, 1 Dec). Is one row per source right, or do you want one row per substance?
8. **Total chromium:** James shows the total-chromium value in the lab table of 2.3.6 but never lists it: the chromium-6 result of the same sample decides. Without a chromium-6 result, the inspector decides. Is that how RVL uses total chromium?
9. **Table B numbering:** your template's Table A/B line says "B1 Hexavalent Chromium, B2 Cadmium". IMO Table B numbers cadmium B-1 and chromium-6 B-2, and James's Table 16 follows IMO. Which numbering should the report use?
10. **I-2 or I-3 when the material itself is unclear:** James decides from what the material is attached to (a flange gasket is I-2, bulkhead insulation is I-3, also in an engine room). When that says both or nothing, for example a pipe penetration seal in a bulkhead, James proposes from the room (engine room I-2, bridge deck I-3) but asks the inspector to confirm. May the room decide, or is a penetration seal always part of the bulkhead (I-3)?
11. **Not investigated / not identified (chunk D):** under each 2.3 section James now writes, per substance, "Lead (Pb): not identified." (every result below the limit) or "Mercury (Hg): not investigated." (no sample or assessment), in Dutch "niet aangetroffen" / "niet onderzocht", with one explanation line under 2.3. A substance with a PCHM source gets no such line. Is this wording right, and do you want a separate status line for PCHM?
