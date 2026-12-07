# Input for my Individueel Ontwikkeldossier, week 11 (midterm)

Facts from the James project repository, collected on 24 November 2026, for filling in the week 11 moment (green text). Everything here can be checked in the repository on branch `tasnim/ai`.

---

## 0. Instructions for ChatGPT (paste this part first)

You help me, Tasnim, fill in the **week 11 (midterm)** moment of my Individueel Ontwikkeldossier, Minor Digitale Transformatie & AI. I give you three things: my week 6 version, the empty template, and this fact sheet.

Rules:

1. Write in **Dutch**, in the first person, plain and concrete. Short sentences.
2. **Do not change any week 6 text.** Only add week 11 text (the dossier rule: earlier versions are fixed; you add in the colour of the moment).
3. Use **only facts from this sheet and from my week 6 version.** Do not invent results, numbers, dates, quotes or feedback.
4. Where something is personal or not in these sources, write **[IN TE VULLEN DOOR TASNIM]** instead of making it up. That includes: my student details, all self scores and peer scores (section 5), the peer feedback reflection, the midterm flag, the coach conversation, my feelings and learning reflections, and the progress on my three development goals if the sources don't show it.
5. For every claim, describe **my own share** honestly, as in section 3 of this sheet. The code was written by an AI programming tool (Claude Code) on my instructions; my share is the direction, the decisions, the client work, the checks and the measurements. Never write that I programmed the code myself.
6. Per learning outcome (H1–H4), give: the number of criteria shown (x of 4), what I show with evidence numbers (#) from the evidence list, and the next step. Be strict: count a criterion only when the evidence below really shows it. Name the gaps in section 6 of this sheet as gaps.
7. Use the evidence list in section 4 as the basis for section 4 of the dossier (Bewijsoverzicht). Keep the numbers, so H1–H4 can refer to them.

---

## 1. Project in short

- **Case / client:** RVL Asbest, inspections for asbestos, chromium-6 and hazardous materials (IHM, Inventory of Hazardous Materials) on ships and structures. Client contact and product owner: Rolf van Leeuwen.
- **Product:** "James", a prototype that turns lab results, photos, fieldwork and intake into a draft IHM report, with a named inspector approving every link. The main output is the report with its **bronbladen** (Source Records: source, samples, certificate, location, condition, results and photos together).
- **Team:** Tasnim (AI linking, prompts, evaluation), Ivan (app, screens, hosting), Harm (test cases and KPIs). Coach: Rico Magsino.
- **My roles:** owner of the AI linking part (`ai/`: rules, prompts, evaluation, test cases); author of Chapter 11 (Prompting) and Appendix A (prompt iterations); co-author of Chapter 9 and Appendix J with Ivan; from 17 November also directing the app changes after the client meeting (with Ivan reviewing them).
- **How I work:** I do not write code by hand. I instruct an AI programming tool (Claude Code), check its plans before it starts, make the decisions it cannot make, test the result, and keep a decision log.

## 2. Timeline (dated facts)

| Date | What happened |
| --- | --- |
| 26 Oct 2026 | Set up the AI part: contract (JSON schemas), rule-based linker baseline, test sets with reference answers, scoring command, hybrid step (rules first, AI only for unclear lines), iteration log. |
| 3 Nov 2026 | Coach meeting with the midterm document set (problem analysis and advice, requirements and user stories). |
| 6 Nov 2026 | Rolf answered our questions: RVL's standard sample codes (MM, KM, PBS, HM, CR6 ...), older notations must stay readable, about 4–8 hours of report work per project now, Word as the report tool, 10–25 reports a month. We changed the linker and test sets because of this. |
| 14–16 Nov 2026 | New test sets dev4 and dev5; prompt versions v2 and v3; model comparison on Groq (gpt-oss-20b vs 120b). |
| 17 Nov 2026 | Client meeting (Rolf and Rico). Rolf could not test the version he had: "clicking only jumps to the top", "everything is mixed together", "the substance groups must be separate", "the bronbladen are the core". Rico: work back from the end product, start with the bronblad, keep fixed and project-specific text apart. |
| 17–21 Nov 2026 | Eight improvement steps based on that meeting (section 3). |
| 24 Nov 2026 | Weekly report and demo script written. |
| 25 Nov 2026 | Demo to Rolf planned. [IN TE VULLEN DOOR TASNIM: what happened, his feedback] |

## 3. What I did myself (my share)

**AI linking part (my own area):**
- Defined the safety rules: the system only proposes; when evidence is missing or conflicting it proposes **no link**; a wrong link counts worst; every link needs a named inspector.
- Wrote and checked the test sets (dev to dev5, 55 lines, plus a hold-out set) with reference answers written before each run, and decided disputed reference answers (for example e7 vs e11).
- Ran and compared prompt versions v1, v2 and v3 and two model sizes. Every run is saved in `ai/runs/` and in the iteration log (Appendix A).
- Concluded honestly that, on our test sets, the AI does not yet beat the rules (see evidence #5).

**After the client meeting (17–21 Nov), directing the AI programming tool:**
- Turned Rolf's feedback into eight concrete build assignments, each with goal, acceptance criteria and tests.
- Reviewed each plan before building and made the decisions myself. Examples:
  - The prefix-only warning (MM-12 vs HM-12) should not block, but "same sample twice" (M-3 vs MM-3) is an error.
  - PFAS gets the label "PFOS / PFAS" and a question to Rolf.
  - New photo numbers follow the client's own format (F-013 after F-012).
  - Deleting samples was not needed and was dropped.
  - A rejected lab line must look different from one "waiting for approval".
  - Rolf's real data is not used until he and the coach agree.
- Checked RVL's real report template myself (on an export with fictional data) and described the exact photo grid and section 2.2 layout, so the export could follow it.
- Insisted that every change in Ivan's part of the code is logged in `docs/decisions.md` as "Ivan: to review".
- Asked for browser checks and tests for every step, and tested the app by hand (for example, found that decisions disappeared after a restart; the cause was starting without a database file).

**Client and team:**
- Prepared and asked the client questions (`docs/questions-rolf-joris.md`, 21 questions, several answered by Rolf on 6 Nov).
- Wrote the demo script and the weekly report for 17–24 Nov.

## 4. Evidence list (for section 4 Bewijsoverzicht)

Week = the minor week; fill in yourself if the dossier uses minor weeks. The dates are below.

| # | Evidence (artefact) | My share | H1–H4 | Date | Location |
| --- | --- | --- | --- | --- | --- |
| 1 | Problem analysis and advice: context, stakeholders, current process, options A/B/C with a weighted multi-criteria analysis (weights 25/25/20/15/15; B scores 4.35), risks, advice | Co-written; analysis of the measurements and the options | H1, H4 | Nov 2026 | `docs/report/01-analysis.md` |
| 2 | Requirements and user stories (functional, non-functional, 5 epics) | Co-written | H2 | Nov 2026 | `docs/report/02-requirements.md`, `03-user-stories.md` |
| 3 | Client questions and Rolf's answers of 6 Nov, with what we changed because of them | Wrote the questions, processed the answers | H1, H2, H4 | 6 Nov 2026 | `docs/questions-rolf-joris.md` |
| 4 | Test sets with reference answers and a scoring method (correct / wrong / no link OK / missed; wrong counts most) | Designed and wrote them | H3 | 26 Oct–16 Nov 2026 | `ai/testcases/cases.json`, `ai/james_ai/score.py` |
| 5 | Measured results: rules only 40 correct, 1 wrong of 55 lines; hybrid with AI not better (gpt-oss-20b v1: 32 correct, 2 wrong of 45; v2: 26 correct, 1 wrong); cost about $0.006 per 45 lines | Ran, compared and interpreted | H3, H1 | 16–17 Nov 2026 | `docs/report/01-analysis.md` §7, `ai/runs/` |
| 6 | Prompt iterations v1 → v2 → v3, each based on measured mistakes | Wrote and evaluated them | H2, H3 | 16 Nov 2026 | `ai/prompts/`, `docs/iteration-log.md` |
| 7 | Chapter 11 Prompting (draft) | Author | H3 | 17 Nov 2026 | `docs/report/04-chapter-11-prompting.md` |
| 8 | Client meeting 17 Nov: feedback, and the eight changes made in response | Turned the feedback into build steps; made the design decisions | H2, H4 | 17–21 Nov 2026 | `docs/decisions.md` (entries 18–21 Nov), weekly report |
| 9 | Prototype James: separate pages in Rolf's order, substance-group tabs, photo upload with proposed links, link check, bronbladen page, upload page, intake and desk research | Directed the build, decided and tested; code by an AI tool on my instructions; Ivan reviews | H2, H4 | 17–21 Nov 2026 | repository, branch `tasnim/ai`, commits `0afb6ca` to `c4ee448` |
| 10 | Report export into RVL's own template: one Source Record per source with real photos; only inspector-approved results; draft while links are broken | Checked the real template layout myself and set the rules | H2, H3 | 19–21 Nov 2026 | `app/export_odt.py`, `docs/decisions.md` |
| 11 | Safety and governance choices in the design: human approval for every link, no link when in doubt, append-only decision log, fictional data only, API keys only in the environment, AI off by default, GPS removed from photos, login, data kept local | Defined or agreed these rules | H3 | Oct–Nov 2026 | `CLAUDE.md`, `docs/decisions.md`, `docs/hosting.md` |
| 12 | Test evidence: 164 + 170 automated tests passing; browser checks per step (for example 36/36, 22/22 on an old database, 13/13); three bugs found and fixed | Required tests per step, checked the results | H3 | 18–21 Nov 2026 | `docs/manual-tests.md`, `tests/`, `app/test_*.py` |
| 13 | Risk table (wrong link passes review, real layouts differ, data to an outside AI, unstable AI answers, wrong thresholds, data loss) with measures | Co-written | H3 | Nov 2026 | `docs/report/01-analysis.md` §10 |
| 14 | Demo script for the client demo of 25 Nov, and the demo itself | Wrote the script; ran the demo [IN TE VULLEN: result] | H4 | 24–25 Nov 2026 | demo script document |
| 15 | Weekly report 17–24 Nov | Author (draft with AI help, reworked by me) | H4 | 24 Nov 2026 | `docs/report/05-weekly-report-17-24-nov.pdf` |

## 5. Learning outcomes: what the evidence shows (draft, be strict)

**H1 – Investigate in context**
- Research approach: problem analysis with current process and scope (#1); client questions (#3).
- Practice data: RVL's work process note, report template structure, project dossier skeleton, Lloyd's checklist (`docs/context.md`), Rolf's answers (#3), the client meeting (#8).
- Model: weighted multi-criteria analysis of three options (#1).
- Opportunities: options prioritised on value and feasibility, advice for option B (#1).

**H2 – Design and realise with users**
- Co-creation: Rolf's answers and his 17 Nov feedback changed the design (#3, #8); demo 25 Nov (#14).
- Coherent design: process, user (inspector), data chain from analysis result to sample, source, location, object and survey, with the link to RVL's Word template (#2, #9, #10).
- Iteration: feedback of 17 Nov → eight changes (#8); prompts v1→v3 from measurements (#6).
- Fit: works with RVL's own template and codes; cost about $0.006 per 45 lines; hosting about $7 a month (`docs/hosting.md`).

**H3 – Responsible data and AI**
- Risks: risk table (#13), fictional-data rule, data to an outside AI (#11).
- Choices: human approval, no link when in doubt, logging, keys in the environment, GPS removed, data local (#11).
- Quality: evaluation against criteria set in advance (wrong links count most), saved runs, tests (#4, #5, #12).

**H4 – Advise for adoption and impact**
- Product: working prototype shown to the client (#9, #14).
- Steering and advising: questions and decisions put to Rolf (#3, #14), advice in #1, weekly report (#15).

## 6. Gaps (name these honestly as "next step")

- **H1:** literature or trend sources are not yet linked to the analysis (the evidence map says "add current, reliable sector/AI sources").
- **H3:** no structured risk analysis yet (no DPIA quick scan or AI impact assessment; the AI Act and GDPR are only mentioned). This is the clearest missing criterion.
- **H4:** no handover plan yet (decisions for the client, implementation steps, management: owner, maintenance, costs). Hosting is not live, the cost per report is not calculated, and the API key is not yet on the client's account. There is no adoption plan (instruction, change in way of working) beyond "few clicks".
- **General:** no real lab report has been tested; the AI does not yet show value over the rules.

## 7. Fill in yourself (not in the repository)

- Student details, team members' full names, cohort.
- Self scores and peer scores (section 5.1), and the reflection on peer feedback (5.2).
- Progress on your three development goals from week 6 (section 2): ChatGPT can link them to the evidence above, but you decide whether you made progress.
- Midterm flag, coach conversation and agreements (section 6).
- What you learned and how it felt.
