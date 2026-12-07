# Rolf's final report versus James: gap analysis

Date: 1 December 2026 · Read-only analysis, no code changed · Tasnim (with Claude Code)

**What was compared:** the sample project Rolf sent (`data_from_rolf/`, kept out of Git, stated fictional) and the export of James's own fictional demo project J-26-014. The demo was exported with the AI on replay, every line approved, and the template in `context/`.
**What this file holds:** structure only (headings, column names, field names, formats). No names, results or other content from Rolf's files are copied here. Codes such as `MM01` show the *style* of a code.

## 1. Inventory of `data_from_rolf/` (23 files, about 55 MB)

| Type | Count | Format | Notes |
| --- | --- | --- | --- |
| Final report | 1 (+1 PDF of it) | .odt (14 MB), .pdf (58 pages, A4) | Made in Microsoft Word, saved as ODT. Same footer layout as our template, so it comes from the same template, edited further. |
| Source Records (bronbladen) per substance group | 20 | .docx | 13 groups. "Compact" files equal the report. Two longer versions (Asbestos, PCB) add reference photos and original analyses (see section 6). 4 files are exact duplicates. |
| Appendices A–E and VSCP | 1 | .docx | The same as the report's appendices. |
| Lab report PDFs | **0** | – | The lab results exist only as text inside the report. |
| Loose photos | **0** | – | The 69 different photos exist only inside the documents. |

## 2. Rolf's report, section by section

| # | Section | Fixed or project text | Tables (columns) |
| --- | --- | --- | --- |
| Cover | Title, vessel name, "Part 1 – Materials listed in Table A (mandatory)", logo | Project | Project Number, Location, Survey Period, Client, Internal Authorization |
| p.2 | Project Information | Project | 2 columns, 16 rows: Project Number, Survey Location, Vessel Name, Vessel Type, Client, Client Address, Owner, Owner Address, Contractor, Survey Period, Survey Conducted By, Technical Responsible Person, Project Coordinator, Report Status, Report Version (`1.0`), Report Valid Until. Then a signature block. **No IMO, Flag or Year Built rows.** |
| p.3 | Summary | Rewritten fixed text (mentions VSCP and the scope of Table A/B), no generated paragraph | – |
| p.4–6 | Summary of Identified Hazardous Materials: I-1, I-2, I-3 | Project | I-1: No. · Application of Paint · Name of Paints · Location · Materials · Approximate Quantity · Remarks. I-2: No. · Name of Equipment and Machinery · Location · Materials · Parts Where Used · Approximate Quantity · Remarks. I-3: No. · Structural Component · same columns. **No. = the source number (two digits, one series through all three tables).** Remarks = `<code> – <finding>`, for example "MM01 – <substance> detected" or "V01 – PCHM, not sampled". |
| p.7 | Remarks | Fixed, **items 3, 12 and 14 removed** (the numbering keeps the gaps) | – |
| p.8 | Table of contents ("Inhoudsopgave") | – | – |
| p.9 | 1. Introduction | Fixed. **There is no 1.2 Hazardous Materials chapter** (the substance introductions are gone). | – |
| p.9 | Terminology | Fixed | Term · Description |
| p.10 | 2.1 Investigation Method | Fixed | – |
| p.10 | 2.2 Results Client/Manager Consultation | Project | Consultation · Name & Rank · Results (several rows), "table 5" |
| p.11 | 2.2 Desk Research | Fixed, ends "...presented in the following tables." | **No table follows.** The documents are listed in Appendix C. |
| p.11 | 2.3 Visual Inspection & Sample Analysis Results, Sample Identification Key, Additional Codes | Fixed (+1 sentence on Visual Observation / Material Identification / Document Reference) | Sample Code · Description (`MM00` style) |
| p.12–43 | **2.3.1 to 2.3.15**: Asbestos, PCB, ODS, PFOS, HBCDD, Heavy metals, Radioactive, Anti-fouling, PBB, PBDE, SCCP, PCN, PAH, PFAS, Refrigerants (non-ODS) | One fixed intro sentence per group, then only Source Records. **No sample list table and no separate lab table per group.** | Source Record, see below |
| p.44–46 | 3. Survey Limitations 3.1–3.3 | Fixed | Table – Survey Restrictions: No. (`R01`) · Deck Level / Area · Location / Equipment (with "– Source NN") · Restriction / Reason · Recommended Follow-up |
| p.47 | 4. Safety and Health 4.1–4.3 | Shortened fixed text | **Health and Environmental Hazards table**: Hazardous Material · Principal Hazards (one row per material). 4.2 Safety and Exposure Control, 4.3 Limitations. |
| p.48 | 5.1 Conclusions | Fixed text + "A total of N source records" | **Table 15** = counts per classification (IHM confirmed / PCHM / additional HazMat / Total). **Table 16** = one row per source: Source · Hazardous Material / Application · Quantity · Unit · IHM Reference (`B-1`…`B-9`, "EU Annex II"). |
| p.49 | 5.2 Recommendations | Fixed, with bullets | – |
| App. A | Locations | Text + table | Drawing register: Plan / rev. · Area · Source nos. |
| App. B | Laboratory certificates | Text + table | Source · Sample · Laboratory certificate · Material |
| App. C | Desk research | Text + table | Document reference · Document / evidence type · Link (to "Source NN / code") |
| App. D | Accreditation | Text + table | Evidence category · status |
| App. E | VSCP | Table E-1, several pages | Zone / deck · System · Component · Material to check · Check procedure · Document reference · Source / sample reference · Result · Notes |
| Footer | every page | Project | `Project nr. <no> \| <vessel> \| <vessel type>  <page>` |

