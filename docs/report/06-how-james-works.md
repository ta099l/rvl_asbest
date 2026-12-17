# How James works: what it fills in, and what you still type

Version 2, 13 December 2026 (new: removing mistakes and deleting a project, section 6) · Tasnim (with Claude Code) · For Rolf van Leeuwen (RVL Asbest) and the project team

**In one sentence:** you enter what you saw on site once, you upload the lab report, photos and drawings, and James builds the IHM report from that. It proposes every link from lab result to sample to source, and nothing is final until a named inspector approves it.

Everything in this document was measured on a **fictional** survey (MV Zeemeeuw, 9 sources, 8 lab lines, 11 photos) in the current version of James. No real RVL data was used.

## 1. The route through James

1. **New project:** the details for the title page.
2. **Fieldwork:** the samples and sources as recorded on site.
3. **Upload:** lab report, photos and drawings, all in one go.
4. **Desk research:** documents of the vessel, and who was consulted.
5. **Lab results:** James proposes which sample each lab line belongs to; you approve, correct or reject.
6. **Source records:** one Source Record per source, filled in by James; you complete what only you can know.
7. **Report:** you sign as Technical Responsible Person and download the report (.odt) in RVL's layout.

The **Dashboard** shows at any moment what is done and what still needs you.

## 2. Screen by screen

| Screen | What it is for | What James does by itself | What you do |
| --- | --- | --- | --- |
| New project / Project details | Title page and project details | Copies the vessel details from an earlier survey with the same IMO number. Proposes (in grey) the flag when the vessel type still holds it ("General cargo · NL") and the port and country from an old one-line survey location; nothing is filled in until you press Use and then Save. Marks each empty report field "Missing" | Type the client, project number, vessel, survey period and location. Everything appears on the title page of the report, except the fields marked "not in the report". A save bar appears as soon as something changes. At the bottom, in the Danger zone: "Delete project…" (section 6) |
| Fieldwork | The register of samples and sources | Proposes the next free code in each group (MM-1, MM-2 ...); puts each code in its substance group; warns about unknown codes and about codes that differ only by prefix (MM-12 / HM-12) | Register each sample: source, deck, location, part, material, drawing position, quantity, condition. A place you could not sample is registered too, with the reason. "Remove…" next to each sample; photos are split into "Unlinked photos" and "Linked photos" |
| Upload | Drop every file of the survey at once | Sorts each file: lab report, photo or drawing. Reads the lab table. Numbers the photos and links a photo to a sample when its file name carries the code (`MM-1.jpg`). Removes location data from photos | Drop the files. Answer when James asks "lab report or drawing?" for a PDF without a results table |
| Desk research | GA drawings, previous IHMs, SDS, MD/SDoC, consultations | Files each document under the kind you chose; counts them on the Dashboard | Choose the kind of each document; add who was consulted and what they said |
| Lab results | Link every lab line to a sample | Reads the lab's code, also older notations (`M-02` → MM-2, `CH6` → CR6). Proposes a sample with a reason and a confidence. Compares each result with the IHM threshold (above / below / not detected). Proposes **no link** when the evidence is missing or conflicting | Approve, correct or reject every line. Nothing is approved without your name. Open lines come first; a decided line folds away into "Decided" and the next open line comes up |
| Source records | The Source Record per source, as in the IHM report | Fills most fields from the approved results and the fieldwork (see section 3). Runs the **link check**: a photo without a sample, a result without a certificate number, a source without a photo | Fill in what only you know; fix what the link check lists. "Remove source…" on each Source Record |
| Report | Sign-off and download | Lists open items. Builds the report in RVL's layout: Source Records, tables, Part I tables, appendices. "Draft" until signed with no link errors, then "Final" | Sign; download the .odt |

## 3. The Source Record: who fills each field

The labels are those of RVL's own Source Records.

