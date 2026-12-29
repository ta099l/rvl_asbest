# Decisions

One entry per decision: date, what, why, who agreed.

## 2026-10-26: Contract v1 for request and response (PROPOSED, waiting for Ivan)

- **What:** the request and response formats in `contract/` (schemas plus examples). The response is an object `{"proposals": [...]}`, not a bare list. Any broken answer turns every row into no link; a broken request raises an error.
- **Why:** an object can get new fields later without breaking the app. All-or-nothing rejection follows safety rule 4: a partly broken answer is not trusted for any line. Strict codes (exact spelling, must be in the register) follow rule 3.
- **Open point:** the v1 prompt (`ai/prompts/_output_format.txt`) still asks the model for a bare list, which this contract rejects. To be settled in Chunk 5 as a recorded prompt change, so v1 stays unchanged as the baseline for Appendix A.
- **Agreed by:** Tasnim (proposed). Ivan: not yet.

## 2026-10-26: Typed codes in the rule-based linker

- **What:** codes are read as prefix + number (`PBS 03` = `PBS3` = `PBS03`; `M12` is not `HM12`). Two new no-link rules: (A) the ID exists but a same-number, other-prefix sample fits the description better (`M12` vs `HM12`); (B) an unknown but well-formed code of a prefix family the register uses (`OS02` next to `OS01`), or one whose description points to a same-number, other-prefix sample, is not guessed from the description.
- **Why:** safety rule 2. A prefix marks a different test, so a prefix mismatch is conflicting evidence. dev2 went from 2 wrong links to 0.
- **Cost:** dev2 case e11 (`M3`, reference `M02`) is now a missed link instead of correct. Its reference answer contradicts e7 (`OS02`, reference no link), which has the same pattern. Ask Rolf which is right for real reports.
- **Agreed by:** Tasnim (owner of `ai/`).

## 2026-10-26: Answer format follows the contract; replay answers are tied to the exact prompt

- **What:** `ai/prompts/_output_format.txt` now asks for `{"proposals": [...]}` instead of a bare list. Only the shape changed, not the wording; `v1_baseline.txt` is unchanged. Replayed answers are stored under a key computed from the exact prompt text (`python3 -m ai.james_ai.ai_step prompt <request.json>` shows it).
- **Why:** with the old format every v1 answer broke the contract and became no link. The key makes sure an answer recorded for one prompt version is never reused for another, so each result in Appendix A belongs to the prompt that produced it.
- **Note:** prompt-lab answers recorded in the old list format before this change would be rejected; record them again with the new format.
- **Agreed by:** Tasnim (owner of `ai/`).

## 2026-10-26: Hybrid pipeline, rules first and AI second

- **What:** high-confidence rule links and rule no-links caused by conflicting evidence (conflict, duplicate, prefix conflict, collision, unregistered code) never go to the AI. All other lines go to the AI in one request. Rules and AI agree: link stays. They disagree: no link. Only the AI links: the AI's proposal. AI answer unusable: the rules' proposal stays. Guard: a sample proposed for two lines unlinks both.
- **Why:** the AI should only work where the rules are unsure, and two sources that disagree are conflicting evidence (safety rule 2). The AI cannot make contradicting evidence agree.
- **Also:** an unknown code of a prefix family the register uses (S-09 next to S-01..S-08) is now always flagged `unregistered`, so the AI never links it either.
- **Status:** no recorded AI answers yet, so the AI and hybrid numbers are not yet meaningful. Fill `ai/replays/dev_v1.json` and `dev2_v1.json` from the prompt lab.
- **Agreed by:** Tasnim (owner of `ai/`).

## 2026-10-26: An unregistered code gets no link, even if the description matches (e11 changed)

