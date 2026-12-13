# DPIA quick scan and AI impact assessment

James · RVL Asbest · version 13 December 2026 (update: removing and deleting) · Tasnim (James project team) · quick scan, not a full DPIA, and not legal advice

## About this document

**What it is.** A first, short check of the privacy and AI risks of James, the prototype that helps RVL Asbest write its IHM reports. A **DPIA** (Data Protection Impact Assessment) is the risk check the GDPR asks for when processing personal data may be risky. This quick scan shows whether a full DPIA is needed, what James already does, and what RVL still has to decide.

**For whom.** Rolf van Leeuwen (RVL), the coach and the teacher. No knowledge of the code is needed. Each statement points to a file or setting, so a developer can check it. "To confirm with RVL" marks what only RVL can decide.

**Scope.** James as it is on branch `tasnim/ai` on 13 December 2026, hosted on Scaleway. Until now James has only been used with **fictional data** (project rule 6 in `CLAUDE.md`).

**Words used.**
- **Personal data:** any information about an identifiable person, such as a name, or a photo of a face.
- **Processor:** a company that handles personal data for RVL; here Scaleway.
- **EXIF:** hidden data inside a photo file, such as the camera, the time and sometimes the GPS position.
- **Token:** a piece of text of about ¾ of a word; the AI provider bills per token.

## 1. What data, whose, why