| Field | Filled by | From where |
| --- | --- | --- |
| Description (the table header) | James | fixed |
| IHM category / reference | **James** | the substance: I-1/I-2/I-3 and the Annex / IMO table |
| Hazardous material | **James** | the substance in the approved result |
| Deck level / location | from Fieldwork | what you registered on site |
| Material / use | from Fieldwork | part and material |
| Identification method | **James** | sampled → "Material sampling and laboratory analysis" |
| Sample / type | **James** | the code, and its type from the prefix (MM = bulk, OS = oil, SS = swipe) |
| Laboratory certificate / evidence | James when the lab report has it, else you | from a certificate column, or the certificate number at the top of the lab report (section 5, item 2) |
| Analysis method / result | **James** | the approved lab line only |
| Reporting limit | you, today | could come from the lab line (item 5) |
| Identification status | **James** | "Confirmed by laboratory analysis", "Not hazardous: below the threshold" or "PCHM" |
| IHM reporting assessment | not yet | James already compares with the threshold; a separate row is still to be added |
| Estimated quantity | from Fieldwork | you, on site |
| Condition / accessibility | you | condition on site; accessibility on the Source Record (item 2) |
| Drawing reference | from Fieldwork | the drawing position of the sample |
| Conclusions and recommendations | James, short | one line per substance; RVL's standard texts are still to be added (item 6) |
| Photographic record | **James** | the linked photos, captioned Overview / Detail |

**In short:** of the 15 Source Record fields, James fills 10 by itself: 7 from the lab report and the rules, 3 (location, material, drawing) from what you registered on site. Quantity and condition stay with you, because only the inspector on site knows them. Certificate, reporting limit and accessibility are typed today but could be filled by James (section 5). The IHM reporting assessment row is still to be built.

## 4. Measured: one fictional survey from start to final report

MV Zeemeeuw: 9 sources (asbestos, PCB, heavy metals, chromium-6, PAH and one source without a sample: smoke detectors), 8 lab lines, 11 photos, 1 GA drawing, 1 SDS.

| Step | Clicks | Typed fields | Waiting |
| --- | --- | --- | --- |
| Inspector name | 0 | 1 | – |
| New project | 4 | 18 | under 0.1 s |
| Fieldwork: 9 samples | 53 | 78 | under 0.1 s each |
| Upload: 13 files in one drop | 1 | 0 | 0.4 s in total |
| Photos: accept the proposals, link one photo by hand | 3 | 0 | – |
| Desk research: one SDS | 4 | 0 | – |
| Lab results: 8 lines, certificate numbers, one warning | 9 | 8 | – |
| Source records: 9 Source Records | 26 | 7 | – |
| Sign and download | 2 | 0 | 0.15 s |
| **Total** | **about 102** | **about 112** | **under 2 seconds** |

How it was counted: every step was done through the same calls the screens make, and the clicks and typed fields were counted from the forms on each screen. The numbers are close estimates, not a stopwatch test with a user.

What went well:

- All 8 lab lines were linked to the right sample, including `M-02`, which James read as MM-2.
- 10 of the 11 photos were linked by their file name.
- The one line without evidence was never approved automatically.

**Where the work is:** not in waiting, but in typing. **Fieldwork alone is 78 of the 112 typed fields.**

## 5. Where James can save more typing (proposed next steps)

Things the inspector typed that James could have known, ranked by how much typing they save:

1. **Fieldwork in one go.** Paste the sample list from Excel (or the list you already make on site) instead of entering each sample in a form. This saves most of the 78 fields. *Question for Rolf: how do you record samples on site today?*
2. **Certificate number.** It was typed 8 times. *Since 8 Dec:* a certificate number at the top of a lab report ("Certificate: …") is given to every line automatically, unless the table has its own certificate column. *Question for Rolf: is the certificate number on a lab line always the lab report number?*
3. **Accessibility.** It was set 9 times. A place where a sample was taken was accessible, so "Accessible" could be the default for sampled sources.
4. **Lab descriptions in Dutch.** Every line was marked "low, please check", because the lab writes Dutch and the register is English, so the descriptions never match. The codes did match. Comparing across the two languages would turn most of these into "certain" and save a check per line.
5. **Reporting limit.** "DL 2 mg/kg" was in the lab line, but had to be typed.
6. **Standard conclusion texts per substance,** approved once by Rolf, instead of one short generated line.
7. **Overview and Detail photos.** James uses the upload order, so `MM-1 detail.jpg` became the Overview. The file name already says which is which.
8. **Equipment identified from its marking** (for example ionisation smoke detectors). *Since 7 Dec:* the inspector's "Confirmed" now wins for a source without a lab sample (without that choice it stays PCHM), and the method follows the code (EI → equipment identification, DR → documentary evidence).
9. **Elements that are not IHM substances** (for example zinc next to lead) should be marked "not in IHM" by James instead of asking the inspector.

**What we will not automate:** the approval itself. James proposes and the inspector decides, line by line. An "approve all" button would save clicks, but it is exactly how people start trusting a system without checking it (see the DPIA quick scan, risk R2). If RVL wants it, it is RVL's decision; our advice is no.

## 6. Removing mistakes and deleting a project (since 13 December)

Before, James deleted almost nothing on purpose: every decision is kept, so it can always be checked who approved what. Now you can remove mistakes without losing that trail.

**How it works.** Every "Remove…" or "Delete…" button first shows exactly what will go, with counts. You can add a reason (optional), and James writes one line in the project log: who, when and what, plus the reason if you gave one. Your inspector name is needed, as for every other action.

| What | Where | What happens |
| --- | --- | --- |
| A photo | Fieldwork → Photos, "Remove…" on the photo | the photo and its file go |
| A document or drawing | Desk research, "Remove…" in its row | the document and its file go; desk findings keep their text |
| A lab report | Lab results, "Remove this lab report…" | without decisions: it goes. With decisions: it disappears from every screen and the report, its approvals are withdrawn by a new logged decision, and its lines stay hidden for the audit trail until the project is deleted. The same PDF can then be uploaded again |
| A sample | Fieldwork, "Remove…" next to "Edit" | the sample goes; its photos stay, under "Unlinked photos", so you can link or remove them |
| A source | Source records, "Remove source…" | you choose: move its samples to another source, or remove them too |
| A whole project | Project details → Danger zone, or the "⋯" menu next to the project selector: "Delete project…" | you type the project number; everything of the project goes, files included. One line stays under "Deleted projects" on the projects page: number, who, when, what it held |

**What cannot be removed straight away, and what to do:**
- **A sample linked to a lab result** (approved or corrected, also a correction on another line): first withdraw the link on Lab results → Change decision → Reject or link elsewhere. Then remove it.
- **Anything in a signed report:** a signed report is locked. Correcting a signed report is not possible in James yet: ask the team. *(Open question for Rolf: how should a signed report be corrected?)*

**Numbers are never reused.** A removed source number is never given out again, so the report keeps the gap (01, 02, 04). A removed sample code is not suggested again; if you type it yourself, the log says "code reused after removal".

**If a colleague deletes a project you have open,** your next click shows "This project was deleted by <name> at <time>" and takes you back to the projects list.

**What James cannot delete:** reports people downloaded to their own computer, and backups of the server. A deleted project disappears from backups only when they expire (period to confirm with the team).

## 7. Small things noticed

- Uploading an SDS shows the message "filed as a drawing", although it is stored correctly as an SDS.
- The cover of the report still shows the template's picture, not a photo of the vessel.

## 8. Limits

- Fictional data only. A real lab report from another lab may have a different layout, and James's reader may then miss lines.
- The counts come from one survey of 9 sources; a real ship has more. The ratio (Fieldwork is most of the typing) is the useful part.
- The AI step ran on recorded answers (replay). All 8 lines were settled by the rules, so this run says nothing about the AI.