**The Source Record (bronblad) in Rolf's report:**
- Heading `Source NN – <application>`.
- One 2-column table (Description | Details) with 10–14 rows. The core rows:
  - IHM category / reference (`I-n | EU Annex I – <substance>`)
  - Deck level / location
  - Material / use
  - Identification method
  - Sample / visual reference (`MM01 | Material sample`)
  - Laboratory certificate
  - Analysis method / result (`<method> | <result>`)
  - Identification status
  - Estimated quantity
  - Condition / accessibility (`<condition> / <accessibility>`)
  - Drawing reference
- Some groups add rows: Hazardous material, Reporting limit, IHM reporting assessment, Registration reference, Assessment result.
- Then a "Conclusions and/or Recommendations" paragraph, then "Photographic Record": **2 photos, captioned `Overview | MM01` and `Detail | MM01`**. Without photos it shows a sentence instead, such as "No photographs available due to restricted access."
- **Only positive findings and PCHM get a Source Record.** Samples that came back "not detected" do not appear in his report.

**How results are written:**
- method and result together, separated by "|": `<method> | <fibre type> x–y%`, `<method> | <substance> detected (n mg/kg)`
- concentrations with a thousands separator: `x,xxx mg/kg`, sometimes with `(x.xx% w/w)`
- below-limit values as `<0.0xx mg/kg`
- units `m²`, `kg`, `L`, `units`

**Status terms:** Confirmed · Confirmed by laboratory analysis · Confirmed (documentary) · Confirmed by equipment identification · PCHM / Potentially Containing Hazardous Materials.

**Sample codes:**
- `MM01`, `PBS01`, `OS01`, `HM01`: two digits, no dash.
- New prefixes: `AF` (anti-fouling), `V01`–`V05` (visual or equipment, not `VI`), `REF` (refrigerant), `PBB`, `PBDE`, `SCCP`, `PCN`, `PFAS`, `PAH`, `HBCDD`.
- Also `PCB02` next to `PBS01`.

## 3. Gap table: Rolf's report versus James now

Size: S = under a day, M = 1–3 days, L = more than 3 days or a design change.