| Data | Whose | Where it is stored | Why James needs it |
| --- | --- | --- | --- |
| Name on every decision, upload and change | RVL inspectors and team | Database: `decision.decided_by`, `signoff.signed_by`, `register_log.changed_by`, `photo.uploaded_by`, `document.uploaded_by`, `updated_by` columns (`schema.sql` lines 82, 112, 123, 140, 164, 182, 196, 210). The app refuses an action without a name (`app/server.py` lines 442, 502, 513, 700). | Every link must be approved by a named person, and the log shows who did what (`CLAUDE.md` rules 1 and 5) |
| Login name and password | Everyone with an account | Setting `JAMES_USERS`, in `/etc/james.env` on the server, readable by root only (`app/auth.py` lines 4–6; `docs/hosting-scaleway.md` lines 10, 19). **The passwords are stored as plain text there.** | Only known people may use the online version |
| Names of client and owner, their addresses, contact person, surveyor, technical responsible person, project coordinator | Mostly companies; the contact and staff names are people | Database, project information (`james/store.py` lines 50–53) | These fields go on the title page of the IHM report |
| Name and rank of crew consulted on board | Ship crew (for example a chief engineer) | Database, table `consultation`, column `name_rank` (`schema.sql` line 193) | Section 2.2 of RVL's report lists who was consulted |
| Vessel name, IMO number, location of the survey | The ship owner (a company) | Database, project details (`james/store.py` line 63) | Report title page and to find earlier surveys of the same ship |
| Photos of the survey | Can show people who happened to be in view | Data folder: `<data>/photos/<project>/` (`app/photos.py` line 97). Each photo is saved as a new JPEG, so its EXIF data, including GPS, is not kept (`app/photos.py` lines 66–79). | Source Records in the report need photos |
| Drawings and other documents (PDF, JPG, PNG) | Can hold names (for example on a drawing's title block) | Data folder: `<data>/docs/<project>/<fingerprint>.<ext>`, **stored exactly as received**, so an image drawing keeps its EXIF data (`app/uploads.py` lines 55–71) | Desk research, Appendix C |
| Lab report text | The lab; can include the name of the analyst who signed | Database, `lab_report.raw_text`, plus file name and SHA-256 fingerprint. The PDF itself is **not** kept (`app/server.py` lines 738–750; `schema.sql` lines 43–48). | To read the results and link them |
| A lab PDF without a readable results table | As above | Kept **in full** under `<data>/docs/<project>/` and the inspector is asked "lab report or drawing?" (`app/server.py` line 745) | So the inspector can decide what the file is |
| Failed login attempts per address | The person trying to log in | Only in the server's memory, for one minute; not written to disk (`app/auth.py` lines 59–83) | To slow down password guessing |
| AI usage record | Nobody | Server log and saved test runs: time, model, prompt fingerprint and length, tokens, cost. **Never the prompt text, the answer or the key** (`ai/james_ai/client_scaleway.py`) | To know and limit what the AI costs |

`<data>` is the setting `JAMES_DATA_DIR`, otherwise the folder of the database file (`app/photos.py` lines 35–41). On the server this is `/var/lib/james` (`docs/hosting-scaleway.md` line 10). Whether the web server (Caddy) keeps IP addresses in its log: **to confirm (Ivan).**

## 2. Data flow

<!-- To render the picture again after changing the diagram: paste the code below into https://mermaid.live, export it as PNG and save it as docs/report/img/05-data-flow.png. -->

```mermaid
%% png: img/05-data-flow.png
flowchart TD
  A["1 Upload<br/>lab PDF, photos, drawings"] --> B["2 Extract<br/>text read from the PDF"]
  B --> C["3 Rules<br/>link each lab line to a sample"]
  C -- "only lines the rules cannot settle" --> D["4 AI at Scaleway, Paris<br/>sample list + unclear lab lines"]
  C -- "settled lines" --> E["5 Inspector<br/>approves, corrects or rejects every link"]
  D -- "a proposal only" --> E
  E --> F["6 Report<br/>.odt with approved lines only"]
  A -.-> G[("Server in Amsterdam<br/>database, photos, kept files")]
  E -.-> G
```

What passes at each step:

1. **Upload.** The inspector's browser sends the files to the server in Amsterdam, over HTTPS (`docs/hosting-scaleway.md` line 9). Photos are re-saved without EXIF; drawings are stored as received.
2. **Extract.** The server reads the text of the lab PDF in a temporary folder and deletes that folder. It keeps the text, the file name and a fingerprint (`app/server.py` lines 738–750).
3. **Rules.** The fixed rules link each lab line to a sample code from the project's sample list. This happens on the server; nothing leaves it.
4. **AI.** Only when the provider is set to Scaleway (`JAMES_AI_PROVIDER=scaleway`; the default is `replay`, which sends nothing). Only for the lines the rules cannot settle. Per call James sends **the project's sample list** (code, location, material, colour/notes) and **the unclear lab lines** (lab ID, description, result) (`app/server.py` lines 215–224; `ai/james_ai/ai_step.py`, `build_prompt`). No inspector, client, crew or vessel name is sent, and no project number. Words typed by hand into location or notes go along as typed.
5. **Inspector.** The AI's answer is a proposal. The inspector sees it with its reason and approves, corrects or rejects it, under their own name. Nothing goes into the report without that.
6. **Report.** The .odt report is built from approved lines only. RVL sends it to its client, as today.

## 3. Lawful basis and purpose

Under the GDPR, RVL needs a lawful basis for each kind of personal data. **This is RVL's choice: to confirm with RVL.** The likely options:

| Data | Possible basis | Note |
| --- | --- | --- |
| Inspector and team names, login | **Legitimate interest** (accountability: who approved what) or the employment contract | Staff should be told that every decision is logged with their name |
| Client, owner and contact names | **Contract** with the client (the survey assignment) | The same data RVL already puts in its reports today |
| Crew names in the consultation table | **Legitimate interest** (showing who was consulted, as the IHM method expects) | Ask whether a rank alone would do |
| People who happen to be in a photo | **Legitimate interest**, kept to a minimum | Better: take photos without people |

**Purpose:** writing IHM and hazardous-material reports for RVL's clients, and showing how each result was linked and approved. James should not use the data for anything else, for example to train an AI model. The AI provider's terms on this: **to confirm with RVL** when the RVL account is opened (see section 6).

## 4. EU AI Act

**Source:** the official consolidated text of Regulation (EU) 2024/1689 on EUR-Lex, version "02024R1689 — EN — 27.07.2026", which includes the amendments of Regulation (EU) 2026/1744 (OJ L 1744, 24.7.2026). EUR-Lex notes that a consolidated text "has no legal effect"; the Official Journal is authentic. Below is our assessment, step by step.

**Who is who (to confirm).**

| Role in the Act | Who | Why |
| --- | --- | --- |
| **Deployer** ("a natural or legal person ... using an AI system under its authority", Art. 3(4)) | RVL Asbest | RVL uses James in its own work |
| **Provider** of James ("develops an AI system ... and ... puts the AI system into service under its own name", Art. 3(3)) | The student team now; RVL once it takes James over under its own name | To confirm at handover |
| **Provider of the model** | Mistral AI (makes the model `mistral-small-3.2-24b-instruct-2506`), offered by Scaleway | Its own duties as a model provider are not RVL's |

**(a) A prohibited practice (Art. 5)?** No. Article 5 forbids, among other things, manipulation, exploiting vulnerable people, social scoring, predicting crime from profiling, scraping faces, emotion recognition at work or school, biometric categorisation by sensitive traits, and real-time biometric identification by the police. James does none of these: it links lab results to sample codes.

**(b) High-risk (Art. 6)?**
- *Annex III* lists eight areas: biometrics; critical infrastructure; education; employment; essential services; law enforcement; migration; justice and democracy. The closest is area 2, but that covers "safety components in the management and operation of critical digital infrastructure, road traffic, or in the supply of water, gas, heating or electricity". A report about hazardous materials on a ship is none of these. James also does no profiling of people. In our assessment **James is not an Annex III system.**
- *Annex I* lists product laws. It includes Directive 2014/90/EU on **marine equipment** (Section B, point 16), which is why this point needs care for a ship tool. Article 6(1) makes an AI system high-risk only when it is a safety component of, or is itself, such a product, **and** that product needs a third-party conformity check. James is office software that helps write a report after the survey. It is not ship equipment and not part of one. In our assessment **Article 6(1) does not apply.**
- Dates, for completeness (Art. 113): the Annex III obligations apply from **2 December 2027**, those for Annex I products from **2 August 2028**. They do not apply to James in our assessment.

**(c) Transparency (Art. 50)?**
- Art. 50(1) is about AI systems "intended to interact directly with natural persons". James does not chat with anyone; inspectors work with proposals that are marked as such.
- Art. 50(2) asks providers of systems that generate synthetic text to mark that output as machine-generated. James's AI produces only a short proposal (a sample code and a reason) inside the tool; the report text comes from RVL's template and approved data. Art. 50(2) also does not apply where a system performs "an assistive function for standard editing or do[es] not substantially alter the input data". In our assessment Art. 50 brings **no obligations** for James, but this is the point we are least sure of: **to confirm.**
- Art. 50(4) (deep fakes, and text published to inform the public) does not fit James.

**(d) AI literacy (Art. 4).** Checked in the official consolidated text. Article 4(1) still places a duty on both providers and deployers: they "shall take measures to support the development of AI literacy of their staff and other persons dealing with the operation and use of AI systems on their behalf", taking into account their knowledge, the context and the people affected. The amendment added: "This obligation does not require providers or deployers to guarantee any specific level of AI literacy of any individual." Article 4(2) says the Commission and Member States support this, especially for SMEs; 4(3) lets the AI Board adopt recommendations. Article 4 is in Chapter I, which applies from 2 February 2025 (Art. 113(a)). **So RVL, as deployer, must take measures so its inspectors understand what the AI does and does not do.** The user manual and the practice review (section 5, R2) are a start.

**Conclusion (our assessment, to confirm).** No prohibited practice, and no high-risk or transparency obligations apply to James (often called minimal risk). The duty that does apply is **AI literacy (Art. 4)**, for RVL and for whoever provides James.

**Human-in-the-loop in James.** The design keeps a person in charge of every link:
- **Named approval per link.** Every decision carries the inspector's name and time; without a name the action is refused (`app/server.py` line 442).
- **No auto-approve.** Even a "certain" proposal waits for a click; the report needs a decision on every lab line before it can be signed (`james/store.py` line 721).
- **"No link" when unsure.** Missing or conflicting evidence, an unknown sample code, or an AI answer that breaks the format all become "no link" with a reason (`CLAUDE.md` rules 2–4; `ai/james_ai/ai_step.py`, `propose`).
- **Old decisions stay visible.** A changed decision is added, not overwritten (`schema.sql` line 77, append-only).

## 5. Risks

Likelihood and impact are our estimate: Low, Medium or High. "Still needed" lists what James or RVL does not do yet.

| # | Risk | Likelihood | Impact | Already in James (where) | Still needed |
| --- | --- | --- | --- | --- | --- |
| R1 | **A convincing wrong link:** a result ends up with the wrong sample and the inspector does not notice | Medium | High | Rules first, AI second (`ai/james_ai/hybrid.py`); "no link" when unsure; a proposed code must exist in the sample list (`ai/james_ai/contract.py`); link check before signing (`app/server.py`, `link_check`); target zero wrong links in every test run | Test on real (anonymised) lab reports; a check that a result fits the test (to build) |
| R2 | **Over-trust in the AI (automation bias):** inspectors click "approve" without reading | Medium | High | Labels "certain / to check / no link" with the reason on every line; no auto-approve; practice review with deliberately wrong proposals and a score (`app/server.py`, `practice_score`) | AI literacy for inspectors (Art. 4): a short training and the user manual; check now and then how long approvals take |
| R3 | **Personal data sent to the AI** | Low | Medium | Only the sample list and unclear lab lines are sent, no name fields (`app/server.py` lines 215–224); AI off by default (`JAMES_AI_PROVIDER=replay`); model in the EU (Paris); usage log without text; fictional data only so far | A hint in the app not to type names in location or notes; a processor agreement (R8); RVL's decision on real data |
| R4 | **The AI key leaks** | Low | Medium | Key only in the environment, `/etc/james.env` readable by root only; hidden in error messages (`client_scaleway.py`, `_redact`); tests prove it is never in a usage record (`tests/test_client_scaleway.py`) | Key on RVL's own account; replace the key at handover and delete the old one (`docs/hosting-scaleway.md` line 36) |
| R5 | **AI cost runs away** (a bug, a loop, or a leaked key) | Low | Medium | Hard limits: 300 calls and 400,000 tokens a day, 40 calls a minute (`client_scaleway.py`, settings `JAMES_AI_DAILY_*`); every test run saves its cost (`ai/james_ai/compare.py`, `usage_fields`) | A budget alert in the Scaleway console of the RVL account (the limits do not stop a leaked key used elsewhere: `docs/hosting-scaleway.md` line 27) |
| R6 | **Photos with faces or GPS** | Medium | Medium | Photos are saved again as new files, so EXIF and GPS are dropped (`app/photos.py` lines 66–79) | **Drawings in JPG or PNG keep their EXIF, GPS included** (`app/uploads.py` line 63): strip it too, **owner: Ivan**. Instruction to inspectors: no people in photos |
| R7 | **Data kept with no end date**, including full PDFs that could not be read | Medium (was High) | Medium | Readable lab PDFs are not kept, only their text and fingerprint. **Since 13 Dec:** an inspector can remove a photo, document, lab report, sample or source, and delete a whole project with all its files; one line per deleted project stays (number, who, when, counts). See section 8 | RVL still sets the retention periods (section 6): there is no automatic deletion after a period. Backups are outside James (section 8) |
| R8 | **Scaleway as a processor without an agreement** on an RVL-owned account | High (today) | Medium | Hosting and AI in the EU (Amsterdam and Paris) | RVL opens its own Scaleway account, accepts Scaleway's data processing agreement under RVL's name, and moves server and key there |
| R9 | **The GitHub repository is public:** anything committed by mistake (real data, a key, Rolf's files) is visible to anyone | Medium | High | `.gitignore` keeps out `data_from_rolf/`, `data_from_rolf*.zip`, `/data/` and `/photos/` (lines 13–18); keys only in the environment; a scan for keys and Rolf's data before each commit (done by hand on 6 Dec 2026) | Make the repository private, or add an automatic check before every push |
| R10 | **Passwords stored as plain text** in `JAMES_USERS` | Low | High | File readable by root only; password compared in constant time (`app/auth.py` lines 77–79); 5 wrong passwords within a minute from one address make **that address** wait (a limit per address, not an account lock-out: `app/auth.py` lines 27–28, 66–83); signed session cookie that expires after 12 hours (line 26) | Store only a hash of each password, **owner: Ivan**; remove accounts of people who leave |
| R11 | **Names of crew and contact persons** stored without those people knowing | Medium | Low | Only what RVL's report already contains (`schema.sql` line 193; `james/store.py` lines 50–53) | RVL's privacy notice covers it; the retention period (R7) applies to it too |

## 6. Open decisions for Rolf

1. **Retention period.** How long does RVL keep a project in James (data, photos, kept files)? Is it the same as for the report itself? James can now delete a project by hand (section 8); deleting automatically after a period needs this decision first.
   - **Retention period for signed reports.** Must RVL keep a signed IHM report for a legal or contractual period? James allows deleting a project with a signed report (with a warning to keep the exported .odt first).
   - **The list of deleted projects** keeps one line per project (number, who, when, counts) without an end date. How long should that list be kept?
   - **Backups** (to confirm with Ivan): how long are backups and Scaleway snapshots kept? A deleted project is removed from James at once, and from backups only when they expire after that period.
2. **Real (anonymised) data.** May James be tested with real lab reports, and if so: anonymised how, with the AI on or off? Until then: fictional data only.
3. **An RVL-owned Scaleway account and a processor agreement.** RVL opens the account, accepts Scaleway's data processing agreement in its own name, and the server and AI key move there. Also: does RVL want a budget alert, and at what amount?
4. **The third-party photos in the test data.** Two Source Record files in the test data Rolf sent contain photos and results from another company's 2019 report on a real installation. May we use them at all? Until Rolf answers, we do not.
5. **Accounts.** Who may log in, and who removes an account when someone leaves?
6. **Lawful basis** (section 3) and whether a **full DPIA** is needed once real data is used.
7. **Correcting a signed report.** A signed report is locked in James: no unsign, no new version. How should a mistake found after signing be corrected (a new report version, a correction letter, something else)? Until then James says "not possible in James yet: ask the team".

## 7. How each risk led to a design choice

This table shows that the risks were not only listed, but shaped how James was built.

| Risk | Design choice | Where |
| --- | --- | --- |
| R1 wrong link | Rules first, the AI only for what the rules cannot settle; "no link" when unsure; a code must exist in the sample list | `ai/james_ai/hybrid.py`, `ai/james_ai/contract.py`, `CLAUDE.md` rules 2–4 |
| R1 wrong link | A link check: while it finds an error, the downloaded report stays marked DRAFT, even after signing | `app/server.py`, `link_check`, `export` |
| R2 over-trust | Every link needs a named click; "certain" is still a proposal; a practice review with planted errors | `app/server.py` lines 438–470, `practice_score` |
| R3 data to the AI | The prompt has only two slots: sample list and lab lines; no name fields can reach it | `ai/prompts/*.txt` (`{{REGISTER}}`, `{{LINES}}`), `app/server.py` lines 215–224 |
| R3 data to the AI | AI off by default; an EU provider (Scaleway) chosen over the earlier US one (Groq) | `JAMES_AI_PROVIDER=replay`; Ivan's commit "Add Scaleway AI client (EU, Paris)" of 30 Nov 2026; `docs/decisions.md`, 6 Dec 2026 |
| R4 key leak | Key only from the environment; hidden in errors; never in a usage record | `client_scaleway.py`; `tests/test_client_scaleway.py` |
| R5 cost | A hard spending guard in code; every run saves calls, tokens and euro cost | `client_scaleway.py` (`_Budget`), `compare.py` (`usage_fields`) |
| R6 GPS in photos | Photos re-saved as new files without EXIF | `app/photos.py` lines 66–79 |
| R7 data kept | A readable lab PDF is not stored, only its text and fingerprint | `app/server.py` (`process_pdf`) |
| R7 data kept | Remove an item (with a reason, logged) or delete a whole project with its files; nothing of a deleted project stays except one line in the deleted-projects list | `james/store.py` (`remove_*`, `delete_project`), `app/server.py` (`/api/remove`, `/api/project-delete`); `app/test_remove.py` |
| R9 public repository | Data from Rolf and uploaded files can never be committed | `.gitignore` lines 13–18 |
| R10 password guessing | A limit per address and a 12-hour signed session | `app/auth.py` |
| All | Every decision and change is logged, append-only, so it can be checked later | `schema.sql` (`decision`, `register_log`, `signoff`) |

**Gaps found by this scan, not fixed here:** EXIF in image drawings (R6) and plain-text passwords (R10), both **owner: Ivan** and logged in `docs/decisions.md` as "Ivan: to review"; no retention periods yet (R7, deletion by hand now exists); a public repository (R9).

## 8. Removing and deleting (update of 13 December 2026)

Rolf asked for a way to remove mistakes and delete test projects. This closes part of R7.

**What an inspector can do now.** Every action needs a named inspector; one line goes into the project log (who, when, what, and the reason if one is given), never the content of a file.

| Action | What goes | What stays |
| --- | --- | --- |
| Remove a photo or document | the row and its file | the log line; desk findings keep their text |
| Remove a lab report without decisions | the report and its lines | the log line |
| Remove a lab report with decisions | hidden from every screen and the report | its lines and decisions (approvals withdrawn by a new logged decision), until the project is deleted |
| Remove a sample or source | the row; its photos are unlinked, not deleted | the log line; the code or number is never reused |
| Delete a project (typed project number) | every row and every file of the project, at once | one line in the deleted-projects list: number, who, when, counts, had a signed report |

**Protected.** Anything that is part of a signed report cannot be removed; correcting a signed report is an open question (section 6, item 7).

**Where else project data can be** (checked 13 December 2026):
- **Exported reports (.odt):** made in memory at download, never stored on the server. Copies people downloaded are on their own computers: outside James.
- **Temporary files** while reading a PDF: deleted right after reading.
- **AI usage file and usage log:** only dates, counts, tokens and a fingerprint; no names, no text, no report number.
- **Server log:** request logging is switched off; only a crash writes program lines.
- **Backups:** `deploy/scaleway/backup.sh` copies everything to the computer of whoever runs it; Scaleway snapshots are not switched on yet. **A deleted project is removed from James at once, and from backups when they expire after a period still to be set (to confirm with Ivan).**
