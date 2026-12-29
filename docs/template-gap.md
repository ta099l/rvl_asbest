# Rolf's IHM templates versus James: gap list (chunk E)

Date: 29 December 2026 · Docs only, no code changed · Tasnim (with Claude Code)

**What was compared.** Rolf's two templates (`templates/ihm-en.odt`, `templates/ihm-nl.odt`, kept out of Git) against what James exports today for the **fictional demo ship J-26-014** (every proposed lab line approved, the rest rejected; no signature), in English and in Dutch.

**What this file holds.** Structure only: section titles, column names, placeholder names and short terms. No paragraphs from the templates are copied. The earlier comparison with Rolf's finished sample report is in [real-report-gap.md](real-report-gap.md) (1 Dec); it is not repeated here.

**Rolf's test project 26-TEST-01.** Not yet received (Ivan exports it). When it arrives, it is run locally outside the repo (as for chunk B4) and its gaps are added in the column "26-TEST-01" below. Until then that column says *pending*.

**The four kinds of gap.**

| Kind | Meaning | Who fills it |
|---|---|---|
| **Fixed** | The template's own text; it stays as it is. | Nobody (Rolf edits the template) |
| **Data** | James already has the facts (project, samples, sources, results, restrictions, documents). Only filling. | James |
| **Not collected** | James has no field for it yet (VSCP rows, accreditation certificates). | A new input first |
| **Inspector** | A judgement: conclusions, recommendations, scope decisions. | The inspector. James may only offer a draft marked "to be checked by the inspector", or a clear blank; never text that reads as a final judgement. |

## 1. Scores (to show progress later)

Measured with a script in the scratchpad (not in the repo) on the demo export.

| Score | EN | NL | What it means |
|---|---|---|---|
| **Placeholders left untouched** | **0 / 62** (+ 0 / 2 in header/footer) | **0 / 55** (+ 0 / 3) | James replaces every `<placeholder>`. This score is already at its best, so it cannot show further progress. |
| **Placeholders answered only with "–" or "to be filled in"** | **13 / 62** | **13 / 55** | The useful score. EN: `validuntil`, the 3 consultation fields (`consultation`, `nameandrank`, `consultationresults`), and the 9 VSCP fields (`zone`, `system`, `component`, `suspected_hazardous_material`, `document_reference`, `check_procedure`, `sample_or_source_reference`, `result`, `notes`). NL: the same 13. The script first gave NL 4, because the NL VSCP table has a second header row in English; counted by hand, the 9 VSCP fields are blank too. |

**After the E-fix (29 Dec):** still **13 / 62** and **13 / 55** without data. The script now counts EN 12 dash-only, because the VSCP "Zone" cell holds the sentence "No sampling plan rows recorded." That is an explanation, not data, so it is counted with the 13. The E-fix made the export honest (no wrong rows, no wrong note); it added no new data.

The other placeholders get real data (26 EN, 34 NL), sit in tables James rebuilds in Rolf's layout (Source Records, lab tables, Tables 15 and 16), or are text placeholders that James fills (`vessel_name`, `surveyfindings`, `additionalremarks`, `source_number`).

## 2. Section by section

EN and NL titles are given where they differ. "Demo now" is what the demo export shows.