| Section | Rolf's report | James now | Gap | Size |
| --- | --- | --- | --- | --- |
| Cover | Vessel name under the title; "Internal Authorization: name – role" | Shows the word "Object"; Dutch label "Interne autorisatie" and the word "Titelblad" are left in the output | Bug: fill the vessel name, use the English label, remove leftover words | S |
| Project Information | 16 rows, no IMO/Flag/Year Built; version `1.0` | Adds IMO/Flag/Year Built (our switch `vessel_rows`); Vessel Type also holds the flag (`General cargo · NL`); version `0` | Ask Rolf (question 19); keep the flag out of Vessel Type | S |
| Summary | Rewritten fixed text, no generated paragraph | Old fixed text + a generated "This report concerns…" paragraph + step list | Newer template text; ask whether the generated paragraph stays | S (with new template) |
| I-1/I-2/I-3 | No. = source number 01–33 through all tables; Name column = product; Remarks = `<code> – <finding>`; anti-fouling and PCB paint in I-1; PCHM rows included | Numbers restart at 1 per table; code in the Name column ("Railing (HM-1)"); Remarks = threshold text ("above 100 mg/kg"); `m2` | Use source numbers; move the code into Remarks with a finding word; write `m²`; add PCHM rows | M |
| Remarks | Items 3, 12, 14 removed | All 14 items | Newer template | S (with new template) |
| 1.2 Hazardous Materials | Not present | Present, 5 substance introductions; also "No desk research documents recorded." ends up here (bug) | Newer template; fix where the desk text is placed | S |
| 2.2 Consultation | 5 rows | One row of "–" in the demo (no data entered) | None in code; demo data only | – |
| 2.2 Desk Research | No table; documents in Appendix C | Inserts a desk findings table (switch `desk_findings_table`) | Ask Rolf (question 20); probably switch it off | S |
| 2.3 groups | 15 groups (2.3.1–2.3.15) | 7 sections + "other" | Add 8 groups: anti-fouling, PBB, PBDE, SCCP, PCN, PAH, PFAS, refrigerants (non-ODS), with codes and thresholds | L |
| 2.3 per group | Intro sentence + Source Records only | Sample list table + Source Records + "No samples were taken" table | Remove the sample list table per group (or a switch) | M |
| Source Record heading | `Source NN – <application>` | `Source B01 – Asbestos Source Record` | Two-digit source number and the application as the title | S |
| Source Record fields | 10–14 rows (see section 2): identification method, status, IHM reference, drawing reference, condition **and** accessibility | 8 rows (Source Description, Condition, Sample Number, Lab Certificate, Location, Material, Analysis Results, Quantity) + a separate lab table | New field set; store identification method, status, IHM reference, drawing reference and accessibility per source; drop the separate lab table | L |
| Condition terms | `<condition> / <accessibility>`, one combined field | Good / Damaged / Weathered | New term list (ask Rolf for his fixed list) | M |
| Results notation | `<method> \| <result>`; `x,xxx mg/kg`; `<0.0xx mg/kg` | `Chrysotile 10–15%` with the method in another table; `< 2 mg/kg (DL 2)`; `1400 mg/kg` | Write method and result together; thousands separator; agree on the below-limit format | S |
| Negative samples | Not shown as a Source Record | Every approved line becomes a Source Record, including "not detected" | Leave negatives out of 2.3 (keep them in App. B/E?) | M |
| Non-lab sources | Visual, marking and document sources with V-codes; status PCHM; no lab certificate | Only sources linked to a lab line; VI/DR/EI codes exist but get no proper Source Record | Model "identified without a lab": method, evidence, status | L |
| Photos | 2 per source, `Overview \| MM01` and `Detail \| MM01`; sentence when there are none | Grid of up to 8, caption `F-012 · MM-1 – description`; "photo missing" | Caption style and photo role (overview/detail); F-numbers not shown in the caption | M |
| Sample codes | `MM01`, two digits, no dash; new prefixes AF, V, REF, PBB, PBDE, SCCP, PCN, PCB | `MM-1` (Rolf's answer of 6 Nov); prefixes as in CLAUDE.md | Ask which style is right now; add the new prefixes (and their sections) | M |
| 3.3 Restrictions | `R01`… with "– Source NN" | Same columns, no R-number, sample code instead of source number | Add the R-number and source number | S |
| 4. Safety and Health | Short text + hazards table, 4.2, 4.3 | Long text on asbestos and PCB | Newer template | S (with new template) |
| Table 15 | Counts per classification | One line per Table A material with a quantity | Different table: ask Rolf which is right (the title says Table A) | M |
| Table 16 | One row per source with an IHM reference `B-1`…`B-9` / EU Annex II | Fixed lines per material | Rows per source, with the IHM reference | M |
| 5.1 / 5.2 | "A total of N source records" + bullets | Fixed text | New template + one count | S |
| Appendix A | Drawing register table | Text only | Table from the drawing register (needs GA plan numbers per source) | M |
| Appendix B | Certificate register table | Text only | Table from approved lab lines: source · sample · certificate · material | S |
| Appendix C | Table with a link to the source and code | Bullet list (switch `appendix_c_list`) | Table with a "Link" column; documents need a link to a source | M |
| Appendix D | Status table | Fixed list | Small table, probably fixed text | S |
| Appendix E | VSCP table, several pages | Text only | The VSCP is not in James at all (plan → check → result) | L |
| Footer | `Project nr. X \| vessel \| type  page` | Same fields, without the `\|` separators | Add the separators (template) | S |
| File format | Made in Word, saved as ODT | ODT | Ask Rolf: is ODT fine, or does he want .docx? | ? |

## 4. Inputs

**Lab PDFs:** none were sent, so we could not check whether `james/extract.py` reads Rolf's labs (one table, two tables, or scanned). This is still the biggest open risk (CLAUDE.md, Known limits). The report only shows what a certificate *contains*: certificate number, method (PLM, DIN 38414 S20, DIN EN 12766, LC-MS/MS, NEN 5617, ICP-MS) and result.

**Photos:**
- 69 different photos: 47 JPEG and 22 PNG.
- Mostly small: the long side is under 800 px for 49 of them, 800–2000 px for 19, over 2000 px for 1.
- Word renamed them (`image12.jpeg`), so the **original file names are lost**. We cannot test auto-linking by file name (`app/photos.py`, `name_keys`) on this data.
- No HEIC. James refuses HEIC with the message "export as JPG".
- In the report, the link from photo to sample is the caption code (`Overview | MM01`).
- Ask Rolf for a set of original photos straight from the camera or phone, with their real file names.

## 5. Top 10 changes, ranked by how much they would bother Rolf

1. **The Source Record looks different.** Rolf's Source Record is the heart of his report: one table with 10–14 fixed fields, a conclusion and an Overview/Detail photo pair. Ours has other fields and an extra lab table. (L)
2. **Source numbers.** He numbers every source 01–NN once, and that number returns in I-1/2/3, Table 16, the appendices and the restrictions. We use B01 and restart at 1 per table. (M)
3. **Sample code style.** He writes `MM01`, we write `MM-1`, and he uses prefixes we don't know (AF, V, REF, PBB, PBDE, SCCP, PCN). (M)
4. **Missing groups.** He has 15 substance groups (2.3.1–2.3.15), we have 7. Anti-fouling, PBB, PBDE, SCCP, PCN, PAH, PFAS and refrigerants have no section. (L)
5. **Summary tables I-1/I-2/I-3.** Code in the wrong column, threshold text instead of "MM01 – <substance> detected", `m2` instead of `m²`, and no PCHM rows. This is the first table a reader sees. (M)
6. **Old template text.** The 1.2 chapter, remarks 3/12/14, the summary and chapter 4 come from the older template. We need his newest **blank** template. (S once we have it)
7. **Negative and non-lab sources.** He leaves "not detected" out of 2.3, and he has visual, marking and document sources with a status (Confirmed / PCHM) and no lab certificate. James only knows lab lines. (L)
8. **Visible bugs on the first pages.** "Object" instead of the vessel name, the Dutch "Interne autorisatie" and "Titelblad" left in, and the desk text in the wrong chapter. (S)
9. **Tables 15/16 and Appendices A, B, C as tables.** His Table 15 counts sources and his Table 16 lists every source with its B-reference. His appendices are registers (drawings, certificates, documents). Ours are fixed lines or text. (M)
10. **Photo captions.** `Overview | MM01` / `Detail | MM01`, two per source, instead of our F-numbered grid. (M)

Not in the top 10, but large: Appendix E (the VSCP) does not exist in James (L). Condition terms are combined with accessibility (M).

## 6. Open questions for Rolf

1. Is this report built on your **newest template**? Can you send the **blank** version with the placeholders?
2. **`MM01` or `MM-1`?** On 6 November you said `MM-1`; this report uses `MM01`. Which is right?
3. Are **"not detected" samples** left out of the report on purpose? Do they appear anywhere (Appendix B, the VSCP)?
4. **Source numbers:** who gives them, and when? Does the order follow the I-1/I-2/I-3 tables?
5. **Codes:** is `V01` the code for visual and equipment sources (instead of VI/DR/EI)? Are `AF`, `REF`, `PBB`, `PBDE`, `SCCP` and `PCN` your official prefixes? Is `PCB02` meant to be `PBS02`?
6. **Photos:** always exactly two per source (Overview and Detail), or can there be more?
7. **Table 15:** counts per classification, or the Table A materials with quantities? The title says "Table A".
8. **IMO, Flag and Year Built:** your report has none of these rows. Should James leave them out (question 19)?
9. **Desk findings:** your 2.2 has no table and the documents are in Appendix C. Should James drop its 2.2 table (questions 20 and 21)?
10. **Condition / accessibility:** what is your fixed list of terms?
11. **File format:** ODT or Word (.docx)?
12. Could you send **fictional lab certificates as PDF** (each layout your labs use) and **original photos** with their file names?
13. Small things in the sample report. Are these intentional, or should James not copy them?
    - The PFOS code differs between the Source Record and Appendix B.
    - The Table 2 caption has a typo.
    - There are two headings "2.2".
    - "2.3.5" appears twice.
    - The Remarks numbering skips 3 and 12.

## 7. Check with Rolf (does it look real?)

- **The two long Source Record files (Asbestos and PCB)** contain "reference photographs and original analysis". The text says these are transcribed from a 2019 IHM report by another inspection company, for a real offshore installation. They include that company's report number, certificate numbers and original results. The photos in all the Compact files and in the report are the same images. **Real data from a third party: may we use it at all?** Until he answers, we treat these photos as real.
- **About 7 photos** of handwritten sample bags look like real field photos from earlier surveys. Their sample numbers don't exist in the fictional set. This is probably the same source as the point above.
- **The client company** on the cover and in Project Information is not marked "(fictional)", unlike the owner. A company with that name may exist.
- **Rolf's own name** appears as surveyor, TRP, coordinator and in the signature block, and in the files' author fields. That's fine for testing, but it must not go into code, tests, docs or commits.
- Checked and clean:
  - IMO numbers: there is no 7-digit number anywhere.
  - Photo metadata: no GPS, camera or date data in any photo.
  - Faces: none (one hand, not recognisable).
  - Labs: no real accreditation numbers; the text says "no accreditation claimed".
  - Signature field: empty.

**Rules until Rolf confirms in writing:** nothing from `data_from_rolf/` goes into code, tests, docs or commits; the AI provider stays on replay.

## 8. Progress (measured with `tools/compare_structure.py`)

How to measure: export the fictional demo project (every proposed line approved), then
`python3 tools/compare_structure.py <demo export.odt> "data_from_rolf/IHM 26-MV James Discovery.odt"`.
The score counts structure only: headings in order, distinct table header rows, Source Record field labels,
photo caption patterns and the footer pattern. A higher number means closer to Rolf's report. The demo has
fewer sources than Rolf's sample, so 100% is not the goal for every part; the missing lists show what is left.

| Date | Step | Headings | Tables | Source Record fields | Captions | Footer |
| --- | --- | --- | --- | --- | --- | --- |
| 1 Dec 2026 | Baseline (before R3) | 21/94 | 7/20 | 1/19 | 0/2 | 0/1 |
| 1 Dec 2026 | After R3 (first pages) | 21/94 | 7/20 | 1/19 | 0/2 | 1/1 |
| 1 Dec 2026 | After R4–R6 (sources, Source Records, tables) | 35/94 | 8/20 | 12/19 | 2/2 | 1/1 |
| 1 Dec 2026 | After R7 (15 substance groups, appendix titles) | 46/94 | 8/20 | 12/19 | 2/2 | 1/1 |

### Earlier score with a different method (6 Dec, `tools/compare_layout.py`)

On `tasnim/ai` a second structure tool was built on 6 Dec, before the branches were merged. It counts differently
(it skips photo grids and Word body text, and counts headings and tables in another way), so its numbers are **not
comparable** with the table above. Kept for the record only.

| Date | Step | Headings | Tables | Source Record heading | Source Record fields | Photo captions | Footer | Overall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-01 | Baseline, before any change (measured 6 Dec on the code before R3) | 24/44 | 9/17 | 0/1 | 2/19 | 0/3 | 0/1 | 35/85 (41%) |

### Text (wording), added 1 Dec 2026

Structure is not enough: a report can have the right headings and still say different things. `tools/compare_text.py`
compares the sentences per chapter, after turning numbers into `#` and sample codes into `CODE`, so two different
projects can be compared on their fixed wording. Only counts go in this file; `--show` prints the sentences for
reading on your own screen and is never copied here.

| Date | Step | Same | Close | Missing | Extra in James |
| --- | --- | --- | --- | --- | --- |
| 1 Dec 2026 | After R7 | 103/288 | 10 | 175 | 140 |

Per chapter after R7: front pages 51 same / 6 close / 10 missing; chapter 2 32 / 3 / 121; chapter 3 14 / 0 / 0;
chapter 4 0 / 0 / 13; chapter 5 6 / 1 / 7; appendices A–E 0 / 0 / 24.

What the 121 missing sentences in chapter 2 are: about 39 are per-source recommendations and most of the rest are
per-source descriptions, both written by the inspector for that project, so they should not match. 20 are four
standard sentences that Rolf repeats in every substance group (the basis of the assessment, the status of the
findings). Those James could write by itself: a candidate next step (R9), to agree with Rolf. Chapter 4 and the
appendices differ because our template is older than his (R8).