- **What:** the reference answer of dev2 case e11 (`M3 | Gasket, boiler door`) is now `null` instead of `M02`. Rule: a lab code that reads as a proper code (prefix + number) of a prefix family the register uses, but is not in the register, gets no link, even when the description fits a registered sample.
- **Why:** M3 next to M01 and M02 most likely is a sample nobody registered, not a typo for M02. Linking it would hang a result on the wrong sample (safety rule 2). e7 (`OS02`) already had this reference, so the two cases now agree. Supersedes the "Cost" note of the typed-codes entry above.
- **Exception, on purpose:** codes from another numbering system (a lab's own `GS15`, `XY7`) and malformed codes (`S-O3`) can still be matched on the description, at low confidence, because they say nothing about our register.
- **Effect:** dev2 rules 8 / 0 / 2 / 1 (correct / wrong / abstained_ok / abstained_missed), was 8 / 0 / 1 / 2.
- **Agreed by:** Tasnim. Still worth confirming with Rolf for real reports.

## 2026-10-26: Survey location belongs to a survey, not to the object (PROPOSAL for Ivan)

**Status:** proposed by Tasnim, waiting for Ivan. Nothing in `schema.sql` or `store.py` is changed until he agrees.

### The problem
Today `object.site` and `object.project` hold one port and one project per ship. But one ship can be surveyed in Rotterdam in 2026 and in Antwerp in 2027, under two RVL projects, with two sets of samples and lab reports. With one `site` on the object, the second survey overwrites where the first one happened, and the last link of the chain (`... -> object -> survey location`) points to the wrong place for old results.

### The proposal
A new table `survey`: one visit to one object, at one place, in one period, under one project. Samples and lab reports belong to a survey; the object only says *what* it is.

```sql
CREATE TABLE survey (
    id          INTEGER PRIMARY KEY,
    object_id   INTEGER NOT NULL REFERENCES object(id),
    project     TEXT NOT NULL,            -- RVL project code (moves here from object)
    site        TEXT NOT NULL,            -- port, shipyard, quay, road km (moves here from object)
    started_on  TEXT NOT NULL,            -- ISO date of the first survey day
    ended_on    TEXT,                     -- NULL while the survey is open
    inspector   TEXT NOT NULL             -- lead inspector, by name
);

-- object: drop site and project
CREATE TABLE object (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    kind  TEXT NOT NULL,
    ref   TEXT                            -- IMO number, object code
);

-- sample: belongs to a survey; a code is unique within its survey
CREATE TABLE sample (
    survey_id INTEGER NOT NULL REFERENCES survey(id),
    code      TEXT NOT NULL,
    source    TEXT, location TEXT NOT NULL, part TEXT, material TEXT, notes TEXT, photo TEXT,
    PRIMARY KEY (survey_id, code)
);

-- lab_report: belongs to the survey whose samples it analyses
--   object_id INTEGER NOT NULL REFERENCES object(id)   becomes
--   survey_id INTEGER NOT NULL REFERENCES survey(id)
```

`lab_row`, `decision`, `asset_version` and `asset_entry` stay as they are; `asset_version.object_id` stays, because the asset file is the object's history over all surveys. The chain becomes `result -> lab_row -> sample -> survey -> object`, and the survey location is `survey.site` on `survey.started_on`.

### What changes in `store.py` (for Ivan to decide how)
- `add_object(name, kind, ref, site, project, samples)` splits into `add_object(name, kind, ref)` and `add_survey(object_id, project, site, started_on, inspector, samples)`.
- `ingest_report` takes a `survey_id`; the project check in the report header compares with `survey.project`.
- `register(...)` returns the samples of one survey; `draft_report` shows the survey's site and date.
- Existing data: one survey per object, filled from the old `object.site` and `object.project`.

### Questions for Ivan (and Rolf)
1. **Do sample codes restart per survey?** If S-01 in Antwerp 2027 is a new sticker, the key must be `(survey_id, code)` as above, and the asset history cannot follow a sample by code alone across surveys. It would then follow the *place in the object* (source/location) instead. Is that how RVL compares results over time?
2. Can one survey span two places (start in port, finish at the shipyard)? If yes, `site` needs its own small table.
3. Is the RVL project always one survey, or can one project cover several visits?
4. Who is the "inspector" of a survey: the lead only, or everyone who took samples?

### Effect on the AI part (Tasnim)
None on the contract: the app already sends one register per request, which will simply be the register of one survey.

## 2026-10-27: Ivan builds across `ai/`, `james/` and `app/` today (permission from Tasnim)

- **What:** Ivan said Tasnim gave him permission to build her part of the concept on 27 October. Changes outside `app/` were kept small and are listed below, so Tasnim can review and explain them. **Tasnim: please confirm or undo.**
- **Not changed:** the linking rules, the hybrid pipeline, the prompts, the contract (`contract/`), and the scoring. Linking results on `dev`, `dev2` and `hold` are the same as before.
- **Changed in `ai/james_ai/linker.py`:** `Sample` got three optional fields (`deck`, `status`, `restriction`); `LabRow` got `extra`; `parse_report` reads an optional header line `Columns: ...` so a lab table with certificate, method, quantity and remarks keeps them apart. Without that line every report is read exactly as before.
- **Changed in `james/` and `schema.sql`:** the extractor recognises extra column headers and writes the `Columns:` line; `sample` has `deck`, `status`, `restriction`; `lab_row` has `certificate`, `method`, `quantity`, `remarks`; a new append-only `signoff` table. An older database file is upgraded in place. A register with a duplicate code is refused (TC04). A place with status `not sampled` is never offered to the linker and never counts as "missing result"; it is a survey limitation.
- **Changed in `tests/`:** `test_import_answers.py` writes exact bytes, so the Windows line-ending test also passes on Windows. New `tests/test_lab_columns.py`.
- **Agreed by:** Ivan (27 Oct). Tasnim: to confirm.

## 2026-10-27: The app's report follows the layout of a real RVL IHM report

- **What:** the draft sections are now Part I summary (I-1 paints, I-2 equipment, I-3 structure), 2.3 results per substance (sample table + lab table with certificate number and method), 3 survey limitations, 5.1 Table A and Table B, and a sign-off. This replaces "Ch. 9 / Ch. 10", which do not exist in the real report.
- **Why:** the structure was taken from the headings and table columns of one real RVL IHM report (no content read, see `docs/context.md`). Harm's tests (K6, K7, TC05–TC08) measure against that layout.
- **Proposals, not facts:** the Table A/B classification uses `app/thresholds.json`, marked "to confirm by RVL". The Part I list (I-1/I-2/I-3) is chosen from the part and material and is shown as a proposal. A value exactly on a threshold is listed and flagged. A number like "1,400" (thousands or decimals?) is never guessed.
- **Sign-off:** only when every lab line is decided; open items are recorded with the signature; after signing, decisions are locked. A practice report can never be signed or saved to the history.
- **Agreed by:** Ivan (owner of `app/`). Thresholds and the report layout: Rolf or Joris to confirm.

## 2026-10-27 (afternoon): Project and field registration, evidence per report, report on the RVL template

- **What:** the app now starts where RVL's process starts: **create a project** (the Project Information fields of the RVL IHM template) and **register sources and samples** (code, source, deck, location, part, material, colour, photo, drawing position, quantity, unit, status, reason). The code of a registered sample never changes; every addition and change is logged with name and time (`register_log`, append-only). A sample that already has a linked result cannot become "not sampled".
- **Evidence per report:** source file name, SHA-256 fingerprint, how it was read (PDF text layer, OCR, pasted), a fingerprint of the linker code and the prompt version used by the AI step. When the field registration changes after a report was read, the report says it is out of date until "Let the agent read again".
- **Report layout:** follows RVL's empty IHM template (`docs/context.md`): Project Information, Part I lists with their own columns, 2.3.1–2.3.7 with a Source Record per source, 3 limitations, Table 15 (A) and Table 16 (B) with the template's fixed lines. Quantities per line are added up from the field registration only when every source has a number in the same unit; otherwise the inspector fills them in. Signing is done as Technical Responsible Person and sets Report Status to Final.
- **Thresholds changed to follow the template:** lead 100 mg/kg (was 1000), HBCDD in Table B, PFOS without a table ("?", inspector decides). Still to confirm by RVL.
- **Not changed:** the contract, the linking rules, the AI step. The survey location and date stay on the object for now; the survey-table proposal is still open.
- **Agreed by:** Ivan (27 Oct). Tasnim: the changes in `ai/james_ai/linker.py` are only extra optional fields on `Sample`.

## 2026-10-27 (late afternoon): Export into RVL's IHM template

- **What:** "Download IHM report (.odt)" fills RVL's own IHM template with the approved lines of one lab report: Project Information, Part I lists (a row per item), 2.3.1–2.3.7 (sample table, a Source Record per source, lab table, photo references), survey limitations, and the fixed lines of Table 15/16 with quantity and unit. Every placeholder is filled; what the app does not know becomes "–". An unsigned report says Draft; a practice report cannot be exported.
- **Why:** RVL delivers a document in its own template. Copying tables by hand was the biggest gap for a surveyor.
- **The template is not in the repository.** It is RVL's property (onboarding: templates only with permission). The app reads it from `context/IHM 26-.odt` or from the path in the environment variable `JAMES_IHM_TEMPLATE`. The tests use a small home-made template with the same patterns, plus one test on the real template when it is present.
- **Not filled by the app:** consultation (2.2), desk research, the VSCP (appendix E) and the photos themselves. Those stay for the surveyor.
- **Agreed by:** Ivan (27 Oct).

## 2026-11-02: Chromium-6 codes keep the 6 in their prefix

- **What:** `code_parts` in `ai/james_ai/linker.py` checks a short list of prefixes that end in a digit (`CR6`, `CH6`) before the general "letters, then digits" rule. `CR601`, `CR6-01` and `CR6 01` now all read as prefix `CR6`, number 1. `CR601` and `CH601` stay different codes.
- **Why:** the IHM template writes chromium-6 codes as `CR600`, without a separator. The old rule read `CR601` as prefix `CR` + number 601, so a register entry `CR6-01` and a lab line `CR601` were seen as two different codes: a missed link, not a wrong one. Found while checking the sample code list for Rolf.
- **Effect:** `dev` and `dev2` scores unchanged (no test case uses a code without a separator yet). 130 tests pass. Reports read before this change show "older than the current linker" in the app until read again.
- **Still open:** which notation RVL really uses (`CR600` or `CH6-nn`, `MM00` or `M00`): question 1 for Rolf. Test cases with `CR6` and `TBT` codes follow after his answer.
- **Agreed by:** Tasnim (owner of `ai/`).

## 2026-11-06: RVL's standard sample codes, with an alias table for older notations

- **What:** James uses the IHM abbreviations as standard prefixes, written like `MM-1` and `CR6-1` (Rolf, 6 Nov 2026). The linker already treats `MM-1`, `MM01` and `MM1` as one code. New: an alias table in `ai/james_ai/linker.py` maps older notations to the standard prefix: `CH6` → `CR6`, `PAC` → `PAH`, `M` → `MM`. A link found only through an alias gets at most **medium** confidence, and the reason names the older notation ("CH6 is an older notation for CR6"). The rule that an unregistered code is never guessed also reads aliases, so `M3` next to `MM-1`, `MM-2` gets no link.
- **Why:** Rolf asked that existing codes stay recognisable. Without the alias table `CH6-01` and `CR6-1` were seen as different codes: a missed link that costs the inspector time. Medium, not high, because a different notation is weaker evidence than an exact code.
- **Not mapped:** `ZM` (meaning unknown, question 15). Aliases never join different tests: `M` (asbestos) never becomes `HM` (heavy metals).
- **Supersedes:** the 2 Nov test that `CR601` and `CH601` are different keys still holds for `id_key`; the alias match is a separate, weaker step.
- **New test set `dev3`:** 10 lines on a register in the standard notation (no separator, old notation, unregistered TBT-2, a CR6/HM prefix conflict, a lab's own code, no ID). Reference answers were written before running the rules. Rules: 8 correct, 0 wrong, 2 abstained OK, 0 missed. `dev` and `dev2` unchanged.
- **Agreed by:** Tasnim (owner of `ai/`). Code standard: Rolf.

## 2026-11-06: Optional Groq client for fictional-data evaluation

- **What:** added `ai/james_ai/client_groq.py` implementing the existing `complete(text) -> str` client interface. `JAMES_AI_PROVIDER=groq` opts the app into Groq; replay remains the default. The key is read from `GROQ_API_KEY`, never a project file. The client requests strict structured JSON, validates it through the existing contract after return, uses a timeout, and logs model/prompt fingerprint/token usage/estimated cost without logging prompt text. AI-only links cannot claim high confidence; the hybrid caps these at medium.
- **Why:** connect the existing proposal workflow to a live model in a controlled way and compare two current Groq models on the same fictional cases before choosing by quality/cost.
- **Model plan:** `openai/gpt-oss-20b` is the lower-cost starting candidate; `openai/gpt-oss-120b` is the quality challenger. Groq's listed rates and the task-specific evaluation plan are in `docs/groq-model-selection.md`.
- **Safety/status:** fictional data only until RVL and the coach approve provider and data scope. No Groq call or model result has yet been recorded in this repository. Rolf's approval of the sample-code conventions does not imply approval to send reports to Groq.
- **Agreed by:** Tasnim (requested the integration). Real-report data approval: not recorded.

## 2026-11-09: Two equal candidates never go to the AI; Groq retries once on a rate limit

- **What:** in `ai/james_ai/hybrid.py`, `ambiguous` (two register samples fit the description equally) joins the conflict flags: the line stays "no link" and is not sent to the AI. In `ai/james_ai/client_groq.py`, an HTTP 429 (tokens per minute used up) waits as long as Groq's `retry-after` says, at most 30 seconds, and tries once more.
- **Why:** the first working Groq run (dev, `openai/gpt-oss-20b`, prompt v1) linked case d11 `- | Gasket` to S-03 while S-03 and S-06 fit equally; the hybrid passed it on as a wrong link (hybrid 9 correct, 1 wrong). Two equal candidates is conflicting evidence (safety rule 2): the model can only guess a side. Case d12 in the same run got no AI answer because of the free-tier limit (8,000 tokens per minute).
- **Effect:** with the same AI answers, d11 becomes "no link" (abstained OK), so the hybrid would be 9 correct, 0 wrong on dev. To confirm with a new run. The run of 8 Nov stays in `ai/runs/` as the evidence for this change.
- **Also:** the Groq organisation ID in provider error messages is now redacted like the key, so it never ends up in saved runs.
- **Agreed by:** Tasnim (owner of `ai/`).

## 2026-11-14: Two-table lab layout in the extractor; test set dev4

- **What:** `james/extract.py` reads the Dutch two-table lab layout (overview table: lab ID → our code and place; results tables: lab ID → values), joined on the lab ID. Output: `code | place | result | method | remarks`, with the lab ID in remarks. A result whose lab ID is not in the overview gets no code; a lab remark letter (such as C) stays with the result; a report that replaces an older version says so. Without this layout the old reader runs unchanged. Tasnim agreed to the change in Ivan's file.
- **Data:** only the table structure is used; all codes, places and values in the code, tests and test data are invented.
- **New set `dev4`:** 12 invented lines on an invented structure in that layout; `python3 -m ai.james_ai.make_lab_pdf --set dev4 --out dev4_lab.pdf` builds a PDF of it for the app. Reference answers written before running.
- **Provisional answers:** g5 (`ZM-03`) and g6 (`PCB-01`) are "no link" until Rolf says what `ZM` and `PCB` map to. Change them only with a new entry here.
- **Effect:** dev4 rules 7 / 1 / 3 / 1. The wrong link is g9: code `CR6-2` exists and the place fits, but the result is a heavy-metals panel; the rules do not read the result.
- **First AI run (14 Nov, Groq `openai/gpt-oss-20b`, prompt v1):** AI only 7 / 4 / 1 / 0, hybrid 6 / 2 / 2 / 2, worse than the rules alone. The hybrid's extra wrong link is g6 (`PCB-01` → SS-1, only the AI proposed it); g2 became no link because rules and AI disagreed. The AI did solve g12 by reading the result, but the hybrid keeps that line from the AI. Two of the AI's four wrong links (g5, g6) depend on the provisional answers above.
- **Agreed by:** Tasnim (owner of `ai/`).

## 2026-11-16: ZM is the older notation for HM; full RVL code list in prompt v3

- **What:** the alias table in `ai/james_ai/linker.py` maps `ZM` → `HM` (like `CH6` → `CR6`, `PAC` → `PAH`, `M` → `MM`): a match through it is at most medium confidence and the reason names the older notation. dev4 case g5 (`ZM-03`) now has reference HM-3 instead of the provisional "no link". Prompt v3 (not yet measured) gets `ZM = HM` and the full list of RVL test prefixes.
- **Why:** RVL's sample code list (IHM template and Rolf's note) says existing codes such as CH6-01, ZM-01 and Pac-01 must remain recognisable; ZM stands for *zware metalen* (heavy metals). The full code list: MM, KM, PBS, SS, OS, ODS, PFOS, HBCDD, HM (template key) and TBT, PAH, PFAS, CR6, NORM, TPH, VOC (additional codes), plus VI, DR, EI for observations without a lab sample.
- **Effect:** dev4 rules 8 / 1 / 2 / 1 (was 7 / 1 / 3 / 1 with the old reference for g5).
- **Still open (Rolf):** `PCB-01` on a lab line is not an RVL code (PCB is PBS, SS or OS); g6 stays "no link". `M00` and `V00` are "to check" in RVL's list (`M` is already read as `MM`; `V` is not mapped).
- **Agreed by:** Tasnim (owner of `ai/`), based on Rolf's code list.

## 2026-11-16: Fixes in `app/` (made at Tasnim's request, for Ivan to review)

Found while testing the full flow with the fictional set dev5 (upload, approve, export).
- **Decided lines fold away** (`app/static/index.html`): after Approve, Link here or Reject the buttons disappear and the card shows who decided what. "Change decision" brings them back; the new decision is added to the log, the old one stays (append-only).
- **Cover page filled** (`app/export_odt.py`): the cover table had labels with empty cells and no placeholders; project number, location, survey period, client and internal authorisation ("Draft: not yet authorised" until signed) are now written in.
- **Header and footer filled**: `<26>`, `<Vessel>` and `<Type>` sit in `styles.xml`, which was not filled before.
- **Section 2.3.8 "Other substances"**: the template has no section for PAH, TBT and other substances outside 2.3.1–2.3.7, so approved PAH results disappeared from the report. When such results exist, section 2.3.7 is copied once as 2.3.8 (bookmarks dropped, table names made unique). Question for Rolf: where should PAH go in an RVL report?
- **Zinc is no longer reported as chromium-6** (`app/ihm.py`): a result that names its own substance with a symbol ("Zink (Zn)") that James does not know becomes "Unknown substance, inspector classifies", instead of taking the substance from the sample code. Dutch names Lood, Chroom-6 and Kwik are recognised.
- **Not changed, for RVL:** the template's placeholder cover photo, the PCB health text that stops at "include damage to", and the ship wording ("Vessel", "on board") for structures. These are in RVL's template, not in the code.
- **Restart with a database file** (`app/server.py`): with `--db`, every start added another copy of the demo ship, and switching to a project whose report was read before the restart crashed (proposals are kept in memory only). Now the existing demo ship is reused, and a report without proposals in memory is read again when opened (`run_for`); the inspector's decisions are in the database and stay. A practice report is also recognised by its label after a restart, so it can still never be signed, exported or saved to the history.
- **Project summary** (`app/export_odt.py`): a paragraph under 'Summary' and the 'Survey Findings' line are written from the project's own data: object, project number, survey location and period, how many lab lines were approved, rejected or still open, and per substance which samples were above, below or still to classify. Only facts from the app; RVL's standard summary text follows unchanged.
- **PAH (PAK) recognised** (`app/ihm.py`, `app/thresholds.json`): read from the result instead of 'Unknown substance', reported in 2.3.8. PAH is not in IHM Table A or B, so the app never lists it in Part I or the tables: below the detection limit is reported as such, a measured value is left to the inspector. To confirm by RVL.
- **Tests:** app 59 (was 55), tests 153; all pass.
- **Agreed by:** Tasnim (asked for the changes). Ivan: to review.

## 2026-11-17: Redesign of the app's screens (made at Tasnim's request, for Ivan to review)

- **What:** `app/static/index.html` and the login page in `app/auth.py` get one design system: colour, type, spacing and radius tokens (with a dark mode), one font family, a fixed top bar (product, project switcher, inspector), a page header, a compact stepper, panels with a single title, a clear button order (primary, secondary, ghost, danger), labelled form fields, visible keyboard focus, a progress bar while the server works, toasts, and empty and error states (including "James could not be reached").
- **Wording:** "IMO number", "Ship type · flag" and "Ship" became "Object code", "Type" and "Object" (structures too); the banner "no real AI is running yet" (no longer true with Groq) became "Concept prototype · fictitious data only · the agent proposes, the inspector decides".
- **Not changed:** every API call, element ID and data attribute the script uses, so no behaviour changed. Fixed on the way: the New-project buttons were wired twice; a function named `history` clashed with the browser's `window.history`.
- **Checked:** the page was driven end to end against the running app (new project, register sample, upload dev5, approve, change decision, switch project, dialogs, export): 15 of 15 checks pass, no script errors. Not checked by eye in a real browser yet.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-18: Separate pages, and the open project kept per browser tab (made at Tasnim's request, for Ivan to review)

- **Why:** client feedback of 17 Nov: "Clicking a project or a section only makes the page jump to the top" and "Everything is mixed together; I want separate pages or tabs."
- **What, screen** (`app/static/index.html`):
  - A hash router in plain JavaScript, no dependency. The address is `#/projects` or `#/p/<project>/<page>`, with `/<report>` added on `lab` and `report`. An unknown address goes to `#/projects`.
  - Pages in the order of Rolf's work: Dashboard, Upload, Intake, Desk research, Fieldwork, Lab results, Bronbladen, Report.
    - Upload, Desk research and Bronbladen are placeholders.
    - The Dashboard has one status card per step, with the object history and audit log folded.
    - Intake is the New-project fields, editable as a page; the dialog stays for creating a project.
  - A fixed top bar and tab bar. The Lab results tab has a badge with the undecided lines over all reports of the project.
  - Changing page scrolls to the top on purpose. An action on a page redraws only that page (and the tabs). It keeps the scroll position (a decided line stays where it was), the focused field, and unsent form text, also across tab switches.
  - The existing builders (`registration`, `screen`, `reportCard`, `prop`, `historyTable`) moved, not rewritten. `screen` no longer holds the report card, history and audit log.
- **What, server** (`app/server.py`):
  - `GET /api/state` takes `?object=&report=`. Every POST reads `object` from its body.
  - `Service` methods take the project id; `Service.object_id` stays only as a fallback for old callers and the tests.
  - Sign, export, save-history, decide and reread take the project from the report itself.
  - `view` never shows a report of another project, and adds `open_lines` and `object.info`.
  - New `POST /api/project-update`. `/api/select-project` still works but the screen no longer uses it.
- **What, store** (`james/store.py`, Ivan's to keep; Tasnim agreed):
  - New `update_object`, which changes the project details and logs old -> new in `register_log` under the code `(project)`.
  - `register_changed_at` skips that code, so a project-detail change does not mark lab reports out of date.
- **Demo page:** `app/demo/mock_api.js` follows the same parameters. `app/demo/james-lab-agent.html` was **not** rebuilt; run `python3 app/demo/build_artifact.py` to rebuild it.
- **Tests:** `app/test_app.py` gets `PerProjectState` (7) and `TwoWindowsOverHttp` (1). The browser checks in `docs/manual-tests.md` were run by script in local headless Chrome on 18 Nov (demo data only): 36 of 36 pass. Look and feel, the real download and login mode are left for a person.
- **Fixed on the way:** at 768 px the Fieldwork page scrolled sideways, because the hidden "Missing" and "Edit" column labels (`.sr-only`, absolutely positioned) escaped the table's scroll box. The fix is `.tscroll { position: relative }` in `app/static/index.html`. The bug was already in the old single page.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-18: Fieldwork split into substance-group tabs, one mapping for tool and report (made at Tasnim's request, for Ivan to review)

- **Why:** client feedback of 17 Nov: "In fieldwork the substance groups must be separate: asbestos, PCBs, heavy metals."
- **One mapping** (`app/ihm.py`):
  - `PREFIX_GROUP` maps each standard prefix to a group, a substance key and its meaning. `GROUPS` gives the tab order, label and main prefix.
  - `group_for_code()` parses the code with the linker's own `code_parts` and `std_prefix`, so ZM→HM, M→MM, PAC→PAH and CH6→CR6 come from the one alias table.
  - The section comes from `section_2_3()`, the same function the export uses. A test proves that every demo sample's tab section equals the section it is exported under.
  - `PREFIX_HINT` and `_code_hint` are unchanged: an HM code still never makes `findings()` guess lead from a result without a substance name.
- **Groups:**

  | Tab | Section | Codes |
  |---|---|---|
  | Asbestos | 2.3.1 | MM, KM, M |
  | PCB | 2.3.2 | PBS, SS, OS |
  | Heavy metals | 2.3.6 | HM, ZM, CR6, CH6 |
  | ODS | 2.3.3 | ODS |
  | PFOS / PFAS | 2.3.4 | PFOS, PFAS |
  | HBCDD | 2.3.5 | HBCDD |
  | Radioactive | 2.3.7 | NORM |
  | Other | 2.3.x | PAH, PAC, TBT, TPH, VOC; and VI, V, DR, EI (assessments without a lab sample) |

- **Rule for Other:**
  - A code listed with a known meaning goes to Other without a warning.
  - A code that is **not** recognised (for example the typo MI02) goes to Other **with** an "unknown code" warning. The warning shows on every Fieldwork tab and on the Dashboard, so a typo cannot silently disappear from its substance group.
- **PFAS** shares the PFOS tab, labelled "PFOS / PFAS", so nobody reads a PFAS result as PFOS. It is exported under 2.3.4, the only section the template has, and the record keeps the code PFAS-x. This is a one-line change in `PREFIX_GROUP`. Question 17 for Rolf.
- **View** (`app/server.py`): each register entry gets `group`. The view gets `groups` with section, count, unknown count and `next_code`, in the project's own style (M03 after M02, MM-6 after MM-5; an empty group starts with RVL's `MM-1`).
- **Screen** (`app/static/index.html`):
  - Group tabs with counts. Asbestos, PCB and Heavy metals are always shown; the others show when they hold samples or are opened with "Add group" (this browser tab only, nothing saved).
  - "Add sample" pre-fills the next code. After saving, the tab of the saved sample opens.
  - One register underneath; the tabs are only views. No migration.
- **Demo page:** `app/demo/mock_api.js` has a copy of the table, because it stands in for the server, marked "keep in step with ihm.PREFIX_GROUP". The screen keeps no copy.
- **Tests:** new `app/test_groups.py` (14). Browser checks in local headless Chrome, demo data and fictional codes only: 11 of 11 pass (see `docs/manual-tests.md`).
- **Open (Rolf):** question 17 (PFAS under 2.3.4?) and 18 (M00 or MM00 for new samples; both are supported).
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-18: Bronbladen get their own data (sources, photos, condition) and AI proposals are saved (made at Tasnim's request, for Ivan to review)

- **Why:** a bronblad ties together source, samples, certificate, location, material, condition, results, quantity, conclusion and photos. Rolf: if photo, sample and certificate are not linked correctly, the report is unusable. The AI proposals also lived only in memory, so a restart called Groq again.
- **Database** (`schema.sql` for new files, `Store._upgrade` for old ones; additive only, nothing deleted):
  - New table `source`: one row per source number. The link stays `sample.source = source.source_no`. Fields: substance group, description, condition, quantity, unit, assessment (confirmed / not hazardous / PCHM / not accessible), conclusion, drawing, updated_by and updated_at.
  - New table `photo`: one row per photo number, with file fields that stay empty until P4 (`stored_name` NULL means "photo missing"). Unique per project by `photo_no` and by `sha256`.
  - `lab_row` gets `ai_code`, `ai_confidence`, `ai_reason`, `ai_source`, `ai_prompt_version` and `ai_sent`. `ai_sent` was added on top of the request, so "sent to the AI" and the AI note stay right after a restart.
- **Upgrade of an old file:**
  - Old files get the same `CREATE TABLE` text, read from `schema.sql`, not a copy.
  - The source and photo rows are filled **once**, when the tables are first created: one source per distinct `sample.source`, with quantity and unit from its first sample; one file-less photo row per non-empty `sample.photo`.
  - Opening the file again changes nothing, and a photo unlinked later is never recreated.
  - Deck stays on the sample (agreed).
  - Checked: a file made by the previous version opens, upgrades, keeps its decisions, and every page of both projects renders (22 browser checks).
- **Logging (rule 5):** every source and photo add, change, link and unlink goes into `register_log` with who and when, with an action starting `source ` or `photo `. They are kept out of the Fieldwork log on screen (they belong on the bronbladen page) and stay in the database.
- **Out of date:** `register_changed_at` skips source and photo actions, so a condition or photo row change does not mark lab proposals out of date. **Confirmed by test:** changing a sample's own source number or location still marks them out of date, exactly as before.
- **AI proposals:** `Service.read` saves the hybrid result per line. After a restart, `run_for` rebuilds the run from the database without calling the AI (test with a client that fails when called). Reports read before this change are read once more, then saved. `/api/reread` still forces a fresh run. The practice review saves its seeded proposals.
- **Condition:**
  - The values live in `app/conditions.json`: Good, Damaged, Weathered, Unknown, marked "to confirm with Rolf".
  - Condition is stored on the source, not the sample.
  - In the register form it is disabled until a source number is filled in, with the hint "Enter a source number first". The server refuses it too ("a condition belongs to a source: enter the source number first").
- **Export and view:** the Source Record reads description, condition, quantity and conclusion from the source table first, and falls back to the sample-based values as before. The export copies the template's "Source Description" row once as a "Condition" row.
  - Test: the demo export with sources equals the old fallback export apart from the Condition rows.
  - Not checked against RVL's real template: if its label cell is formatted differently, the copied row may keep the label "Source Description".
- **Demo:** MV Noorderlicht has 10 sources (B01–B10) over asbestos, PCB, ODS and heavy metals, with conditions. B10 (MM-5, no access behind a welded panel) is assessment PCHM. The descriptions are the old fallback text, so the demo report only gains the Condition line.
- **Not done (agreed):** deleting a sample. It is not needed now.
- **For P4 (photo upload):** P4 retires the `sample.photo` text field as the place where photos are recorded. An uploaded file is matched to an existing file-less photo row by `photo_no` (and refused as a duplicate by `sha256`), so the upgrade's rows are filled in rather than duplicated.
- **Demo page:** `app/demo/mock_api.js` accepts a condition per source. Its built-in demo has no conditions until `app/demo/build_artifact.py` is run again.
- **Tests:** new `tests/test_sources.py` (11); `app/test_app.py` +5 (saved proposals, condition); `app/test_export.py` +1 (Condition only).
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-19: Photo upload, numbering, proposed links and the link check (made at Tasnim's request, for Ivan to review)

- **Why:** Rolf: "Photos must get a number and description and correspond to the right sample and analysis certificate. The user must be able to check and correct that."
- **Server** (`app/server.py`):
  - `ThreadingHTTPServer`: one slow upload no longer blocks other windows.
  - SQLite keeps **one shared connection** (`check_same_thread=False`), with **one lock** (`Service.lock`) around every database call. Reading an upload and resizing a photo happen outside the lock.
  - Not one connection per request, because an in-memory database would be empty on every new connection, and the proposals cache lives in `Service`.
- **Limits:** every POST is refused **before the body is read** when `Content-Length` is missing (411) or too large (413).
  - JSON: 25 MB.
  - Photo: `JAMES_MAX_PHOTO_MB`, default 15.
  - The PDF limit went from 20 to **18 MB**, because a PDF travels as base64 inside JSON (+33%).
- **Storage** (`app/photos.py`):
  - Files go under `JAMES_DATA_DIR` (default: the folder of the database file; `./data` when the database is in memory), in `photos/<object>/<sha256>.jpg` with `thumbs/`.
  - Never under `app/static`. The name is generated from the sha256, never taken from the user. `/data/` and `/photos/` are in `.gitignore`.
- **Upload:** `POST /api/photo?object=&name=` with the raw image as body (no base64).
  - Magic bytes (JPEG, PNG) are checked first. HEIC and other types get "please export it as JPG".
  - The image is opened with Pillow, turned upright from EXIF orientation, and saved as a **new JPEG** with a 400 px thumbnail.
  - **Re-encoding removes all EXIF data, including the GPS position phones store in photos.**
  - Very large pixel counts ("decompression bombs") are refused.
  - The same file twice in one project (same sha256) is skipped with a message.
  - The browser sends files one at a time, with "7 of 20" progress.
- **Serving:** `GET /api/photo/<id>[/thumb]?object=` needs a login when login is on. The photo's project is looked up in the database and must equal the `object` in the request; otherwise 404.
- **Numbering:** new numbers continue the project's own format, in one function (`photos.next_photo_no`): F-013 after F-012, or 1, 2, 3 for a project without numbers.
  - An upload whose file name carries the number of a row without a file (e.g. "MM-1 F-012 pipe.jpg") fills that row, so there are no duplicates (the P3 promise).
  - Numbers are editable and stay unique per project.
- **Proposed link:** rules only, no AI. A sample code (`M01`, `PBS-03`, `hm12_2`) or source code (`B4`) in the file name, read with the linker's own `alias_key` (the same code reader as P2).
  - Two different samples in one name: no proposal, and the reason says so.
  - Proposals are stored separately (`photo.proposed_sample`, `proposed_source`, `proposal_reason`). "Accept all proposals" applies them in one click.
  - Linking fills an empty description with "<location> - <material, part>".
- **`sample.photo` retired** (as planned in P3): the Photo text field left the register form. Photo columns, checks, the chain and the export use photos with a file from the `photo` table. The database column stays (no migration).
- **Link check** (`Service.link_check`, in the view JSON as `link_check`): one list for the Bronbladen page, the sign-off open items and the export. Every line has a Fix target that opens the exact place.

  | Rule | Kind |
  |---|---|
  | Photo not linked | error |
  | Source without photo | error |
  | Source with more than 4 photos | error |
  | Sample without source | error |
  | Sample without approved lab result | error |
  | Approved result without certificate number | error |
  | Lab line code not in the register | error |
  | Same sample twice (M-3 and MM-3) | error |
  | Codes that differ by one prefix letter with the same number (MM-12/HM-12, OS-1/ODS-1) | warning |

  - The prefix warning can be **marked as checked** (logged with name and time), because codes never change. It only fires for prefixes one letter apart, since RVL numbers every prefix from 1.
  - **Added to make two fixes possible:**
    - A certificate number can be typed on a lab line that has **none** (logged; the lab's own number is never overwritten).
    - Registering `M-3` next to `MM-3` is now refused.
  - An existing M-3/MM-3 pair from older data can only be resolved with a merge or delete, which is parked.
  - All "photo", "check" and "lab certificate" log lines are kept out of the Fieldwork log and never mark lab proposals out of date.
- **Other:**
  - `requirements.txt` (pdfplumber, pillow, jsonschema, pinned) and `requirements-dev.txt` (+ reportlab for tests). `start_james.bat` installs from `requirements.txt` and carries on when offline.
  - New `app/demo/make_demo_photos.py` makes 19 fictional images; 17 link automatically. They include one sideways image with an EXIF rotate tag, one PNG and the typo MI02.
  - `mock_api.js` answers the photo routes with "needs the app".
  - The Upload placeholder now points to Fieldwork for photos.
- **Hosting:** the repo still describes Render (`docs/hosting.md`); Scaleway (H1) is not in the repo yet. Set `JAMES_DATA_DIR` on the data volume there.
- **Tests:** new `app/test_photos.py` (23) and `app/test_linkcheck.py` (11).
  - The photo tests include: 40 MB refused before reading, a missing Content-Length, a stalled upload not blocking another window, and the serve route refusing a wrong project and a missing login.
  - The link-check tests produce every rule and check it disappears after its fix.
  - Browser checks in local headless Chrome, demo data only: 13 of 13.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-20: Bronbladen page: each source as its Source Record, edited in place (made at Tasnim's request, for Ivan to review)

- **Why:** "The bronbladen are the core of the report." Rico: work back from the final product, and start with the bronblad.
- **Server** (`app/server.py`):
  - `Service.bronbladen(oid)` gives every source in the fieldwork group order (P2), in the view JSON as `bronbladen`.
  - Each source carries: status, its own link-check issues, the source fields, its samples, certificates and results from **approved lab lines only**, the lab table, its photos in upload order, and `too_many_photos`.
  - Lab line states:
    - A line still waiting for a decision is listed as "waiting" **without its value**.
    - A rejected line is listed as "rejected", also without its value.
    - A **corrected** line counts for the sample it was corrected to and disappears from the bronblad of the sample the agent proposed (test).
  - The link check now tags each issue with its source (`source`), so the bronblad status and the list cannot disagree.
- **Status:**
  - **Not accessible:** assessment PCHM or not accessible, or every sample of the source is "not sampled".
  - **Needs attention:** at least one link-check **error** for that source. Warnings are shown but do not change the status.
  - **Complete:** otherwise.
  - "Unapproving" is Change decision → Reject on Lab results (agreed; no new decision state). The bronblad turns "Needs attention" at once.
- **Routes:**
  - `POST /api/source-update` autosaves source fields: description, condition, quantity, unit, assessment, conclusion, drawing. Condition comes from `conditions.json`; assessment from the store's list (now sent in the view as `assessments`).
  - `POST /api/source-new` creates the next number (`B11` after `B10`) in a group and links the chosen samples and photos **that have no source yet**.
  - Both take `object` and log in `register_log`.
  - The "next number in the project's format" rule now lives in one function, `photos.next_number`, for photo and source numbers.
- **Not editable on the bronblad (agreed):** location, deck and material belong to the samples (changing them marks lab proposals out of date). They are shown read-only, with an "edit on Fieldwork" link.
- **Screen:**
  - **Left:** sources per group with a status pill.
  - **Right:** the Source Record in the template's field order, then the lab table, then photos as "Foto <no> | <description>". Four are shown; "+N more" shows all.
  - Fields save on change, with "Saved ✓ hh:mm".
  - Previous and Next buttons, plus ← and → (not while typing in a field). The selected source is in the address (`#/p/1/bronbladen/B03`): refresh keeps it, and Previous/Next do not add history entries.
  - The full link-check list is a fold-out bar at the top, with Fix buttons as before.
- **Demo page:** `mock_api.js` sends no bronbladen; the page says it needs the James app.
- **Tests:** new `app/test_bronbladen.py` (9). Browser checks in local headless Chrome, demo data only: 13 of 13.
- **Out of scope:** export of the bronblad (P6) and AI-written text (A3).
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-20: Export: one bronblad per source with real photos (made at Tasnim's request, for Ivan to review)

- **Why:** the IHM report with bronbladen is Rolf's main output. Rico: let the tool fill only the project-specific parts.
- **Source block** (`app/export_odt.py`):
  - In each 2.3.x section of the template, the block from the paragraph holding `<source_number>` up to and including the photo grid is copied **once per source**.
  - Each copy holds: its Source Record (with the Condition line), its own lab rows (approved lines of its samples, in this section only) and its own photo grid.
  - The section's overview table stays one per section.
  - A section without sources keeps one line: "No samples were taken for this group." It has no empty Source Record and no empty grid.
- **Which section:** placement stays by the substance in the approved result (as before). A source whose results fall in two sections appears in both, each time with only that section's rows.
- **Photo grid** (as in RVL's template, checked by Tasnim on an export with fictional data): 2 columns, in pairs of an image row (an empty paragraph per cell) and a caption row ("Foto | <samplenumber>").
  - The image goes into the empty paragraph.
  - Only `<samplenumber>` is filled, with "<photo_no> · <sample code> – <description>". "Foto |" stays as it is.
  - More photos: another pair of rows is copied; **no photo is dropped**.
  - Unused cells in the last pair stay empty (no "Foto | –").
  - A photo number without a file prints "photo missing". A source without photos prints "no photo" once.
- **Images:**
  - `photo_frame()` returns a `draw:frame` + `draw:image` (`Pictures/<sha256>.jpg`).
  - Width = the column's `style:column-width` minus the cell padding (each side, from the cell style, default 0.059 in); 7.5 cm when the template does not say. The aspect ratio comes from the photo row, and the height is at most 6 cm.
  - Each photo is stored once in `Pictures/`, with one `manifest:file-entry` (image/jpeg).
  - The draw, xlink and svg namespaces are added to `content.xml` when missing.
- **Zip:** `mimetype` first and stored (it already was). The template's own entries keep their order and dates. New entries (`Pictures/`, a manifest when the template has none) get a fixed date and a fixed order, so the same data gives the same bytes (test).
- **Draft:** the export is a DRAFT while the report is not signed **or** the link check has errors (warnings do not count). The Report page shows "Link check: N issues (E to fix)", and the button reads "Export as draft (.odt)" in those cases.
- **Fixed text:** every paragraph outside the source blocks is identical to the template (test on the fixture).
- **Fixture** (`app/test_export.py`): the photo grid now has the real structure, with column widths, cell padding and a manifest. One existing test expected an empty Source Record in empty sections (11 Condition rows); it now expects 8, one per demo source.
- **Not checked:** the real template (it is in `context/`) and rendering. LibreOffice is not installed. Tasnim checks by hand (`docs/manual-tests.md`).
- **Tests:** new `app/test_export_photos.py` (14).
- **Out of scope:** .docx output (open question for Rolf), changing the template itself.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-20: Upload page: drop every file of a survey at once (made at Tasnim's request, for Ivan to review)

- **Why:** Rico's picture from the meeting: one page where you upload everything, after which the tool shows what it found. Rolf: few clicks, little typing.
- **Route:** `POST /api/file?object=&name=` takes the raw file (no base64). The size limit follows the extension and is checked **before** reading: PDF 20 MB (`JAMES_MAX_PDF_MB`; 18 MB was only needed for base64 in JSON), images the photo limit.
- **Sorting** (`app/uploads.py`), by content first, then name:
  - **PDF** → James tries the existing extractor. A readable results table means a **lab report**, which goes through the existing chain (extract → rules → AI → proposals). Otherwise James cannot tell: the file is kept and the page asks with one click, **Lab report / Drawing**.
    - "Drawing" files it as `ga_drawing`.
    - "Lab report" keeps it as `other` / `unreadable_lab`, with "paste the lines on Lab results".
  - **JPG/PNG/HEIC** → the P4 photo flow, unless the name says drawing.
  - A **name says drawing** when it has a whole word "drawing(s)", "tekening(en)", "plan(s)" or "layout(s)" ("plan" yes, "plank" or "floorplan" no), or starts with "GA" followed by `-`, `_` or a space. A PDF with such a name is filed as a drawing without reading it.
  - Anything else is refused with a clear message.
- **Duplicates by file hash** (sha256) per project, for lab reports (`lab_report.source_sha256`), photos and documents: skipped with a message.
- **Documents:** new table `document`, additive, on old files too. `kind` is one of `ga_drawing`, `previous_ihm`, `sdoc_md`, `sds`, `other`, so P8 can reuse it. `status` is filed, ask or unreadable_lab.
  - Files are stored as received under `<data>/docs/<object>/<sha256>.<ext>`.
  - `GET /api/document/<id>?object=` serves them only for their own project.
  - Listed on the **Desk research** tab. Adds, changes and moves are logged and never mark lab proposals out of date.
- **Wrong guesses:** one click, **Move to drawings / Move to photos**, logged.
  - A photo that filled a registered photo number (e.g. F-012) keeps that number and its link when its file is moved to the drawings; it is "photo missing" again (found in the browser check; test).
  - A drawing image moved to the photos goes through the photo flow (numbered, proposed link).
- **Progress:** the browser sends the files one at a time, with a progress bar under the tabs on every page, so the page stays usable. Closing the browser tab while files are left asks first. The batch does not survive closing the tab: that would need a server-side job queue (not built).
- **Summary:** lab reports (lines, linked by rules, proposed by AI, needing you), photos (linked, needing you), drawings filed and the link-check count, each with a button to the right tab.
  - When the AI was not used, one line says why: "The AI service was not available" (connection failed) or "No AI answer for these reports (stand-in mode)" (replay). Processing completes with the rules either way.
- **Not changed:** a lab PDF still holds the lock while the AI step runs (as before). With Groq that can block other windows for a few seconds per report.
- **Out of scope:** the intake form upload.
- **Tests:** new `app/test_uploads.py` (13). Browser checks in local headless Chrome, demo data only: 9 of 9.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-11-21: Intake in sections and the desk research page, into Project Information, 2.2 and Appendix C (made at Tasnim's request, for Ivan to review)

- **Why:** Rolf's work process: assignment → project → object → survey location (kept apart from the object) → desk research. The template's Project Information, 2.2 and Appendix C come from these.
- **Intake** (`app/static/index.html`, `james/store.py`):
  - Sections Assignment, Project, Vessel and Survey location. Fields used in the report are marked "in the report"; the rest is folded under "More".
  - New fields (contact, reason, scope, planned work, survey type, flag, year built, yard, operator; port, yard/terminal, quay/berth, dock, country, dates) are kept in the existing `info` JSON, so there is no new table (agreed). Older projects get them empty.
  - **Survey Location** in the report is made from the parts: quay, dock, yard, port, country. The full survey table stays parked (Chunk 7).
- **New project from intake alone:** "New project" opens the intake page in new mode (`#/new`); the old dialog is gone. One "Create project" saves everything. Name, project number and port or country are needed.
- **Vessel reuse:** when the IMO number (digits only) matches an earlier project, one click "Copy vessel details from survey J-26-014" fills name, type, flag, year built, yard, owner and operator in the form. Nothing is saved until Save.
- **Desk research page:**
  - Documents with a chosen kind. `maintenance_record` was added to the kinds, and the kind can be changed per document.
  - Desk findings: document, supplier/component, hazardous material present (yes/no/unknown), remark.
  - Consultation: three fields per row (Consultation, Name & Rank, Results).
  - Both are new additive tables, saved field by field, with add and remove rows. Every add, change and removal is logged in `register_log` and does not mark lab proposals out of date.
- **Export** (`app/export_odt.py`), from an export of the real template that Tasnim checked:
  - **Project Information:** rows **IMO Number**, **Flag** and **Year Built** are added right after Vessel Name, by copying that row (a project-specific table). **To confirm with Rolf** (question 19; Lloyd's requires the IMO number on the cover). Switch: `vessel_rows` in `app/report_options.json`.
  - **2.2 consultation table** (under "2.2 Results Client/Manager Consultation and Desk Research", header Consultation | Name & Rank | Results): one row per consultation. It is filled **by column position**, because the placeholder names did not come through in the message; a cell without a placeholder keeps its fixed text. No consultation leaves one row of "–".
  - **2.2 desk findings:** a table Document | Supplier/Component | Hazardous material present | Remark is inserted after "... presented in the following tables.", built from the consultation table's own styling. **To confirm with Rolf** (question 20). Switch: `desk_findings_table`.
  - **Appendix C:** a list of the desk research documents (name and kind), after the heading. **To confirm with Rolf** (question 21). Switch: `appendix_c_list`.
  - `docs/context.md` said the consultation table was in 2.1; corrected to 2.2.
- **Fixed on the way (an older bug):** a value a user typed with angle brackets, such as "Gasket <see drawing>", looked like a template placeholder once escaped (`&lt;see drawing&gt;`). The export's last pass then blanked it to "–". All user text now writes `<` as `&#60;`: the same character in Word and LibreOffice, never a placeholder (test).
- **Not checked:** the real template (in `context/`). The fixture in `app/test_export.py` has the same parts (a Vessel Name row, the 2.2 heading, table and sentence, an Appendix C heading).
- **Parked (agreed):** drawing markers on a GA drawing (a separate step), regulatory advice, fieldwork on site.
- **Tests:** new `app/test_intake.py` (13). Browser checks in local headless Chrome, demo data and the fixture template: 8 of 8.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-12-01: R2 and R3, measuring against Rolf's sample report and the first pages (made at Tasnim's request, for Ivan to review)

- **R2, measuring stick:** `tools/compare_structure.py` compares an export with Rolf's sample report on structure only (headings, table header rows, Source Record field labels, caption patterns, footer) and prints one score. It never prints cell content, so the score can go in the repository. Baseline in `docs/real-report-gap.md` §8.
- **R3, first pages** (`app/export_odt.py`, `app/server.py`):
  - Cover: the vessel name under the title instead of the template word "Object"; label "Internal Authorization" instead of "Interne autorisatie"; the leftover word "Titelblad" removed (its page break stays); "On behalf of James: <technical responsible person>", and the date when the report is signed.
  - Footer: "Project nr. <no> | <vessel> | <type>" as in Rolf's report; the tabs and page number stay.
  - Units: m² and m³ instead of m2 and m3, L instead of l, in quantity and unit values.
  - Vessel Type keeps the type only. Older projects wrote "General cargo · NL"; the flag is split off and used as Flag when no flag is stored.
  - Report Version "1.0" for a first version (was "0" before signing, "1" after).
  - **Bug fixed:** "No desk research documents recorded." landed under 1.2. The template has empty, self-closing headings (`<text:h …/>`), and the Appendix C and 2.2 patterns started at one of those. Patterns now start at real headings only. Found and tested with the real template, which also showed a second bug the fixture could not: the copied paragraph style kept a "/" and broke the XML. Fixed, with a test.
- **Tests:** new `tests/test_compare_structure.py` (5), `app/test_export_first_pages.py` (7); `app/test_app.py` expects version "1.0".
- **Agreed by:** Tasnim (asked for the R steps on 1 Dec). Ivan: to review.

## 2026-12-01: R4, sources the way Rolf works (made at Tasnim's request, for Ivan to review)

- **Why:** gap items 2 and 7 (`docs/real-report-gap.md`). Rolf numbers every source once (01–NN) and reports sources that were identified without a lab; he leaves "not detected" samples out of 2.3.
- **Source numbers:** a source number never changes in James (every link and the log use it). So an older `B01` is **shown** as `01` (`app/source_record.display_no`); nothing is renamed. A new project's first source is `01`, then `02`, …; an existing project keeps its own format (`B12` after `B11`).
- **New source fields** (additive columns on `source`, in `schema.sql` and `Store._upgrade`): application (the Source Record title), IHM part (I-1/I-2/I-3), IHM reference, hazardous material, identification method, identification status, accessibility, visual reference (for a source without a sample, such as "V01 – No sample taken"), reporting limit, and a photo note (why there is no photo). An old file gets the columns empty; tested twice on a file made before R4.
- **Proposals, not facts** (`app/source_record.py`): when a field is empty, James proposes a value from the approved results and the field registration only (for example "Confirmed by laboratory analysis", "EU Annex I – Asbestos"). The page shows the proposal in grey; what the inspector types always wins. The terms come from Rolf's sample report and live in `app/source_fields.json`, marked "to confirm with Rolf".
- **Status of a source:** confirmed, PCHM, not hazardous (every approved result below the threshold or not detected) or open (results still to classify). The bronbladen page shows a new pill "Not hazardous". Leaving negative sources out of 2.3 happens in the export (R5/R6), behind a setting (question 3 for Rolf).
- **Sources without a sample:** allowed (equipment documentation, markings, documents). The link check asks no lab result for them. A source may give a reason instead of a photo ("No photographs available due to restricted access."); then the link check accepts it, as Rolf's report does.
- **Conditions:** Rolf's terms added first (Generally intact, Locally worn, Slightly deteriorated, Damaged); the earlier values stay for older projects. Accessibility is a separate field (Accessible, Partially accessible, Inaccessible).
- **Bronbladen page:** the fields in the order of Rolf's Source Record, with his phrases as suggestions; the heading reads "Source 01 – <application>".
- **Demo:** source B11 (smoke detectors, identified from equipment documentation, no sample) and B10 with Rolf's PCHM wording. B09 (PBS-2, "< 2 mg/kg") now shows as not hazardous.
- **Tests:** new `app/test_source_record.py` (10); three tests updated for the new demo source, the new conditions and B09's status.
- **Agreed by:** Tasnim (asked for it). Ivan: to review. Rolf: the terms and the treatment of negatives (question 3).

## 2026-12-01: R5/R6, the report in the layout of Rolf's sample report (made at Tasnim's request, for Ivan to review)

- **Why:** gap items 1, 3, 4 and 5. Rolf's report is built per SOURCE for the whole project; James built it per lab report.
- **What:** new `app/export_sources.py`, used by `app/export_odt.export` when `report_options.json` has `source_layout: "sample_report"` (the new default). `"template"` gives the old export, unchanged (tested).
  - 2.3.x: one Source Record per source ("Source 01 – Exhaust pipe"), its fields in Rolf's order, "Conclusions and Recommendations", "Photographic Record" with "Overview | MM-1" / "Detail | MM-1" captions, or the photo note.
  - Part I tables I-1/I-2/I-3: one row per source, No. = source number, the code and finding in Remarks.
  - Table 15 (counts per classification) and Table 16 (Table B sources, sorted by B line) rebuilt in the style of the template's Table 16. "A total of N source records have been established."
  - Restrictions table: PCHM and partly accessible sources, R01, R02, …
  - Appendix A (drawing references), B (certificates, including sources left out of 2.3), C (desk documents).
- **Settings, for Rolf to decide:** `show_negative_sources` (false), `vessel_rows`, `desk_findings_table`, `appendix_c_list`, `summary_paragraph` (all false, as in his sample).
- **Two new paragraph styles** (`JamesSourceH4`, `JamesSourceH5`) for the Source Record headings: the template's own heading prints like body text.
- **Only approved results** reach the report; empty fields carry James's proposal from R4. Nothing is decided by the export.
- **Score:** headings 35/94, tables 8/20, record fields 12/19 (was 21/94, 7/20, 1/19). The demo has 7 reportable sources against 33 in Rolf's sample.
- **Tests:** new `app/test_export_sources.py` (12); `app/test_export.py` checks the new layout on the real template and keeps the old layout behind the setting.
- **Agreed by:** Tasnim (asked for it). Ivan: to review. Rolf: the settings above.

## 2026-12-01: R7, the 15 substance groups of Rolf's sample report (made at Tasnim's request, for Ivan to review)

- **Why:** gap item 6. Rolf's 2.3 has 15 sections (2.3.1 Asbestos … 2.3.15 Refrigerants (Non-ODS)); the template has 7, and James put everything else in one "Other" section.
- **Export (new layout only):** `export_sources.add_rolf_sections` renames 2.3.2/2.3.4/2.3.5 as Rolf writes them (the template has them as plain paragraphs; they become headings) and copies 2.3.7 as 2.3.8–2.3.15. "2.3.16 Other Substances" appears only when a source fits none of the groups (TPH, VOC). An empty group says "No sources of this group were identified during the survey."
- **Which section:** `rolf_section` looks at the approved findings first, then the sample code (PFAS-1 goes to 2.3.14, not to PFOS), then the hazardous material the inspector wrote, then the fieldwork tab.
- **New substances** in `app/ihm.py` and `app/thresholds.json`: PBB 50, PBDE 1000, PCN 50, SCCP 10,000 mg/kg (Table B), PFAS and non-ODS refrigerants (no table). All marked **TO CONFIRM BY RVL**. New prefixes AF, PBB, PBDE, SCCP, PCN, REF; their fieldwork tab stays Other. PFAS keeps its PFOS tab (question 17) but gets its own report section.
- **Appendix titles** A, B and D as in Rolf's report; also replaced in the table of contents text.
- **Code style:** `report_options.json` `code_style` = "MM-1" (Rolf, 6 Nov). "MM01" is what his sample report writes. Only the first code of an empty group follows it; a project keeps its own style; the lab's code is never changed. Question for Rolf.
- **Linker:** not changed. dev 8/0/2/2, dev2 8/0/2/1, dev3 8/0/2/0 (correct/wrong/abstained_ok/abstained_missed): zero wrong links, same as before. Hold-out not used.
- **Score:** headings 46/94 (was 35).
- **Tests:** `app/test_export_sources.py` now 22; `app/test_export.py` checks the new sections on the real template.
- **Agreed by:** Tasnim (asked for it). Ivan: to review. Rolf: thresholds, code style, section wording.

## 2026-12-01: Test data from Rolf (data_from_rolf/)

- Rolf provided data_from_rolf/ for testing; stated fictional; consent given [week of 23 Nov] (Tasnim fills in the exact date).
- **Kept out of Git** (`data_from_rolf/` in `.gitignore`) until we decide whether it becomes a test set.
- Until Rolf confirms in writing: no content from it in code, tests, docs or commits, and the AI provider stays on replay.
- **Agreed by:** Tasnim.

## 2026-12-01: Dashboard tile for Desk research shows real counts (made at Tasnim's request, for Ivan to review)

- **Why:** the Desk research tile still said "Not built yet", although the Desk research page works since 21 November. The user manual had to explain this away.
- **What:** `app/static/index.html`, new `deskCard()`. The tile now shows "N documents · N consultations" and the number of desk findings. When nothing is added yet, it says "Nothing added yet". Files waiting for the "lab report or drawing?" answer make the tile open (amber). It uses only data the page already had (`documents`, `consultation`, `desk_findings`); no server change.
- **Tests:** `app/test_intake.py` (1 new). App suite 171 of 171. Browser check (local headless Chrome, demo data): empty project, then after one consultation.
- **Agreed by:** Tasnim (asked for it). Ivan: to review.

## 2026-12-06: One Scaleway client (Ivan's); every saved run says what it cost

- **Client decision:** Ivan's `ai/james_ai/client_scaleway.py` (merged, with the spending guard) is the only Scaleway client. Tasnim's uncommitted `ai/james_ai/client_ai.py` and `tests/test_client_ai.py` are dropped: they did the same thing with other setting names (`JAMES_AI_API_KEY`), nothing in the app or `compare.py` used them, and their tests gave 2 errors. They were moved to `../james-backup/`, outside the repo, not deleted. `list_models.py` is kept, now Scaleway only, with `SCW_SECRET_KEY` and Ivan's API address.
- **Usage kept:** `ScalewayClient` keeps the usage record it already logs (same fields: tokens, estimated cost, prompt version and fingerprint; never prompt, answer or key). It also keeps a per-thread list, so `propose()` gives each `AiRun` only the records of its own run, also when the app's request threads share one client. Checked first: no worker threads or pools anywhere around the AI calls.
- **Run files:** `compare.py --save` adds `usage`, `calls`, `tokens_in`, `tokens_out`, `cost_eur`, `cost_per_100_lines`.
  - Replay: zeros. Fully answered from memory: 0.0 (no call, known price).
  - A model without a price in `PRICES_PER_MILLION_EUR`: `null` + `cost_note`, never 0 or a guess.
  - Groq: `null` + "usage not recorded for Groq" (zeros would look free).
  - Old run files still load.
- **Note:** a comparison sends every lab line to the AI, so its cost per 100 lines is an upper bound; the app's hybrid sends only unclear lines.
- **Docs:** `docs/using-scaleway.md` rewritten with Ivan's setting names and the new fields.
- **Tests:** `tests/` 196 (2 errors) → 195, all pass (14 old tests of the dropped client out; 7 new in `test_client_scaleway.py`, 6 in new `test_compare_usage.py`). `app/` 171, unchanged. No network, no key: Scaleway is faked.
- **Agreed by:** Tasnim. Ivan: to review (`client_scaleway.py` is his code).

## 2026-12-06: Two privacy gaps found by the DPIA quick scan (for Ivan to review, not fixed)

- **Why:** found while writing `docs/report/05-dpia-quick-scan.md` (risks R6 and R10). Both are in `app/`, so they are Ivan's to decide and fix; nothing was changed.
- **R6, EXIF in image drawings:** photos are re-saved without EXIF (`app/photos.py` lines 66–79), but a JPG or PNG filed as a drawing is stored exactly as received (`app/uploads.py` line 63), so it keeps its EXIF data, GPS included. Proposal: strip EXIF from image drawings as well (PDFs stay as they are).
- **R10, plain-text passwords:** `JAMES_USERS` holds name:password pairs as plain text in `/etc/james.env` (`app/auth.py` lines 4–6; `docs/hosting-scaleway.md` line 19). The file is root-only and the comparison is constant-time, but a copy of the file reveals every password. Proposal: store only a password hash (for example PBKDF2 from the standard library) and compare against that.
- **Agreed by:** Tasnim (asked for it to be logged). Ivan: to review.

## 2026-12-07: Merged tasnim/rolf-report into tasnim/ai

Merged tasnim/rolf-report into tasnim/ai on 7 Dec. The R3–R7 app/ changes are still waiting for Ivan's review before they go to the hosted version on Scaleway.

Both branches had built a different `tools/compare_structure.py`. The 1 Dec version stays under that name (it measured R2–R7 and `tools/compare_text.py` uses it); the 6 Dec version is now `tools/compare_layout.py`. Their scores are not comparable.

## 2026-12-07: A source without a lab sample follows the inspector's choice (made at Tasnim's request, Ivan: to review)

**Problem.** A source registered with a "not sampled" sample (for example `EI-1`, smoke detectors identified from their marking) was always PCHM. James checked "every sample not sampled" before it looked at the inspector's own identification status, so an inspector's "Confirmed by equipment documentation" was overruled. Found in the run-through of the fictional Zeemeeuw kit and in the local rebuild of Rolf's sample dataset (6 equipment/document sources that Rolf reports as confirmed came out as PCHM).

**Decision.**
- `app/source_record.py` `status_of`: an inspector's "PCHM" still wins first; then, for a source without lab results, an inspector's "Confirmed …" (or assessment "confirmed") makes it confirmed; without such a choice it stays PCHM. James never confirms by itself.
- `proposed`: the identification method follows the code family: `EI` → "Equipment identification and review of manufacturer material information", `DR` → "Documentary evidence", others keep "Visual assessment; no safe access for sampling".
- `app/ihm.py` `SAMPLE_TYPES`: `EI`, `DR` and `VI` get "… no material sample taken" instead of "Bulk material sample".

**Not changed.** James does not suggest the substance for such a source (for example "smoke detector → radioactive"); the inspector still chooses it.

**Tests.** 3 new tests in `app/test_source_record.py` (they fail on the old code). `app/` 211 → 214 OK, `tests/` 209 OK.

## 2026-12-07: Cybutryne is its own substance; an AF code no longer means TBT (made at Tasnim's request, Ivan: to review)

**Problem.** In the local rebuild of Rolf's sample dataset, source 06 (cybutryne, sample AF02) came out as "Organotin compounds (TBT)". James did not know the word cybutryne, so it fell back on the sample code, and `AF` was wired to TBT. It then compared the value with TBT's 2,500 mg/kg instead of cybutryne's 1,000 mg/kg. A wrong value that looks right: the worst kind of error (CLAUDE.md rule 2).

**Decision.**
- `app/ihm.py`: "cybutryne" and "Irgarol" are read as cybutryne. `AF` is removed from the code hints: an anti-fouling code can mean TBT or cybutryne, so without a substance in the result the inspector classifies. AF still sorts into section 2.3.8.
- `app/thresholds.json`: cybutryne, Table A, 1,000 mg/kg, as in Rolf's sample report. **To confirm with Rolf**, like every threshold in that file.
- `app/source_fields.json`: reference "EU SRR Annex I | IMO Table A-4", name "Cybutryne".
- `app/export_sources.py` and the Part I table line A-4: cybutryne next to TBT. The A-4 label stays the template's wording ("… Organotin Compounds"): to update with Rolf.

**Seen on the way, not changed.** A value written "1,850" is read as unclear on purpose (Dutch comma = decimal, English comma = thousands), so the inspector reads the certificate. Rolf's sample report uses English thousands separators; question for Rolf: which style do his labs use?

**Tests.** 3 new or extended tests (2 fail on the old code). `app/` 214 → 217 OK, `tests/` 209 OK. Rebuild: AF02 now "Cybutryne", Table A-4.

## 2026-12-07: A % w/w value is read as mg/kg, checked against the mg/kg value on the same line (made at Tasnim's request, Ivan: to review)

**Problem.** James took the first number of a lab result. "Total Pb: 98.0% w/w (980,000 mg/kg)" gave "units differ, inspector compares"; "Total Pb: 38,500 mg/kg (3.85% w/w)" gave "38,500 is unclear". In the local rebuild of Rolf's sample dataset this kept lead, cadmium, SCCP, PBB and PBDE sources open although the line itself holds the answer.

**Decision** (`app/ihm.py`).
- For a substance with a mg/kg threshold, a clear % value is read as mg/kg: 1 % = 10,000 mg/kg. Asbestos stays in %.
- When the line also gives a mg/kg value, it must agree with the % (within 1 %), under either reading of its comma. "38,500 mg/kg (3.85%)" is therefore clear. If they disagree, the inspector reads the certificate.
- A number that starts with 0 is never read as thousands: "0,010" is always 0.01 (it was "unclear" before, e.g. "PFOS: <0.010 mg/kg").
- Unchanged: a line with only "1,850 mg/kg" stays unclear.

**Tests.** 1 new test with 9 cases (fails on the old code). `app/` 217 → 218 OK, `tests/` 209 OK. Rebuild: confirmed sources 8 → 15; the 10 still open are PCB "detected" without a value (3), an unclear comma without a % (5: Cr(VI), HBCDD ×2, TBT, cybutryne) and PAH/PFAS, which are not in Table A/B (2). All are for the inspector, by design.

## 2026-12-08: "n.d." only counts as a word of its own (made at Tasnim's request, Ivan: to review)

**Problem.** The rule for "not detected" also matched the letters "nd" inside ordinary words. "Total HBCDD (α-, β- **and** γ-HBCDD): 1,500 mg/kg" was read as not detected, so two HBCDD sources came out "not hazardous" in the rehearsal of the James Discovery demo. The same would happen with "found", "band", "sand". A wrong answer that looks right, turning a hazardous material into a harmless one (CLAUDE.md rule 2). The Dutch "Asbest niet aangetoond" was only recognised *because of* this bug ("aangetoo**nd**").

**Decision** (`app/ihm.py`, `NOT_DETECTED`). "n.d." / "nd" counts only as a word of its own. "niet aangetoond", "niet gedetecteerd" and "no … detected" (Rolf's "No asbestos detected") are named explicitly; "absent" only as a whole word.

**Tests.** 1 new test with 9 cases (fails on the old rule). `app/` 218 → 219 OK, `tests/` 209 OK. Demo rehearsal: HBCDD01 and HBCDD02 no longer "not hazardous".

## 2026-12-08: Lab results: open lines first, decided lines fold away, the next line comes up (made at Tasnim's request, Ivan: to review)

**Problem.** After approving a line it stayed where it was and the page kept it in place, so with 25 lines the inspector had to keep scrolling down to find the next open one. Tiring in a real report and in the demo.

**Decision** (`app/static/index.html`, Lab results).
- "To decide (n)" at the top holds only lines without a decision (still "Needs your attention" first, then "Certain links").
- "Decided (n of total)" at the bottom, folded shut (it stays open if the inspector opened it). "Change decision" still works from there and moves the line back up.
- After approve, link or reject, the page shows the next open line under the top bar, with its Approve button focused. After the last one: the first open line. When all are decided: "All n lines decided" with a link to the Source Records.
- Unchanged: one decision per line, signed. No "approve all" (DPIA risk R2, over-trust); a test guards that.

**Tests.** New `app/test_lab_page.py` (3 tests; the "next line" rule runs in Node, skipped when Node is missing). `app/` 219 → 222 OK, `tests/` 209 OK. Checked in a test James with 6 of 25 lines approved: 19 to decide on top, 6 in the folded pile.

## 2026-12-08: More lab column names, and one certificate for the whole report (made at Tasnim's request; `james/extract.py` with Tasnim's consent, Ivan: to review)

**Problem.** Rolf tested app.james.report with a fictional lab certificate (columns Sample | Source | Material | Simulated result, "Certificate: …" above the table). James read 0 lines: it finds the results table by its column names and knew neither "Material" nor "Simulated result". With those renamed, the unknown "Source" column (B1, B2) was glued onto the sample code ("MM-1 B1"), so the link would fail.

**Decision.**
- `james/extract.py`: "Material" is a description column; any header that ends in "result" ("Simulated result", "Test result", "Resultaat") is the result column; "Source" is a column of its own.
- `ai/james_ai/linker.py`: a certificate above the table ("Certificate:", "Certificate number:", "Certificaat:") belongs to every line when the table has no certificate column. A certificate column always wins.

**Tests.** 3 new tests in `tests/test_lab_columns.py`, one with a PDF in this layout (2 fail on the old code). `tests/` 209 → 212 OK, `app/` 222 OK. Both demo lab reports read as before.

**To do.** app.james.report runs the old code: Ivan has to put this version on the server before Rolf can try again there.

## 2026-12-08: upload.sh never sends Rolf's data to the server (made at Tasnim's request, Ivan: to review)

**Problem.** `deploy/scaleway/upload.sh` packs the whole project folder with `tar`, which also packs files that git ignores. On Tasnim's computer that included `data_from_rolf/`, `data_from_rolf.zip` (Rolf's test data, not approved for use outside this computer) and the local `photos/` folder. Found before anyone ran it.

**Decision.** `upload.sh` excludes `*data_from_rolf*` and `./photos` (besides `data`, `.db`, `.git`, `context`, `.venv`), and checks the package before copying: if it still holds Rolf's data, local uploads or a database, it stops and copies nothing. `docs/hosting-scaleway.md` says so.

**Checked.** Dry run without copying: 232 files, none of Rolf's data. With the exclusion removed on purpose, the check stopped and removed the package.

## 2026-12-08: A lab report in a project without samples no longer crashes James; notes under the table are not lab lines (made at Tasnim's request, Ivan: to review)

**Problem 1.** Rolf uploaded a lab report to app.james.report before any sample was registered. The linker crashed (IndexError on an empty register), the request got no answer, and the screen showed "refused by the server (502)". The AI step would also have stopped: the contract requires a non-empty register.
**Problem 2.** A sentence under the table ("For software testing only. …") ran across the columns and was read as a 7th lab line.

**Decision.**
- `ai/james_ai/linker.py`: with an empty register every line gets "no link" with the reason "the sample register of this project is empty: register the samples on Fieldwork first, then let the agent read the report again".
- `ai/james_ai/hybrid.py`: with an empty register the AI is not called; the rules' "no link" is the answer. The contract itself is unchanged.
- `james/extract.py` (with Tasnim's consent): a code cell of three or more words with an ordinary lower-case word in it is running text, not a sample code, and is skipped.

**Tests.** 3 new tests and 1 extended (all four fail on the old code). `tests/` 212 → 214 OK, `app/` 222 → 223 OK. Rolf's test certificate: 6 lines; in an empty project "no link" with the reason; after registering MM-1 to MM-6 and reading again, all 6 linked with certificate DEMO-2026-FW01.

**To do.** Put this version on app.james.report (`bash deploy/scaleway/upload.sh <IP>`).

## 2026-12-13: Removing mistakes, phase 1: a photo, a document or drawing, a lab report (made at Tasnim's request, Ivan: to review)

**Why.** Rolf asked (13 Dec) for a way to remove mistakes. James deleted almost nothing on purpose (rule 5: decisions are append-only). This phase adds removal without breaking that rule.

**Decision.**
- One route, `/api/remove`, in two steps: `preview` (what exactly goes, or why it is protected and what the inspector can do) and the removal itself. Every removal needs a named inspector and a reason, and writes one line in the project log (who, when, what, reason; no file content). The screen shows the preview in a dialog inside the app, with a required reason; a protected item shows only the explanation.
- **Photo:** the row, its file and thumbnail go. **Document/drawing:** the row and its file go; desk findings keep their text, only the link is cleared. A file is deleted only when no other row of the project still uses it (same stored name = same SHA-256).
- **Lab report without decisions:** its lines and the report are deleted. **With decisions: soft removal.** The report is marked removed (`removed_at`, `removed_by`, `removed_reason`) and disappears from every screen, the link check, the dashboard counts, the export and the duplicate check, so the same PDF can be uploaded again. Every approved or corrected line gets a new decision "rejected" with the note "withdrawn: report removed – <reason>"; old decisions are never erased. Practice reports get no withdrawals.
- **Stored PDF of a soft-removed report:** James never stores lab PDFs, only the extracted text (`raw_text`). That text stays in the database with the kept lines and decisions until the whole project is deleted (phase 3): removed from view, deleted with the project, in line with the DPIA.
- **Protected after signing:** a signed lab report, a linked photo of a project with a signed report, and every document of such a project (Appendix C lists them all). James has no way to correct a signed report (no unsign, no new version), so the message says: "Correcting a signed report is not possible in James yet: ask the team."
- **Fixed on the way:** "Move to drawings / photos" left the old file on disk. It now deletes it when unused.
- **Not counted as AI errors:** nothing in `ai/` or `tools/` reads decisions (scores and the iteration log use the test sets only). In the app, removed reports are left out of every count; a test checks that another report's figures do not change.

**Open questions for Rolf** (to the DPIA list in phase 4): how should a signed report be corrected; how long must signed reports be kept.

**Tests.** New `app/test_remove.py` (13 tests). `app/` 223 → 236 OK, `tests/` 214 OK. Checked in a test James on port 8001 with the Zeemeeuw kit: photo, drawing and lab report removed over the screen's own routes, reason required, the same lab PDF read again afterwards, one log line each, files on disk 11 → 10.

## 2026-12-13: Removing mistakes, phase 2: a sample, a source, and the Unlinked photos list (made at Tasnim's request, Ivan: to review)

**Decision.**
- **Sample.** Protected when ANY current decision on a report that is not removed links to it (approved, or corrected, also a correction made on another lab line). The message names the line and says what to do first: "Lab results → Change decision → Reject or link elsewhere" (a new logged decision). In a signed report: "Correcting a signed report is not possible in James yet: ask the team." On removal the sample row goes; its photos are unlinked (sample and source cleared) and stay under the new **Unlinked photos** list on the photos page; a "photo missing" row without a file that exists only for this sample goes too; the source stays (the dialog says when it is left without samples). Lab lines that only proposed the sample get the existing "registration changed, read again" warning.
- **Source.** The dialog lists its samples and the inspector must choose: move them to another source (each move logged; their photos follow) or remove them too (only when none of them is protected; the message names the one that blocks it). A source with a sample in a signed report cannot change at all. Photos linked only to the source are unlinked.
- **Numbers and codes are never reused.** A removed source number is never given out again: the next source after removing 03 is the next free number, so the report keeps the gap (numbers never change, R4). A removed sample code is not suggested as the next code; the inspector may still type it, and then the log line says "code reused after removal". Both come from the project log ("source removed", "sample removed"), no extra table.
- **Photos page.** "Unlinked photos (n)" first, each with its link and "Remove…", then "Linked photos (n)".
- Every removal: a named inspector and a reason, one log line (who, when, what, reason; the Source Record text is not copied into the log).

**Tests.** 10 new tests in `app/test_remove.py` (23 in all), among them: a photo unlinked by removing its sample shows in the Unlinked list; line 3 proposed MM-2 but was corrected to MM-1, so MM-1 cannot be removed; after removing source 03 the next new source is 04; a removed code is not suggested, and typing it logs "code reused after removal". `app/` 236 → 246 OK, `tests/` 214 OK. Checked in a test James on port 8001 with the Zeemeeuw kit: MM-1 protected with its line named, MM-3 removed and its photo under "Unlinked photos (2)", source 02 moved to 01, the next new source is 10 (02 stays a gap), the next suggested code is MM-4.

## 2026-12-13: Removing mistakes, phase 3: delete a whole project, and the Deleted projects list (made at Tasnim's request, Ivan: to review)

**Decision.**
- **Delete project** (Intake page, "Delete this project…"): a dialog with the counts, a warning when the project has a signed report ("keep the exported .odt first") or is the last project, and the project number typed exactly. A named inspector is required. Route `/api/project-delete` (preview, then the delete with `confirm_project`).
- **What goes**, in one transaction: decisions, history entries, sign-offs, lab lines and lab reports (soft-removed ones and their kept text included), photos, documents, consultations, desk findings, sources, samples, the project log and the project itself. Then the folders `photos/<id>/` and `docs/<id>/` (checked to sit inside the data folder), then the project's AI proposals, practice answers and agent log lines in memory.
- **Before it goes:** one line in the new table `deletion_log`, kept outside the project: project number, who, when, counts, had a signed report, and the project's internal number. Nothing else (no vessel name, no content). The projects page shows these lines read-only under **Deleted projects**.
- **A deleted project's number is never given to a new project.** Before this, SQLite could hand the highest number out again, so a window that still had the deleted project open would have landed in a new one.
- **A second inspector** who still has the deleted project open gets, on the next request, status 410 with "This project (<number>) was deleted by <name> at <time> (UTC)" and the screen goes back to the projects list; no error page.
- The fallback project moves to another one; deleting the last project creates the demo ship again, so James always has a project.

**Where else project data can be (checked 13 Dec).** Exported .odt files are made in memory and never stored on the server (copies people downloaded are on their own computers). PDF reading uses a temporary folder that is deleted right after. `JAMES_AI_USAGE_FILE` holds only the day, the number of calls and tokens. The Scaleway usage log line holds no prompt, answer or report number. Request logging is off; only a crash writes a traceback (program lines). **Backups are outside James:** `deploy/scaleway/backup.sh` copies everything to the computer of whoever runs it, and Scaleway snapshots are not switched on yet (docs/hosting-scaleway.md). A deleted project is removed from James at once and from backups only when they expire.

**For Ivan to answer:** how long are backups and snapshots kept (or: will they be switched on, with what retention)? That period goes into the DPIA quick scan in phase 4 ("removed from backups when they expire after <period>").

**Tests.** 9 new tests in `app/test_remove.py` (32 in all): deleting A leaves B and its files untouched; no row or file of A remains; one deletion_log line with counts and no vessel name; a wrong or missing number or name deletes nothing; a signed project warns and is logged; a deleted number is never reused; the fallback and the demo come back; a second inspector gets 410 with who and when (over HTTP, including the preview route). `app/` 246 → 255 OK, `tests/` 214 OK. Checked in a test James on port 8001 with the Zeemeeuw kit: 23 files and both folders gone, the demo project untouched, the second window got the message, Deleted projects shows the line. An older database file gets the new table automatically.

**Found during the check:** the preview route crashed (no report number set), because the tests called the code directly. Fixed, and the HTTP test now also calls the preview route.

## 2026-12-13: Removing mistakes, phase 4: documents, and an overview of the four phases (Ivan: to review)

**Overview for Ivan's review.** Rolf asked (13 Dec) to delete projects and remove mistakes. Built in three phases on `tasnim/ai`, each with its own entry above and its own commit:
1. Remove a photo, a document or drawing, a lab report (soft removal when it has decisions) — commit `7313724`.
2. Remove a sample or a source; the Unlinked photos list; numbers and codes never reused — commit `6e69890`.
3. Delete a whole project with a typed project number; the Deleted projects list; a second window told who deleted it — commit `0498551`.

The rule that stays: decisions are never erased. What was approved is withdrawn by a new logged decision; what is in a signed report cannot be removed. Every removal needs a named inspector and a reason, and writes one log line without file content.

**Documents updated.**
- `docs/report/05-dpia-quick-scan.md` (+ PDF): risk R7 down from High to Medium (deletion by hand exists; retention periods still open); new section 8 "Removing and deleting"; open questions for Rolf: retention period for signed reports, how long the deleted-projects list is kept, how a signed report should be corrected; backups: "removed from James at once, removed from backups when they expire after a period still to be set (to confirm with Ivan)".
- `docs/report/06-how-james-works.md` (+ PDF): version 2 with section 6 "Removing mistakes and deleting a project"; the screen table, the certificate (read from the top of a lab report since 8 Dec) and the smoke-detector route (since 7 Dec) brought up to date.

**Open for Ivan:** the backup and snapshot retention period (for the DPIA); review of the six removal-related app/ and james/ changes; putting this version on app.james.report (`bash deploy/scaleway/upload.sh <IP>`).

## 2026-12-13: The reason for a removal is optional (Tasnim's decision, Ivan: to review)

**Change.** Tasnim tried the remove dialog and decided the reason should not be required. The field stays, now marked "Reason (optional)". A named inspector is still required, the preview and the one log line stay. With a reason the log line ends in "reason: …"; without one it has no reason part. A lab report removed without a reason withdraws its approvals with the note "withdrawn: report removed".

**Trade-off, for the record.** Without a reason the log says who removed what and when, but not why; that is less helpful when someone checks a removal later.

**Files.** `james/store.py` (`_who_why`, `_because`), `app/server.py` (preview text), `app/static/index.html` (label, no check), `app/test_remove.py` (the "refused without a reason" tests now check that it works and the log line has no reason), `docs/report/05-dpia-quick-scan.md` and `docs/report/06-how-james-works.md` (+ PDFs). Tests: `app/` 255 → 256 OK, `tests/` 214 OK.

## 2026-12-13: A calm Lab results page (Tasnim's design, Ivan: to review)

**Change.** The Lab results page shows each line as one card with only what the inspector needs to decide. The card has a title ("Line 3 · M-03 → MM-3"), the result, one "why" sentence, the facts (source, certificate, photo), and the buttons Approve, "Link to another sample" and "Reject". A note is asked for only after "Link" or "Reject", and it is then required. The checks go behind "Details". Every line has one status: Approved (green), To review (no colour), Needs check (amber: notation, description, certificate, confidence or the AI step does not add up), No match (amber), Rejected and Withdrawn (grey). A line linked by hand shows as Approved with "Linked by hand to …". Colour means status only. One font, two weights, one radius, no shadows. The light theme is the default, with a dark theme. Both are built from the same CSS variables and every text pair meets WCAG AA (lowest contrast 5.06).

**Technical text hidden.** The linker reason, "AI call failed", the "%" scores and the prompt fingerprints are no longer shown to inspectors. A team-only debug mode (Settings, off by default) shows them inside Details. A failed AI step is invisible to the inspector; the line keeps the rules' proposal and its normal status.

**The "why" sentence** is built in `app/line_review.py` from facts the line already has: the code the lab wrote, the register, the linker's flags and the description score. It says "matches" only when the score is at least 0.5, "only partly matches" from 0.2, and otherwise "does not match".

**Files.** `app/line_review.py` (new), `app/server.py` (the fields status, why and debug, and the counts to_review, needs_check and no_match; the decision routes are unchanged), `app/static/index.html` (tokens, Settings with theme and debug mode kept in localStorage, the new card, the table without the Analysis column), `app/render_cards.js` (new: renders the cards with the page's own code, for tests and screenshots), `app/test_line_review.py` (new, 13 tests: every sentence template, and no template says more than the facts), `app/test_lab_page.py` (5 new: no technical text with debug off, debug text only inside Details, the theme kept after a reload). Tests: `app/` 256 → 274 OK, `tests/` 214 → 214 OK.

**Open for Ivan:** the other pages still use the old look (step 3, one page at a time after Tasnim's feedback). render_cards.js needs Node for its tests; without Node they skip.

**Follow-up, 14 Dec (Tasnim's feedback on the live site).** The Settings panel looked messy: the general form styles made the theme list and the checkbox large and "Debug mode" broke over two lines. Now:
- **Sun / moon button** in the top bar, next to Settings: a moon in the light theme ("Switch to dark theme"), a sun in the dark theme. One click switches; the choice is still remembered in the browser. The icons are inline SVG, with an aria-label and a tooltip.
- **Settings panel** holds only Debug mode, on one line, with a small on/off switch (still a real checkbox, `role="switch"`) and the help text below it.
- **Remove buttons** were grey text without a border. All five (photo, document, sample, source, lab report) now share one style: red text and a thin red border, light red on hover. The last button in the Remove and Delete-project dialogs is solid red, so the colour gets stronger step by step. Edit and Remove… sit side by side at the same height.
- **Focus ring** (the frame that shows where the keyboard is) is now 2px in James's green instead of black, still at least 3:1 against the background.

Tests: `app/test_lab_page.py` +4 (the button shows where a click takes you; it sits next to Settings and the panel has no theme list; every Remove button has the same style and only the dialogs are solid red; the new colours meet WCAG AA in both themes). `app/` 290 → 294 OK, `tests/` 214 OK.

**Follow-up, 14 Dec: the lab table was cut off.** On a laptop the table "as it arrived from the lab" was wider than its half of the page; it scrolled sideways, but the scrollbar was out of sight at the bottom, so the Status column looked cut off. Now the table has four columns (Lab code, Description, Result, Status). One certificate for every line is shown once above the table; otherwise each line's certificate sits under its code in small grey text, and a missing one says "Certificate missing" in red, so nothing is hidden. Codes and statuses never break in the middle. Up to 1320px wide the two halves of the page are equal (was 5 to 7); below 1100px it is one column, as before. Measured in the browser at 700, 900, 1100, 1150, 1280 and 1440px: the table is never wider than its frame. Tests: `app/test_lab_page.py` +4 (shared certificate once above four columns; different certificates under each code; a missing one said out loud; codes and status never break). `app/` 294 → 298 OK, `tests/` 214 OK.

## 2026-12-14: RVL's new templates (V.01), English and Dutch, and an export that refuses instead of dropping (Tasnim's decision, Ivan: to review)

**Change.** James now fills RVL's new final-draft templates "IHM 26-Studenten" V.01, one English and one Dutch. The report language is a choice per download, next to the download button (English by default). The file name ends in `_EN.odt` or `_NL.odt`. The Source Record layout is unchanged: the one from Rolf's sample report (about 15 fields). The new templates have a shorter 7-row record; side-by-side test pages for both layouts (both languages) went to Tasnim so she can ask Rolf which one he wants.

**Templates stay out of git.** The templates are Rolf's and contain sensitive material. They live in `templates/ihm-en.odt` and `templates/ihm-nl.odt`; `templates/` is in `.gitignore`. Which file is used: `JAMES_IHM_TEMPLATE_EN` (or the older `JAMES_IHM_TEMPLATE`), else `templates/ihm-en.odt`, else the old `context/IHM 26-.odt`; Dutch: `JAMES_IHM_TEMPLATE_NL`, else `templates/ihm-nl.odt`. On the server: `deploy/scaleway/upload.sh` leaves `templates/` out of the code package (and stops if it is ever in it), copies the two files on their own, and `setup.sh` puts them in `/var/lib/james/templates/` and adds the two `JAMES_IHM_TEMPLATE_*` lines to `/etc/james.env` once. Tests that need the real templates skip themselves when `templates/` is missing.

**A source is never lost without a word (the most important part).** Before this change, a section or table the export could not find was skipped and the export carried on. Now every "not found" stops the export with a message and no file (`ExportError`): a 2.3 section without its number, a missing Summary, 2.2, Table 15 or 16, appendix heading, footer placeholder, etc. After filling, James counts the Source Records in the finished report and compares them with the sources that should be shown; one missing, twice, or extra stops the export and names the source and its section. Example message: "Source 07 – Cold room, Insulation foam belongs in section 2.3.3 (Ozone Depleting Substances (ODS)), which James could not find in the template; 1 section(s) under 2.3 have no number … (was a heading renamed?). Nothing was exported." Tested in both languages, and with a template where heading 2.3.3 was renamed.

**Found on the way (a bug that was already there).** Appendix A, B and C (the registers) never appeared in the export: James looked for "Part of IHM" in Table 16 after it had already replaced that table, found nothing and skipped silently. They now appear, styled like Table 16.

**Sections by number, not by words.** The 2.3.x sections are now recognised by their number (2.3.4), found in a heading or in a normal paragraph (in the Dutch template they are paragraphs). Before, James counted photo grids and relied on heading styles; with the Dutch template, sources for 2.3.8 and later would have been dropped.

**Dutch words.** Where Rolf's Dutch template has a term, James uses it (Bronomschrijving, Monsternummer, Laboratoriumcertificaat, Locatie, Materiaal, Analyseresultaat, Hoeveelheid, "Conclusies en/of aanbevelingen", "Dit betreft:", Laboratoriumresultaten, Certificaatnummer, Analysemethode, Opmerkingen, "Hoeveelheid (±)", "Bron <nr> – PCB"). Everything else is James's own Dutch, in `app/report_lang.py` (`OWN`), **for Rolf to check**:
- Source Record labels: IHM-categorie / referentie, Gevaarlijke stof, Dekniveau / locatie, Materiaal / toepassing, Identificatiemethode, Monsternummer / visuele referentie, Analysemethode / analyseresultaat, Rapportagegrens, Identificatiestatus, Geschatte hoeveelheid, Conditie / bereikbaarheid, Tekeningreferentie, Fotografische registratie, Overzicht.
- Identification and status: Materiaalbemonstering en laboratoriumanalyse; Visuele beoordeling; geen veilige toegang voor bemonstering; Identificatie van de installatie en beoordeling van fabrikantgegevens; Installatiedocumentatie; Documentair bewijs; Bevestigd (door laboratoriumanalyse / door installatiedocumentatie / documentair / visuele identificatie); Niet gevaarlijk: onder de grenswaarde.
- Condition and access: Bereikbaar, Gedeeltelijk bereikbaar, Niet bereikbaar, Overwegend intact, Plaatselijk versleten, Licht verouderd, Beschadigd, Goed, Verweerd, Onbekend.
- Samples and fixed phrases: Materiaalmonster, Visuele registratie, "Visuele inspectie / Identificatie van de installatie / Documentonderzoek; geen materiaalmonster genomen", Niet van toepassing, Niet geanalyseerd — PCHM, Nog te bepalen, Nog toe te wijzen, Geen foto's beschikbaar., Concept / Definitief, "Concept: nog niet geautoriseerd", PCHM, niet bemonsterd, Niet bemonsterd, "Behandelen als mogelijk gevaarlijk materiaal (PCHM) tot het is bemonsterd", "De niet bereikbare delen controleren vóór demontage", "Tijdens het onderzoek zijn geen bronnen van deze groep aangetroffen.", "In totaal zijn N bronbladen opgesteld:".
- Substances and section titles 2.3.8–2.3.16: Antifoulingsystemen, Polybroombifenylen (PBB), Polybroomdifenylethers (PBDE), Kortketenige gechloreerde paraffines (SCCP), Polychloornaftalenen (PCN), Polycyclische aromatische koolwaterstoffen (PAK), Per- en polyfluoralkylstoffen (PFAS), Koudemiddelen (geen ODS), Overige stoffen; Cadmium (Cd) en cadmiumverbindingen, Lood (Pb) en loodverbindingen, Kwik (Hg) en kwikverbindingen.
- Tables 15/16 and appendices: Classificatie, Aantal bronnen, "IHM – Bevestigde gevaarlijke materialen", "IHM – Mogelijk gevaarlijke materialen (PCHM)", "Aanvullende HazMat – Bevestigde gevaarlijke materialen", Totaal, IHM-referentie, "Geen materialen uit Tabel B aangetroffen", "Geen aangetroffen in de goedgekeurde resultaten", "Geen onderzoeksbeperkingen geregistreerd", Tekening / rev., Gebied, Bronnummers, Document / soort bewijs, Koppeling, and the "Geen … geregistreerd" lines; document kinds GA-tekening, Eerdere IHM, Veiligheidsinformatieblad (SDS), Onderhoudsrapport, Overig; desk table Leverancier/onderdeel, Gevaarlijke stof aanwezig, Opmerking, Ja/Nee; IMO-nummer, Vlag, Bouwjaar.

**What stays as typed.** Text the inspector typed, and the lab's own method and result ("Asbestos (NEN 5896) | Chrysotile 10–15%"), stay exactly as written in a Dutch report: translating a lab result could change its meaning, and the certificate in Appendix B is the source. James's own pre-filled defaults (for example "EU Annex I – Asbestos") are translated. Question for Rolf: should the lab's wording stay as the lab wrote it?

**Rolf's English stays.** Rolf's Dutch template still has English in it (the asbestos and radioactive Source Record headers, the lab table columns, table I-3, the table of contents, and others). We do not change his template; the list went to Tasnim to send to Rolf. The test "no English in a Dutch report" checks only the text James writes; it removes Rolf's own template text and the typed and lab text, and was checked to fail when a label is left in English.

**Known gap in the other layout.** The 7-row layout (`"source_layout": "template"` in `app/report_options.json`, not reachable from the screens) is the older code and is not ready for the new templates: in Dutch the asbestos record stays empty, the added condition row is labelled "Bronomschrijving", sources are numbered "B01", and there is no record count check. If Rolf chooses this layout, it needs the same work before use.

**Files.** `app/report_lang.py` (new: the word lists and translation helpers), `app/export_odt.py` (`ExportError`, `template_path(lang)`, `lang` through every step, cover/2.2/Summary/footer of the new templates, errors instead of skips), `app/export_sources.py` (sections by number, Dutch Source Records, `count_records`/`check_records`, Appendix A–C fixed, errors instead of skips), `app/server.py` (`lang` in `/api/export`, file name `_EN`/`_NL`, log line names the language), `app/static/index.html` (the Report language choice), `deploy/scaleway/upload.sh` and `setup.sh` (templates sent on their own), `.gitignore` (`templates/`). Tests: `app/test_report_lang.py` (new, 16 tests), `app/test_export.py` (the fixture template got a Summary, Table 16 and the appendix headings, as in RVL's template; file name `_DRAFT_EN.odt`), `app/test_export_photos.py` (file name). Tests: `app/` 274 → 290 OK, `tests/` 214 OK.

**Open for Ivan:** review; put the templates on the server (`bash deploy/scaleway/upload.sh <IP>` from a folder that has `templates/`); check that a Dutch download works on app.james.report.

## 2026-12-14: A dashboard that says what to do next (Tasnim's design, Ivan: to review)

**Change.** The seven status cards (with coloured left borders that meant nothing) are replaced by: a header (project number and vessel type, the vessel name as title, location · survey date · report status on one line, and an "Upload files" button), a **Next step** panel with one sentence and one dark button, a checklist of the six steps in working order (Project details, Desk research, Fieldwork, Lab results, Source records, Report: an icon, one plain sentence, a status on the right, amber only when a step needs attention), and two quiet links at the bottom ("View history", "View audit log", no file names in their titles).

**Next step logic** (`nextStep` in index.html). A problem first, in this order: lab lines without a decision > source record problems > fieldwork gaps > desk research > project details > report. Without problems: the first step not started, in working order. Everything done and the report a draft: "Ready to sign". Exception (Tasnim): lab lines with No match while the fieldwork is incomplete point to Fieldwork ("Register the missing samples, then review the lab lines"), because those lines cannot be linked until the samples exist.

**All lab reports count (Tasnim's condition).** "Lab lines without a decision" and "Ready to sign" count every lab report of the project that is not removed. The server now sends an `open` count per report in `reports`, from one grouped query; `open_lines` (the tab badge) is their sum, so the two cannot disagree. The dashboard points to the oldest report with open lines. Limit, known and accepted: the No-match exception counts the selected report only (the Lab results counter), because counting No match over all reports would need the per-line status work for every report on every page load.

**One number, one function.** `intakeStatus`, `deskStatus`, `fieldworkStatus`, `linkSummary` and `labStatus` work out each step; the dashboard and the step's own page (Intake, Fieldwork, Source records, Upload, Report) use the same function. The link check is named in plain words per rule ("10 photos not linked · 3 sources without a sample") instead of "N link issues".

**Consistency across the app.** "Bronbladen" is "Source records" in every screen text and in one server message ("a source record holds at most 4"); the page address `#/p/…/bronbladen` stays, so nothing saved changes. Dates as "1 Jan 2027" (the deleted-projects list; a survey date the inspector typed is only shown that way when it clearly is a date, it is saved as typed). The "J" box is now the text logo "James"; the prototype bar is one small grey line in the footer; every fold-open item has one drawn chevron instead of the browser's triangle. The green stripe Tasnim saw is not in the app: none of the screenshots shows it (probably the browser's own bar).

**Files.** `app/static/index.html` (dashboard, step functions, styles, renames, footer, logo, chevrons), `app/server.py` (`open` per report; one message renamed), `app/test_dashboard.py` (new, 20 tests: one per urgency level, "first step not started", "Ready to sign", a signed report, three for the No-match exception, two for "older report open, newest decided" (fictional state and the real app), the same-number checks, dates, the rename and the frame), `app/test_intake.py` (the desk test now looks at `deskStatus`, was `deskCard`). Tests: `app/` 298 → 318 OK, `tests/` 214 OK.

**Open for Ivan / Tasnim:** the tab is still called "Intake" while the checklist row says "Project details"; one name for both is a small follow-up.

## 2026-12-14: A softer light theme (Tasnim's feedback, Ivan: to review)

**Change.** In the light theme the cards, top bar and fields were pure white (`#ffffff`) on an almost white page (`#f6f6f4`); Tasnim found it hard on the eyes. Only the light theme's colour values changed: page `#e9e7e1` (light stone), cards and fields `#f7f6f2` (off-white, "paper"), hover and table heads `#efede7`, lines `#dcd9d1` / `#c0bcb2`, main text `#23251f`, grey help text `#5f6460`, neutral background `#e6e3dc`. Layout, dark theme and status colours are unchanged. White stays only as text on dark buttons.

**Checked.** Every text colour on every background meets WCAG AA in both themes (lowest pair in light: grey help text on the page, 4.88; minimum 4.5). Tests: `app/test_lab_page.py` +2 (no surface is pure white and cards stand out from the page; every text colour readable on every background, both themes). `app/` 318 → 320 OK, `tests/` 214 OK. Before/after screenshots of Dashboard, Lab results and Fieldwork went to Tasnim.

## 2026-12-14: The Upload page shows one result per file (Tasnim's review, Ivan: to review)

**Change.** The upload page now has one dashed drop area (icon, "Drop files here or", "Choose files" on one line, highlighted while a file is dragged over it) and one list, **Uploaded files**: File · Sorted as · Result, newest first. The result is one plain phrase that links to the page where it is handled: a lab report "8 lines read · 8 to review" (Lab results), a photo "Linked to MM-1" or "No sample found · link it" (Fieldwork, that photo), a PDF without a results table "No results table found · lab report or drawing?" with two answer buttons, a drawing "Filed as a drawing". Amber means it needs action, red means the file was refused, plain means nothing is left to do. "Move to drawings" / "Move to photos" stay on the row.

**Nothing worked out twice.** The list is built from what the server already sends (`reports`, `photos`, `documents`). The server now also sends `lines` per lab report (next to `open`) and the upload time of each photo (`at`). Only what the server does not keep comes from the browser session: "Already uploaded · not added", refusals, and while uploading a "Waiting" / "Uploading…" row per file. Those rows do not count in "N files in this project". There is no progress bar or toast on the Upload page itself; on other tabs one short line says "Uploading N of M … See the list".

**Name.** Logged in: the top bar says "Signed in as <name>" and there is no name field; the server already signs every decision and upload with the login name, whatever the request sends (now tested for a file upload too: logged in as Tasnim, header "Mallory", stored as Tasnim). Login off (own laptop): a neutral field with placeholder "Your name", no red "need" style.

**Smaller.** "Fictitious files only" is gone from the page (the footer still says "fictitious data only"). The sun/moon button is updated in place instead of being rebuilt, so a mouse click leaves no thick ring; the focus ring shows for the keyboard only (`:focus-visible`).

**Files.** `app/static/index.html` (`uploadFiles`, `uploadRows`, `uploadPage`, `wireUpload`, `renderBatch`, `wireTheme`, the name field, styles), `app/server.py` (`lines` per report, `at` per photo), `app/test_upload_page.py` (new, 10 tests), `app/test_auth.py` (+2), `app/test_dashboard.py` (one check moved: the Upload page no longer shows the summary lines). Tests: `app/` 320 → 332 OK, `tests/` 214 OK. Screenshots (light and dark: empty, after the Zeemeeuw kit, after a re-upload) went to Tasnim.

**Open for Ivan:** the kit's photos all say "No sample found" on a new project, because no samples are registered yet; that is correct, but a hint like "register the samples first" could help later.

## 2026-12-14: Project details (was "Intake"): a calmer form, proposals, and a Danger zone (Tasnim's review, Ivan: to review)

**Name.** The tab and the page are now called **Project details** (the dashboard row already was). The page address stays `#/p/…/intake`, so nothing saved or bookmarked changes. The docs (`docs/report/06-how-james-works.md`, `docs/glossary.md`) use the app's names: "Project details" and "Source records"; the glossary keeps the old names once ("formerly Intake", "formerly Bronbladen").

**Form.** No more "in the report" under every field: one line under the title ("Everything here appears on the title page of the report, unless marked 'not in the report'") and a small "not in the report" mark on the 8 fields that are not: contact person, reason, scope, planned work, survey type, yard (built), operator, dates at this location. Survey date is not marked (it stands in for Survey period when that is empty), nor are Yard / terminal, Quay / berth and Dock (they are part of the report's "Survey Location" line). The form is one wide panel, lined up with the tabs. (Tried and dropped after Tasnim looked at them: one 720 px column, left-aligned and then centred, and two columns side by side.) Short fields share a row (IMO number, Flag, Year built), addresses get a full row; labels in sentence case. An empty report field says "Missing" in amber under itself; the summary at the top ("4 report fields missing", from the same `intakeStatus()` as the dashboard) is a link to the first one and opens its fold. Each fold says what is in it ("More: contact person, reason for the survey, scope, planned work") and opens by itself when it holds a missing report field (none does today; the rule is there for when a field moves).

**Saving.** A save bar sticks to the bottom of the screen as soon as a field differs from what is saved: "Unsaved changes · Discard · Save" (dark primary button). After saving it says "Saved" for 3 seconds. Closing the tab with unsaved changes asks first (the browser's own question); going to another page in James asks first too, and says the text stays as a draft until the tab is closed (the existing draft keeping still works).

**Proposals (never filled in silently).** The server works them out in one place, `intake_proposals()` in `server.py`, and sends them with the page data; only for empty fields. Flag from the vessel type ("General cargo · NL" → Flag NL, Vessel type General cargo, with the same `split_vessel_type` the report already used). Port and country from the old one-line survey location ("Shipyard, Rotterdam" → Port Rotterdam, Country Netherlands); the rest of the text is proposed as Yard / terminal, because the report's Survey Location is rebuilt from the parts when they are saved, and "Shipyard" would otherwise be lost. A country is only proposed for a port in a short list (11 Dutch, 7 Belgian, 6 German ports) or when the text names the country; for any other port only the port is proposed, because a guessed country would look convincing and could be wrong. "Use" only fills the fields; nothing is stored until Save. Checked in the browser: before Save the database still held "General cargo · NL" / "Shipyard, Rotterdam"; after Save "General cargo" / "Shipyard, Rotterdam, Netherlands", logged under the login name.

**Delete project.** Tasnim asked whether delete could go on the dashboard instead; it stays here: the dashboard is the daily work screen, where a destructive button sits in the path of fast clicks, and the "⋯" menu already reaches it from every page. A "⋯" menu next to the project selector (Project details · Delete project…) on every project page. At the bottom of Project details a Danger zone, set apart from the form (more space and a line above it, the heading "Danger zone" in red with a warning sign above the box, not inside it), in a box with a thin red border and no fill: "Delete project J-26-014", one line with the real counts from the existing delete preview (counts that are 0 are left out; "and all decisions" when there are any), "This can't be undone." in bold on its own line, and the signed report by name if there is one (the preview now also returns `signed`). The button is the red-text outline style. The dialog itself is unchanged (typed project number, preview list).

**Files.** `app/static/index.html` (field list with widths, `NOT_IN_REPORT`, `foldWords`, `dangerText`, `intakePage`, `wireIntake`, the project menu, the leave check, styles), `app/server.py` (`split_site`, `intake_proposals`, `intake_proposals` in the view, `signed` in the delete preview), `app/test_project_details.py` (new, 19 tests), `app/test_dashboard.py` (one check: the page uses `intakeStatus()`), `docs/report/06-how-james-works.md`, `docs/glossary.md`. Tests: `app/` 332 → 351 OK, `tests/` 214 OK. Screenshots (light and dark) went to Tasnim.

**Open for Ivan:** the delete dialog's list says "1 lab reports" (the server's preview text, older than this change); a small grammar fix.

## 2026-12-16: Photo name with an unregistered code gets an honest reason (Tasnim, Ivan: to review)

**Why.** After the meeting with Rolf (photo naming, `docs/rolf-open-questions-16dec.md`). A photo called `CR6-3.1.jpg`, where CR6-3 is not registered yet, got the reason "no sample or source code in the file name". That is wrong: the code is there, it is just not in the register, and the inspector could not see what to fix.

**What.** `app/photos.py`: `propose()` now says "CR6-3 is in the file name but not in the register: register the sample first" when the name holds a code with an RVL sample prefix (`PREFIX_GROUP` in `app/ihm.py`) that is not registered. New helper `unregistered_code()`. Still **no link** (safety rule 2): only the message changes. Camera names (`IMG_4471`), unknown prefixes (`MI02`) and source numbers keep the old reason. A name with a registered source still proposes that source, as before.

**Tests.** 2 new tests in `app/test_photos.py` (CR6-3.1, CH6-03, M12, ZM-4 named; IMG_4471, overview, MI02, B9 keep the plain reason). `app/` 351 → 353 OK, `tests/` 214 OK.

**Not built (waits for a separate go):** the grey proposal "Register sample CR6-3?" that opens the new-sample form filled in; nothing would be saved until the inspector saves. This also answers the earlier open point "the kit's photos all say No sample found … a hint like register the samples first could help later".

**Note: CLAUDE.md is out of date on `ZM`.** CLAUDE.md says `ZM` is unknown, but the code reads it as zware metalen (`ALIASES` in `ai/james_ai/linker.py`: `ZM` → `HM`). We follow the code; Rolf is asked to confirm (question 25 in `docs/questions-rolf-joris.md`). Tasnim updates CLAUDE.md after Rolf confirms.

## 2026-12-16: Survey period and Survey date from a calendar (Tasnim, Ivan: to review)

**Why.** Tasnim asked to pick the survey dates from a calendar instead of typing them: fewer typos, one format.

**What.** On Project details and New project, "Survey period" shows two date pickers (From, To; leave To empty for one day) and "Survey date" one. They are the browser's own `<input type="date">`, no library. "To" cannot be before "From" (`min`).

**Nothing changes on the server, in the database or in the report.** The page turns the dates into the same text as before and keeps it in the hidden field `in-survey_period` / `in-survey_date`, which is what is saved: "1–2 Dec 2026", "28 Nov – 2 Dec 2026", "30 Dec 2026 – 2 Jan 2027", or "1 Dec 2026". Older saved text ("6–7 Oct 2026", "1–2 December 2026", "2026-10-06") is read back into the calendars. Text that is not a real date ("week 48", "31 Feb 2026") is never guessed: it stays saved, and the page says "Saved as text: … Pick dates to replace it." The "Missing" link jumps to the first date picker.

**Files.** `app/static/index.html` (`DATE_FIELDS`, `parseDay`, `periodText`, `periodDates`, `dateField` in `intakePage`, the date listener in `wireIntake`, the jump to a missing field, `.date-pair` styles), `app/test_project_details.py` (7 new tests, class `Calendars`).

**Tests.** `app/` 353 → 360 OK, `tests/` 214 OK. Checked in a test James on port 8001 (light and dark): the demo's "6–7 Oct 2026" opens as 6 Oct to 7 Oct; picking 28 Nov and 2 Dec showed the save bar, and Save stored "28 Nov – 2 Dec 2026" and Survey date "28 Nov 2026" in the database.

**Note.** How a date looks inside the picker (10/06/2026 or 06-10-2026) follows the browser's language setting; the saved text is always "6 Oct 2026".

## 2026-12-16: First measurement on Mistral Small (Scaleway, EU) with prompt v2_rules

**Why.** Until now every prompt was measured on Groq (`gpt-oss-20b`, US). Since 30 Nov the app uses Scaleway's `mistral-small-3.2-24b-instruct-2506` (Paris), which had not been measured on our test sets.

**How.** Run on the server, where the key lives (it was never copied or shown): `compare --provider scaleway --prompt v2_rules --save` on dev, dev2, dev3 and dev4. Fictional data only; hold-out not used. The run files are in `ai/runs/20261216T2140*` (commit shows "?" because the server has no git folder).

**Result (correct / wrong / abstained_ok / abstained_missed, 45 lines):**

| Set | Rules | AI alone | Hybrid |
|---|---|---|---|
| dev | 8/0/2/2 | 9/0/2/1 | **9/0/2/1** |
| dev2 | 8/0/2/1 | 9/1/1/0 | 8/0/2/1 |
| dev3 | 8/0/2/0 | 8/0/2/0 | 8/0/2/0 |
| dev4 | 8/1/2/1 | 8/1/2/1 | 7/**2**/1/2 |
| **Total** | **32/1** | 34/2 | **32/2** |

- **The AI added one correct link** the rules missed: d10, the Dutch line with the typo `S-0 4` → S-04.
- **It also added one wrong link:** g6, `PCB-01` → SS-1. `PCB` is not an RVL prefix (provisional "no link" until Rolf answers question 15/16); the AI guessed the PCB swipe sample. The same mistake as Groq made on 14 Nov.
- g5 (`ZM-03` → HM-3): the rules were right, the AI said no link, so the hybrid made it "no link" (disagreement). Safe, but a missed link.
- **Overall:** on these 45 lines the hybrid is not better than the rules alone (same 32 correct, one wrong link more). AI value over the rules is **still not shown**; this is a valid finding (CLAUDE.md, Known limits).
- **Cost:** 45 calls, 33,376 tokens in, 2,525 out, **€0.0059** for 45 lines (about €0.013 per 100 lines), within the free tier.

**Next.** (1) A rule in code: a code whose prefix is not an RVL prefix (like `PCB`) never goes to the AI, so g6 cannot happen whatever the prompt. (2) Measure v3_rules_order on Mistral. (3) Only then the hold-out set, once.

**Found on the server (16 Dec):** `JAMES_PROMPT` is not set in `/etc/james.env`, so the live app uses **v1_baseline**, the version with the most wrong links on Groq. The one live AI call today (20:52 UTC, 602 tokens in, €0.00023) used v1. **Done (16 Dec, with Tasnim's OK):** `JAMES_PROMPT=v2_rules` added to `/etc/james.env` (backup of the old file in `/root/`, root only), James restarted, running, no errors. Also, with debug mode on, the Lab results note still says "hand-written stand-in answers, no real AI yet" when Scaleway is used (`app/server.py`, `ai_note`): Ivan: to review.

## 2026-12-16: Report language menu says "Dutch" (Tasnim, Ivan: to review)

**Why.** The menu said "English / Nederlands": the rest of the app is in English, so the Dutch option is now named in English too. (Nederlands is the Dutch word for the language; the country is Nederland.)
**What.** `app/static/index.html`, the Report language menu on the Report page: "Nederlands" → "Dutch". The value stays `nl`, so the export does not change.

## 2026-12-16: The two-table lab layout reads "Certificaat:" at the top (Tasnim's OK, Ivan: to review)

**Why.** In the Zeemeeuw demo the inspector typed the certificate number 8 times, once per line. The linker already gives a report-wide certificate to every line (since 8 Dec), but the reader of our lab's two-table layout only passed on report number, project, date and "replaces"; a certificate line at the top was skipped.
**What.**
- `james/extract.py` (`_two_table_layout`): a line at the top that says exactly `Certificaat:`, `Certificaatnummer:`, `Certificate:`, `Certificate no.:` or `Certificate number:` becomes the header line `Certificate: …`. Nothing else is guessed.
- A certificate column in the table still wins (unchanged, `parse_report`).
- `ai/james_ai/make_lab_pdf.py`: optional `certificate=`; without it the PDFs stay as before (dev4 unchanged).
- The Zeemeeuw kit report now says "Certificaat: L-26-9001" and has 9 lines (MM-9, never registered, for the no-link demo; the separate L-26-9002 is removed).
**Tests.** 2 new in `tests/test_extract_two_tables.py` (three spellings fill every line; no certificate line fills nothing). `tests/` 214 → 216 OK, `app/` 360 OK. Checked with the kit: all 9 lines get L-26-9001.

## 2026-12-16: "No match" is red on Lab results (Tasnim, Ivan: to review)

**Why.** "No match" and "Needs check" had the same amber label, so a line without any sample looked like a line that only needs a second look.
**What.** `app/static/index.html`: the "No match" label is red (`--bad` on `--bad-soft`, also in the lab table text), and its card gets a thin red edge on the left (`.prop[data-status="no_match"]`). "Needs check" stays amber. The words stay "No match": it is the safe answer, not an error.
**Tests.** 2 new in `app/test_lab_page.py` (class `NoMatchIsRed`). `app/` 360 → 362 OK, `tests/` 216 OK. Checked with the Zeemeeuw kit in light and dark (MM-9).

**Planned after the presentation (Tasnim, 16 Dec): a Dutch → English word list for descriptions.** Every Zeemeeuw line says "Needs check" because the lab describes in Dutch ("Uitlaatleiding machinekamer, isolatie") and the register is in English ("Engine room, exhaust pipe · Insulation"): the code matches, the words do not. A small word list in the linker (isolatie → insulation, machinekamer → engine room, …) would let most of these become "certain". It changes how the linker scores, so it is measured on every dev set first: no new wrong links allowed. Item 4 in `docs/report/06-how-james-works.md`, section 5.

## 2026-12-29: Several tests of one sample (chunk A of Rolf's mail of 17 Dec; Tasnim, Ivan: to review for app/)

**Why.** Rolf's test project: the lab reported lead, cadmium, total chromium and chromium-6 for HM-1 on four lines. The linker's duplicate check ("several lab rows point to HM-1") gave all four **no link**. That check was right for the same test twice, but too strict for different tests of one sample, which is normal for heavy metals.

**Rule (Tasnim's conditions, 17 Dec).** This relaxes a safety rule, so it is narrow:
- A **test** (parameter) is read from the line's result and method, **never** from the description: asbestos, chromium-6, total chromium, lead, cadmium, mercury, zinc, PCB, PAH, organotin, HBCDD, PFAS/PFOS (`TESTS` in `ai/james_ai/linker.py`).
- Several lines with one code keep their proposals only when **every** line has a readable test, no test appears twice, and the descriptions agree with each other. Otherwise: no link, with the reason ("the same test twice", "James cannot read which test line N reports", "describe the material differently").
- Every line is still decided on its own. There is no "approve all lines of HM-1". The reason and the Lab results sentence say "one of several tests of HM-1; each line needs its own decision".
- The hybrid's strict guard (an AI-only link that shares a sample with another line → unlink all) is **unchanged**.

**Scorer change (important for every earlier number).** `score.py` and `compare.py` used to link each test case as a one-line report, so checks that look across lines (the duplicate check) were never measured. Cases can now carry `"report"`: cases with the same value are linked together as one lab report. Cases without it are scored alone, as before, so dev to dev5 and hold give the same numbers as before.

**New test cases (dev only).** Register `ship_several_tests` and set `dev6` (12 lines, 4 reports): HM-1 with Pb, Cd, Cr total, Cr(VI) plus an asbestos and a PCB line on the same report (link); HM-2 lead twice (no link); HM-3 with a description that contradicts the others (no link); CR6-1 with one line whose test cannot be read (no link).

**Measured on the server with Mistral (v2_rules), old code vs new code, same scorer.** Correct / wrong / abstained_ok / abstained_missed:

| Set | Rules old → new | AI alone old → new | Hybrid old → new |
|---|---|---|---|
| dev | 8/0/2/2 → same | 9/0/2/1 → same | 9/0/2/1 → same |
| dev2 | 8/0/2/1 → same | 9/1/1/0 → same | 8/0/2/1 → same |
| dev3 | 8/0/2/0 → same | 8/0/2/0 → same | 8/0/2/0 → same |
| dev4 | 8/1/2/1 → same | 8/1/2/1 → same | 7/2/1/2 → same |
| dev5 | 8/0/2/0 → same | 8/1/1/0 → same | 8/0/2/0 → same |
| dev6 | 2/0/6/4 → **6/0/6/0** | 0/4/2/6 → 5/5/2/0 | 2/0/6/4 → **6/0/6/0** |

- **Zero new wrong links** for rules and hybrid on every set. The four HM-1 lines are now proposed.
- **The AI alone** makes 5 wrong links on dev6: it links HM-2 lead twice, HM-3 and CR6-1 although the lines conflict. The hybrid does not let these through, because the rules flag the conflict first. This is one more sign that the AI must never decide alone.
- Cost: 59 + 59 calls, about €0.016 in total.

**Hold-out, run once with the final chunk A code (29 Dec, Mistral, v2_rules):** rules 6/0/2/1, AI 6/0/2/1, hybrid 6/0/2/1. **0 wrong.** The same as the only earlier hold run (26 Oct, rules). The miss is h4 (no link, reference S-01): safe. Run file `ai/runs/20261229T173725Z_hold_compare.json`.

**Files.**
- `ai/james_ai/linker.py`: `TESTS`, `tests_of`, `tests_text`, `several_tests_problem`; Pass 1.5 uses them; new flag `several_tests`.
- `ai/james_ai/score.py` (`report_groups`, `score_group`) and `ai/james_ai/compare.py` (`report_request`).
- `ai/testcases/cases.json`: register `ship_several_tests`, set `dev6`.
- `app/line_review.py`: **Ivan: to review.** The Lab results sentence adds "This is one of several tests of HM-1 on this report; each line needs its own decision." when the flag is there. Nothing else changes; the database already allows several decisions with the same sample.
- Tests: `tests/test_linker.py` +4, `tests/test_score.py` +2, `app/test_line_review.py` +1 class (through the real Service: four lines propose HM-1, approving one leaves the others undecided).
- Run files `ai/runs/20261229T1736*` (new code, dev to dev6) and the hold file above. The old-code runs are not kept in the repo (numbers above).

**Rolf's test project.** Not used yet: Ivan is exporting it. Kept outside the repo when it comes, and deleted after chunks A to D.

## 2026-12-29: Quantities once, one Part I row per source, total chromium (chunk B of Rolf's mail of 17 Dec; Tasnim, Ivan: to review)

**Why.** Rolf: source records must fill by themselves and a quantity must not be counted twice. Rebuilt locally with a fictional HM-1 (railing paint, 40 m², source 06; lead, cadmium, total chromium and chromium-6, all approved). Rolf's own project is not used yet (Ivan sends the export).

**What we found.**
- **The source record now fills itself.** The cause was chunk A: no proposals meant no approvals, and the record only reads approved lines.
- **Part I showed HM-1 three times** (one row per substance, 40 m² each). Not a regression: the **exported** report follows R5 (`export_sources.part1_items`, one row per source, since 5d02d4f). The **screen** report on Lab results (`Service.ihm_sections`, from 8dfb822, before R5) never followed R5.
- **Table A/B on screen:** the line "B1 Hexavalent Chromium, B2 Cadmium" said **80 m²**: HM-1 was added once for cadmium and once for chromium-6.
- **Table 16 in the export:** source 06 was only on B-3 (lead). Cadmium and chromium-6 were missing, because `table_b_line` took the first line only.
- **Total chromium** ("Chroom totaal (Cr)") was "unknown substance": source 06 also appeared in "2.3.x Other", with 40 m² again, and as an item for the inspector.
- Also found: "Chromium(VI)" and "Chromium VI" were not recognised as chromium-6.

**What changed.**
- `app/server.py` `ihm_sections`: one Part I row per source (R5), all its substances joined with "; ", its quantity once (the source's quantity, else the sample's). A sample counts once per Table A/B line however many tests put it there; different samples still add up; a source on two lines keeps its full quantity on both (normal IHM practice, question 6 for Rolf).
- `app/export_sources.py`: new `table_b_lines`; Table 16 has one row per source per B line (B-1, B-2, B-3). `table_b_line` still gives the first.
- `app/ihm.py`: substance `cr` (total chromium) in 2.3.6. New `settle_total_chromium`: next to a readable chromium-6 result of the same sample, total chromium becomes status `info` (shown, never listed, never counted). Without one it stays `unknown`: the inspector decides, so a high total chromium can never make a source "not hazardous". The chromium-6 pattern now also reads "Chromium(VI)" and "Chromium VI".
- `app/server.py`: the findings are settled over all lines of one sample (`settled_findings`, Lab results) and of one source (`bronbladen`). `app/source_record.py` `status_of` ignores `info`.
- `app/thresholds.json`: `cr`, no table, no threshold, TO CONFIRM BY RVL. `app/report_lang.py`: Dutch name and notes.
- Questions 6–8 for Rolf in `docs/rolf-open-questions-16dec.md`.

**Tests.** New `app/test_quantities.py` (11, through the real Service): one Part I row with every substance and 40 m² (screen and export); B1/B2 40 m² not 80; two lines keep 40 each; two samples on one line add up (40 + 10 = 50); Table 16 B-1/B-2/B-3; total chromium only in 2.3.6 and never listed; all other results below gives "not hazardous"; high total chromium without chromium-6 stays "open". `app/` 389 → 400 OK, `tests/` 222 OK. Export checked locally in English and Dutch with the templates: source 06 once, no error. The linker is not changed, so the dev and hold scores do not change.

**Screen and export must agree (added 29 Dec, Tasnim's request).** The Lab results screen (`Service.ihm_sections`) and the exported report (`export_sources`) are two code paths. New test class `ScreenAndExportAgree` in `app/test_quantities.py`: one fictional project with three sources (06 paint with Pb, Cd, Cr(VI); 07 paint with Pb; 08 exhaust-pipe insulation with chrysotile) must give the same Part I rows (list, source, substances, quantity) and the same Table B quantity per line on both paths. The export has no Table A quantity table (Table 15 only counts sources), so Table A is checked on the screen only. `app/` 400 → 402 OK.
**Candidate for later (not now):** merge the two paths into one, so the screen report is built from `source_model` like the export. That removes the risk at the root, but touches Ivan's screen code and many tests, so it waits until after the handover discussion with Ivan.
**Noticed:** the template's Table A/B line reads "B1 Hexavalent Chromium, B2 Cadmium", while IMO Table B (and `TABLE_B` in the export) numbers cadmium B-1 and chromium-6 B-2. Nothing changed; question 9 for Rolf.

## 2026-12-29: Part I list (I-1 / I-2 / I-3) from the application first (chunk C of Rolf's mail of 17 Dec; Tasnim, Ivan: to review)

**Why.** Rolf: flange gaskets are under I-3 but belong under I-2. James decided I-2 only from a short list of equipment words in the part and material (`part_i`), and everything else went to I-3 without a word. Rolf's flange gasket, the exhaust-pipe insulation and the pipe insulation of the demo all landed on I-3.

**Rule (Tasnim, 17 and 29 Dec, from Rolf's example source records).**
1. Paint, coating, primer: I-1 (unchanged).
2. The **application** (part + material) decides. Machinery words give I-2: exhaust, pipe, engine, generator, pump, valve, boiler, flange, gasket, packing, seal, plus the words James already used (transformer, cable, motor, compressor, switchboard, cold room, refrigeration, freezer, air conditioning, radar, battery, fan; Rolf: polystyrene panels on refrigeration equipment are I-2). Structure words give I-3: bulkhead, deck, deckhead, ceiling, floor, hull, wall. Whole words only ("sealant" is not a seal, "fanlight" is not a fan).
3. Only when the application has both kinds of word or neither is the **location** used. So "engine room / bulkhead insulation" is I-3, decided by the application.
4. When the location breaks the tie, its proposal is kept but **still marked "to confirm: I-2 or I-3?"** (Tasnim, 29 Dec: the room is weak evidence; a pipe penetration seal in an engine-room bulkhead could be I-3, and Rolf's examples do not cover it). When the location does not settle it either, James keeps its old guess, also "to confirm". **Only an application with one clear kind of word is decided without "to confirm".** James never chooses silently.
5. The inspector confirms by choosing the IHM part on the source record. That choice wins over any proposal, on the screen and in the export.
6. A draft export may carry the warning. **Signing is blocked** until every "to confirm" part is chosen, like a lab line without a decision.

**What changed.**
- `app/ihm.py`: `MACHINERY`, `STRUCTURE`, `part_i_proposal` (list, sure, why); `part_i` returns its list.
- `app/source_record.py`: the proposal carries `ihm_part_to_confirm`.
- `app/server.py`:
  - link check: a warning `part_to_confirm` per unsure source, with a Fix button to its source record; it is also an open item on the report;
  - `sign`: refuses while one is open;
  - `ihm_sections`: the screen's Part I now uses the inspector's own part, as the export already did.
- `app/static/index.html`: the source record shows "to confirm: I-2 or I-3?" next to James's proposal; the Fix button opens the source record.

**Demo ship.** B01 exhaust-pipe insulation, B03 flange gasket and B10 pipe insulation move from I-3 to I-2. B09 window rubber (Bridge) stays I-3 but is now "to confirm". Four existing tests sign the demo; they now confirm B09 first, as an inspector must. The test "signing needs all decisions" now checks that reason explicitly. Three tests in `app/test_remove.py` sign a project with "Insulation" in the "Engine room" (no part): the room breaks the tie, so they now confirm the part first too (helper `confirm_parts`).

**Tests.** New `app/test_part_i.py` (11): each of Rolf's examples; application before room; the engine-room and bridge-deck penetration seal are both "to confirm", with I-2 and I-3 as the proposals; "to confirm" for both or neither everywhere; whole words; the actual list per source on screen and in the export; the inspector's choice wins on both paths; signing blocked until every unsure source (one without a clear word, one decided by the room) is confirmed; the warning is an open item; a draft export still works. `app/test_quantities.py` now checks the list per source, not only the count (the chunk B comment said I-2 for source 08 while it was on I-3; it is I-2 now). `app/` 402 → 413 OK, `tests/` 222 OK. The linker is not changed.

**Question 10 for Rolf** (`docs/rolf-open-questions-16dec.md`): may the room decide I-2 or I-3 when the application is unclear?

## 2026-12-29: "Not investigated" is not "not found" (chunk D of Rolf's mail of 17 Dec; Tasnim, Ivan: to review)

**Why.** Rolf: substances that were not investigated must not say "not found". The export wrote "No sources of this group were identified during the survey." under every empty 2.3.x section, also for groups nobody looked at, and "No Table B materials identified" in an empty Table 16.

**Rolf's own terms** (template section 5.1). EN: "Materials not identified, not investigated or classified as potentially containing hazardous materials shall be distinguished in the detailed inventory." NL: "Niet-aangetroffen, niet-onderzochte en potentieel gevaarlijke materialen worden afzonderlijk onderscheiden."

**Rule (Tasnim, 17 and 29 Dec).**
- **States per substance:** identified (no line: its sources show it), **not identified** / niet aangetroffen, **not investigated** / niet onderzocht.
- **Investigated** means an approved lab result for THAT substance (any value), or a source assessed for it without a lab (VI, DR, EI or the inspector's own assessment). For the substance assessed this way, James uses the hazardous material named on the source, or the section's single substance. A registered sample or a lab line still waiting does not count.
- **Not identified** only when every result for that substance is below the limit or not detected.
- **PCHM:** a substance with any PCHM source never gets "not identified". It gets no status line at all: its PCHM record speaks. There is no fourth status line; this is question 11 for Rolf.
- A result the inspector still has to classify gets no line either.

**What the export now writes (TO CONFIRM BY ROLF).**
- Under each 2.3.x section, after its sources: one line per substance of that section that is not identified or not investigated. EN: "Lead (Pb): not identified." / "Mercury (Hg): not investigated." NL: "Lood (Pb): niet aangetroffen." / "Kwik (Hg): niet onderzocht."
- When at least one substance is not investigated, one line right under the 2.3 title. EN: "Not investigated: no sample or assessment was made for this substance; it may still be present." NL: "Niet onderzocht: voor deze stof is geen monster genomen of beoordeling gedaan; de stof kan toch aanwezig zijn." It is left out when no line uses the term. A second line follows it when at least one "not identified" line is used (Tasnim, 29 Dec; TO CONFIRM BY ROLF). EN: "Not identified: not found in the materials that were sampled or assessed; materials that were not examined may still contain it." NL: "Niet aangetroffen: niet aangetoond in de bemonsterde of beoordeelde materialen; materialen die niet zijn onderzocht kunnen de stof toch bevatten."
- **Empty Table 16:**
  - EN: "Table B substances: not investigated." when no Table B substance was investigated, otherwise "No confirmed Table B materials among the substances investigated (see 2.3)."
  - NL: "Stoffen uit Tabel B: niet onderzocht." and "Geen bevestigde materialen uit Tabel B bij de onderzochte stoffen (zie 2.3)."
  - "Confirmed" keeps a PCHM Table B source from being called "not found".

**Files.** `app/export_sources.py` (`substance_states`, `state_lines`, `add_investigation_note`, Table 16 empty text), `app/report_lang.py` (Dutch). Not changed: the older template layout (behind `source_layout: "template"`) and the Lab results screen, which says "No approved samples in this section." and claims nothing.

**Tests.** New `app/test_investigated.py` (9):
- the three states;
- a waiting lab line is "not investigated";
- asbestos with only a PCHM source, and PCHM next to a not-detected result, give no "not identified";
- a result still to classify gives no line;
- the lines in EN and NL;
- the exported report in EN and NL with the real templates: the note once under 2.3, the old empty sentence gone, the Table 16 text.

Checked that the PCHM tests fail when the PCHM rule is removed (3 failures), then restored. Two more for the "not identified" line: shown once in EN and NL, after the "not investigated" line, and left out when nothing is "not identified". `app/` 413 → 424 OK, `tests/` 222 OK. The linker is not changed.

## 2026-12-29: Gap list against Rolf's EN and NL templates (chunk E; docs only)

**What.** New `docs/template-gap.md`, with:
- every template section, EN and NL, comparing what the template expects with what James fills in for the fictional demo ship;
- what is missing, and the kind of gap: fixed text, data James has, not collected yet, or inspector only;
- where EN and NL differ;
- what James could safely draft for chunk F;
- a ranked list and a one-page summary for Rolf.

Structure only; no template paragraphs copied. No code changed. The helper scripts stayed in the scratchpad (outside the repo); the demo exports made from the templates were deleted.

**Scores** (to track progress):
- Placeholders left untouched: EN 0/62, NL 0/55.
- Placeholders answered only with "–" or "to be filled in": EN 13/62, NL 13/55. These are report valid until, the 3 consultation fields and the 9 VSCP fields.

**Found on the way, nothing changed yet:**
- The Summary's Notes line says "Fictitious data." on every report.
- ~~The per-section "Remarks" paragraph is dropped from 2.3.x.~~ Wrong, corrected in the E-fix entry below: it was the lab table's column header.
- The VSCP Component cell says "None identified in approved results".
- The NL template has an English table of contents and English table headers.

Rolf's 26-TEST-01 is pending: its column is added when Ivan's export arrives (run locally, outside the repo).

## 2026-12-29: E-fix, three gaps from the template gap list (Tasnim; app/ and james/store.py: Ivan: to review)

**1. "Fictitious data." and real data.**
- **Why:** the Notes line under the Summary said "Fictitious data." / "Fictieve gegevens." on every report. Tasnim turned the flag around: rule 6 says every project is fictional until real data is approved.
- **What:**
  - New project field `real_data` (empty by default) in `PROJECT_INFO`, `james/store.py`. This is a one-word change in `james/`, with Tasnim's OK.
  - `Service.check_real_data` refuses `real_data = "yes"`, on a new project or the intake page, unless the global switch `JAMES_REAL_DATA_ALLOWED=1` is set **on the server** (an environment variable, never in the repo). The switch stays off: a decision for Rolf and the coach.
  - `Service.is_real_data` is true only when the project is real AND the switch is on. Turning the switch off brings the note back on every report.
  - The export writes the note whenever the project is not real.
- **Existing projects:** they need no script. They have no `real_data`, so they keep the note.
- **The screen:** the field is not on the intake page.

**2. Lab remarks (correction of chunk E).** The templates have **no** "Remarks" paragraph under the 2.3.x sections. The "Remarks" / "Opmerkingen" counted in chunk E was the column header of each section's lab table. What the export really lost was the lab's own remark on a lab line: since R5, each lab line is one "Analysis method / result" row in the Source Record. **What:** `export_sources.record_rows` adds "Laboratory remarks" / "Opmerkingen laboratorium" with the lab's text, only when a line has a remark ("-" counts as none). `docs/template-gap.md` row 11, rank 3 and the Rolf summary are corrected.

**3. VSCP (Appendix E).**
- **The bug:** the VSCP table also has a `<component>` placeholder, so `export_odt._fill_table` filled it as the **I-3 list**. With I-3 sources, the VSCP listed them as planned checks. In the demo, I-3 was empty, which hid it.
- **The fix:** the VSCP (`<check_procedure>`) is recognised first. An empty VSCP has one row: EN "No sampling plan rows recorded.", NL "Geen regels in het bemonsteringsplan vastgelegd." (TO CONFIRM BY ROLF). The template's spare placeholder row is removed instead of becoming a row of dashes.

**Tests.** New `app/test_report_notes.py` (9):
- a default project is fictional;
- `real_data` is refused while the switch is off, on a new project and on the intake page;
- with the switch on, a project can be real, and it is fictional again when the switch goes off;
- the demo ship and a default project show the note in EN and NL;
- a real project with the switch on has no note, and the rest of the Notes line stays;
- lab remarks with and without a remark, in EN and NL;
- the VSCP on the demo ship with one extra fictional lab line (MM-4, "Chrysotile detected") that makes B04 a confirmed I-3 source: no I-3 rows, the sentence in EN and NL, and B04 still in the report.

The VSCP test fails when the fix is removed (checked). `app/` 424 → 433 OK, `tests/` 222 OK. The linker is not changed.

**Score** (template-gap.md): placeholders without data stay **13/62 (EN) and 13/55 (NL)**. The script now counts EN 12 dash-only, because the VSCP Zone cell holds the explanation sentence. The E-fix made the export correct; it added no data.

## 2026-12-29: v3_rules_order + the g6 rule is the final version for this round (Tasnim; ai/ only)

**The g6 rule.**
- **Why:** dev4 case g6, `PCB-01`. PCB is not one of RVL's prefixes; RVL uses PBS, SS and OS. With v2 (16 and 29 Dec) and with v3 (29 Dec), the AI linked it to SS-1, a guess, and the hybrid took it over.
- **What:** `ai/james_ai/hybrid.py`. A line whose code starts with letters that are neither an RVL test prefix (older notations like ZM, CH6, PAC, M count as RVL) nor used in the register is **never sent to the AI**. Whatever the rules found stays, and the reason says why.
- **Leading letters only:** `S-0 4` (dev case d10) splits as prefix "S0". Only the leading letters are compared, so `S` in an S-code register still goes to the AI.
- **The rule also catches f9:** `NL-2291`, the lab's own number. The rules' link PBS-1 (low, on the description) stays. Its score does not change.
- **Tests:** 4 new in `tests/test_hybrid.py`. The first failed before the rule existed (test first).

**Measured on dev–dev6** (67 lines, Mistral Small 3.2 on Scaleway, temperature 0). Counts are correct / wrong:

| Run | Rules | AI alone | Hybrid |
|---|---|---|---|
| v2_rules, 29 Dec | 46 / 1 | 47 / 8 | 46 / 2 |
| v3_rules_order | 46 / 1 | 46 / 8 | 47 / 2 |
| v3_rules_order + g6 rule | 46 / 1 | 46 / 7 | 47 / 1 |

- **v2 → v3:** gained g5 (`ZM-03`). The AI and the rules now agree on HM-3.
- **The g6 rule:** removed the g6 wrong link. The one wrong link left is g9, made by the rules alone.
- **Honest limit:** the rule was written after seeing g6, so fixing g6 is built in.
- **The model varies:** AI alone on dev2 gave 2 wrong, then 1, with the same prompt and lines, at temperature 0. No seed is set. One run is one sample.

**Status.**
- This is the version for the one hold run of this round. After that run, no more tuning on hold for this version.
- **The live app:** it still uses prompt v2_rules (server setting `JAMES_PROMPT`). Switching to v3 is a separate decision for Tasnim and Ivan. The g6 rule reaches the app at the next deploy (Ivan: to review).
- **Run files:** `ai/runs/20261229T1910*` and `T1911*` (v3) and `ai/runs/20261229T1916*`/`T1917*` (v3 + g6). Server copy: only `ai/` and a run script, deleted after each run.

## 2026-12-29: Live app stays on prompt v2 for now (Tasnim; Ivan: to review)

- **The decision:** switching the live app from v2_rules to v3_rules_order + the g6 rule is a decision for Ivan and Tasnim together. It means two things: the server setting `JAMES_PROMPT`, and deploying `ai/james_ai/hybrid.py` from d55c24d or later.
- **Hold run (afee61f, run once):** 6 correct / 0 wrong / 2 no link OK / 1 missed for rules, AI and hybrid. That is the same as v2, so it showed **no harm**.
- **What it does not show:** none of the 9 hold lines has a code the g6 rule would catch (all S-codes or no code). So the hold run says nothing about whether the rule is useful.