| # | Section (EN / NL) | Template expects | Demo now | Missing | Kind | 26-TEST-01 |
|---|---|---|---|---|---|---|
| 1 | Cover, header and footer (`<Vessel>`, `<Type>`, NL also `<Schip>`) | Vessel name and type | Filled | – | Data | pending |
| 2 | Project Information (16 rows) and signature block | Project facts; Date and Signature lines | 15 of 16 rows filled. "Report Valid Until" / "Rapport geldig tot, indien van toepassing" is "–". Date and Signature are blank. | Valid-until rule; the signature is wet or digital | Inspector (valid until: ask Rolf); signature: by design | pending |
| 3 | Summary / Samenvatting: fixed text, "Survey Findings" / "Onderzoeksbevindingen", "Notes" / "Aanvullende opmerkingen" | Fixed text, a findings sentence, notes | Findings: one sentence James composes from approved data. Notes: the prototype line, ending in "Fictitious data." / "Fictieve gegevens.". **E-fix: the note now shows unless the project holds real data, which can only be set while the server's real-data switch is on (it stays off).** | The project-specific summary (see 4.1). | Data (findings) + Inspector (summary) | pending |
| 4 | Summary of Identified Hazardous Materials: I-1, I-2, I-3 | One row per item: No., application, location, materials, quantity, remarks | One row per source, all substances, quantity once (R5, chunks B and C). An empty list says "None identified in approved results". | The empty-list text still claims "none" without saying what was investigated (compare chunk D) | Data | pending |
| 5 | Remarks 1–14 / Opmerkingen 1–14 (estimated quantities, asbestos, scope, Part II/III, thresholds, paints, anti-fouling, PCHM, equipment, heavy metals/XRF, safety, offshore, gaskets, accuracy) | Fixed explanatory items | Kept as in the template | Rolf's sample report drops items 3, 12 and 14 (real-report-gap.md). Which items apply is a project choice. | Fixed + Inspector (which items) | pending |
| 6 | Table of contents / Inhoudsopgave | The list of sections | EN: matches. **NL: the table of contents is in English** and lists the EN titles, not the Dutch ones. | A Dutch table of contents in the NL template | Fixed (template) | pending |
| 7 | 1 Introduction / 1 Inleiding; **NL only: 1.1 Applicable legislation (international, European, Dutch)**; 1.2 Hazardous materials (asbestos, PCB, ODS, TBT, PFOS); Terminology | Fixed text and a term table | Kept as in the template | – (EN has no 1.1: see section 3) | Fixed | pending |
| 8 | 2.1 Investigation Method, with the table Consultation · Name & Rank · Results / Overleg met · Naam en functie · Bevindingen | Fixed text + one row per consultation | Table "– – –": the demo has no consultation rows. James has a consultation table in the app (2.2 input). | Rows for the demo; the "Results" column is the inspector's text | Data (who, when) + Inspector (results) | pending |
| 9 | 2.2 Desk Research / 2.2 Vooronderzoek en overleg | Fixed text; what was reviewed and found | Fixed text only. The desk-findings table is off (`desk_findings_table: false`, as in Rolf's sample). The filed documents are listed in Appendix C. | A project-specific line: which documents were reviewed and what they showed | Data (documents) + Inspector (what they showed) | pending |
| 10 | 2.3 Visual Inspection & Sample Analysis Results; Sample Identification Key; Additional codes | Fixed text and two code tables | Kept, plus the chunk D explanation lines ("Not investigated: …", "Not identified: …") when used | – | Fixed + Data | pending |
| 11 | 2.3.1–2.3.7 (template) and 2.3.8–2.3.15 (Rolf's layout, R7): sample table, Source Record, lab table (with a Remarks column), photos | Per section its samples, records, lab results and photos | One Source Record per source with fields, photos and lab rows (R5–R7, chunks A–D). Status lines "not identified" / "not investigated" per substance (chunk D). **Correction (29 Dec):** there is no "Remarks" paragraph per section in the templates; the "Remarks" counted earlier was the lab table's column header. What was lost was the **lab's own remark** on a lab line. **E-fix:** it is shown as "Laboratory remarks" / "Opmerkingen laboratorium" in the Source Record, only when there is one. | The record's "Conclusions and Recommendations" is James's sentence from the finding ("This concerns Asbestos: detected.") | Data (records, lab remarks) + Inspector (conclusions per source) | pending |
| 12 | 3.1 General / 3.2 Constructional inaccessibility / 3.3 Locations not inspected (NL: "Constructieve en technische beperkingen", "Niet-geïnventariseerde locaties") | Fixed text | Kept as in the template | Project-specific limits (vessel in service, areas outside the agreed scope) | Fixed + Inspector | pending |
| 13 | Table – Survey Restrictions and Inaccessible Locations / Tabel – Onderzoeksbeperkingen | One row per restriction | Filled: R01 … from not-sampled and partly accessible sources | – | Data | pending |
| 14 | 4 Safety and Health; 4.1 health hazards (asbestos, PCB; **NL also "Blootstelling aan gevaarlijke stoffen"**) | Fixed text | Kept as in the template | – | Fixed | pending |
| 15 | 5.1 Conclusions / Conclusies, with `<vessel_name>` | Fixed text + vessel name | Fixed text, vessel name filled | The project-specific conclusion (see 4.4). **NL: three body paragraphs of 5.1 are styled as headings** in the template. | Fixed + Inspector | pending |
| 16 | Table 15 – Part I Table A; Table 16 – Part I Table B | Fixed lines with quantity and unit | Rebuilt as in Rolf's sample: Table 15 counts per classification; Table 16 one row per source and B line (chunk B); total sentence. Empty Table 16 text from chunk D. | Table B numbering: question 9 | Data | pending |
| 17 | 5.2 Recommendations / Aanbevelingen | Fixed text | Kept as in the template | Project-specific recommendations (see 4.4) | Fixed + Inspector | pending |
| 18 | Appendix A – Locations (drawings) / Bijlage A | Deck plans with sample points | A drawing register (drawing reference → areas, sources) | The drawings themselves are not inserted | Data (register) + Not collected (marked-up plans) | pending |
| 19 | Appendix B – Certificates / Bijlage B – Laboratoriumcertificaten | Lab certificates | A certificate register (source, sample, certificate, tests) | The certificate PDFs are not attached (uploaded lab PDFs are kept, not inserted) | Data | pending |
| 20 | Appendix C – Desk research / Bijlage C – Vooronderzoek | Desk documents | A list of filed documents | – | Data | pending |
| 21 | Appendix D – Accreditation and certification certificates | Personnel, lab and contractor certificates | The template text only | Company documents, the same for every project | Not collected | pending |
| 22 | Appendix E – VSCP (Zone · System · Component · Material to Check · Document Reference · Check Procedure · Analysis/Source Reference · Result · Notes) | The visual/sampling check plan, one row per check | Before the E-fix: all 9 columns "–" and the Component cell said "None identified in approved results". Worse: the code took the VSCP for the I-3 list (both have `<component>`), so **with I-3 sources the VSCP listed them as planned checks**. **E-fix:** the VSCP is recognised first; an empty one has one row "No sampling plan rows recorded." / "Geen regels in het bemonsteringsplan vastgelegd." (TO CONFIRM BY ROLF), and the spare dash row is gone. **NL: a second header row in English.** | The VSCP rows (planned before the survey) | Not collected (plan) + Data (result and source reference, once linked) | pending |

## 3. Where EN and NL differ (question for Rolf: which template leads?)

| Item | EN | NL |
|---|---|---|
| Headings / tables / placeholders | 35 / 43 / 62 | 57 / 37 / 55 |
| 1.1 Applicable legislation (international, European, Dutch) | missing | present |
| 2.2 title | "Desk Research" (and a second title "Results Client/Manager Consultation and Desk Research") | "Vooronderzoek en overleg" |
| 4.1 exposure part | missing | "Blootstelling aan gevaarlijke stoffen" |
| Remarks 1–14 | plain paragraphs | real headings (they enter the table of contents) |
| Table of contents | matches the body | **in English**, does not match the Dutch body |
| 5.1 | normal paragraphs | three paragraphs styled as headings |
| VSCP table | one header row | a Dutch and an **English** header row |
| Some tables in the NL template | – | still have English headers (for example the I-3 table "No. · Structural Component · …", a lab table "Sample Number · Certificate Number · …") |
| "Remarks" label | English | twice still "Remarks" instead of "Opmerkingen" |
| Header placeholders | `<Vessel>`, `<Type>` | also `<Schip>` |

James copes with both (it finds sections by number, not by title). But a report in one language should not carry the other language's leftovers, and the two templates should hold the same sections.

## 4. Focus for chunk F: what James could safely write

Chunk F writes nothing before this list is agreed. **Rule for every item:** a draft starts with "Draft – to be checked by the inspector" / "Concept – te controleren door de inspecteur" and stays a draft until the inspector edits or confirms it; signing waits for that (like the IHM part in chunk C). Where James has too little to go on, it leaves a **clear blank** ("To be completed by the inspector" / "In te vullen door de inspecteur"), never a guess.

### 4.1 Summary (Samenvatting)

- **James has:** counts per classification (Table 15), the substances identified per group, PCHM sources, restrictions, survey period, vessel, the not-investigated substances (chunk D).
- **Safe offer:** a **draft** of 3–5 factual sentences built only from those counts ("During the survey of <vessel> (<period>), N sources were recorded: X confirmed, Y PCHM. Hazardous materials were identified in: asbestos (n), lead (n). Not investigated: …"). No words about risk, urgency or condition.
- **Inspector only:** the overall assessment and anything about what the owner should do.

### 4.2 Preliminary study (2.2 Desk research / Vooronderzoek en overleg, with 2.1 consultation)

- **James has:** the consultation rows (who, role, date), the filed documents (Appendix C) and the desk findings, as far as the inspector entered them.
- **Safe offer:** a **draft** list: "Consulted: <name>, <role> (<date>). Documents reviewed: <list>." Nothing about what they showed.
- **Inspector only:** the results of the consultation and the conclusions of the desk research. Leave a **clear blank** for these.

### 4.3 Limitations (3)

- **James has:** the restrictions (R01 …) and their reasons, not-sampled sources, the not-investigated substances.
- **Safe offer:** a **draft** paragraph that only points to facts already in the report: "N locations could not be inspected or sampled (see the restrictions table). The following substances were not investigated: …". The fixed 3.1–3.3 text stays.
- **Inspector only:** the agreed scope, areas outside it and the reasons. Leave a **clear blank** for "Scope of this survey".

### 4.4 Conclusions and recommendations (5.1, 5.2, and "Conclusions and Recommendations" per Source Record)

- **James has:** what was found where, quantities, condition (where entered), PCHM sources, restrictions.
- **Safe offer, conclusions:** a **draft** that restates the facts per group (sources, substances, quantities) and points to Tables 15 and 16.
- **Safe offer, recommendations:** **only a list of open facts** (draft), never advice: "PCHM sources still to sample: …", "Sources recorded with condition 'damaged': …". The template's fixed 5.2 text stays.
- **Inspector only:** every recommendation, the per-source conclusion and the per-section remarks (row 11). Today James writes a per-source sentence ("This concerns Asbestos: detected."); F should mark it as a draft as well.

## 5. Ranked gaps (what would bother Rolf most)

| Rank | Gap | Why it matters | Kind | Cost |
|---|---|---|---|---|
| 1 | ~~The Notes line says "Fictitious data." on every report (row 3)~~ | **Done (E-fix):** shown unless the project is real, and real is refused while the switch is off | Data | Done |
| 2 | Summary, conclusions and recommendations are not project-specific (rows 3, 15, 17) | Rolf asked for it (point 3 of his mail) | Inspector + Data | Chunk F, medium |
| 3 | The per-source conclusion is James's sentence (row 11). ~~Per-section Remarks dropped~~: not a gap (it was the lab table's column header); the lab's own remark is now shown (E-fix). | The inspector's own conclusion per source | Inspector | Small to medium (chunk F) |
| 4 | VSCP (Appendix E) has no rows (row 22). The wrong I-3 rows and the "None identified" text are fixed (E-fix). | An appendix without content | Not collected | Medium (new input) |
| 5 | The NL template's own leftovers: English table of contents, English table headers, headings in 5.1 (section 3) | A Dutch report with English parts | Fixed (template) | Rolf's choice; small for us after his answer |
| 6 | Certificates and drawings not inserted in Appendices A and B (rows 18, 19) | The appendices are registers, not documents | Data | Medium |
| 7 | The empty Part I list says "None identified in approved results" (row 4) | Same issue as chunk D | Data | Small |
| 8 | 2.1 consultation and 2.2 desk research stay generic (rows 8, 9) | Part of Rolf's "preliminary study" point | Data + Inspector | Chunk F, small |
| 9 | Remarks 1–14: which items apply (row 5) | Rolf's sample drops three | Inspector | Small, needs his answer |
| 10 | Report Valid Until (row 2); Appendix D (row 21) | Blank or template text | Inspector / Not collected | Small, needs his answer |

## 6. One-page summary for Rolf

*(Can be attached as it is. Fictional demo data only; no content from your files is copied.)*

**What we did.** We compared your English and Dutch IHM templates section by section with what James fills in today, using our fictional demo ship.

**Score.**
- James replaces every placeholder: none is left untouched (EN 0 of 62, NL 0 of 55).
- 13 placeholders in each language still get only a dash: report valid until, the three consultation fields, and the nine VSCP fields.

**Done since 1 December.**
- R5–R7: the report is built per source, as in your sample report: Source Records, Part I one row per source, Tables 15 and 16, restrictions, Appendices A–C, and your 15 substance groups.
- A: several tests of one sample (for example HM-1 with Pb, Cd, Cr and Cr(VI)) are linked. Each line is still approved separately.
- B: a quantity is counted once per Table B line. Cadmium and chromium-6 now appear in Table 16. Total chromium is shown but never listed.
- C: I-1 / I-2 / I-3 is decided from what the material is attached to (flange gaskets I-2). When James is not sure, the inspector confirms it before signing.
- D: "not investigated" is no longer written as "not found". In your terms: identified / not identified / not investigated (aangetroffen / niet aangetroffen / niet onderzocht).
- Small fixes: the lab's own remarks appear in the Source Record; Appendix E no longer shows wrong rows; "Fictitious data." stays on every report until real data is allowed.

**Top gaps.**
1. The summary, conclusions and recommendations are still your fixed text. Next we want to offer drafts built only from the facts in the report, always marked "to be checked by the inspector", with signing waiting until the inspector confirms them.
2. The conclusion per source needs the inspector's own text.
3. Appendix E (VSCP) is empty: James does not record the check plan yet. (Already fixed: it no longer shows wrong rows, and it says that no plan rows were recorded.)
4. Certificates and drawings are listed, not attached.

**Questions for you.**
1. **Which template leads, EN or NL?** They differ: NL has 1.1 legislation and an exposure part in 4.1. The NL template still has an English table of contents and some English table headers.
2. Should James draft the summary, conclusions and recommendations from the report's facts (always marked as a draft for the inspector), or leave them blank for the inspector?
3. Which of Remarks 1–14 apply to every report? Your sample drops 3, 12 and 14.
4. How is "Report Valid Until" set, and is Appendix D the same set of certificates for every report?
5. Should James record the VSCP (Appendix E), or is it made outside James?
6. Questions 6–11 from our list (Table B lines, Part I rows, total chromium, Table B numbering, I-2/I-3 by room, the "not investigated" wording).
