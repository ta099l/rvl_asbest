# Evidence per competence – Tasnim – project James (RVL Asbest)

Minor Digital Transformation & AI · Midterm evidence folder · 30 November 2026 · Draft

**How to read this folder:** for each of the five competences you find what I did, organised by the four keywords (approach, initiative, making choices, effectiveness). The evidence files are in the folder evidence, numbered E01 to E14. Draft written with help from Claude (AI) from the project repository; to check and complete before sending.

## The project in short

RVL Asbest inspects ships and structures for hazardous materials (asbestos, PCB, heavy metals) and writes an IHM report (Inventory of Hazardous Materials). Writing that report by hand takes the client 4 to 8 hours per project. With my team I built James: a prototype that reads lab reports, links each lab result to the right sample (rules first, AI only for unclear lines), links photos, and fills the client's own report template. A named inspector approves every link. Client: Rolf van Leeuwen (RVL Asbest). Coach: [name].

## Who did what

| Person | Role in the project | Main work |
|---|---|---|
| Tasnim (me) | AI linking, evaluation, documents; since 17 November directing the app changes | Rule-based linker, contract (with Ivan), test sets and scoring, hybrid rules + AI, prompt versions v1 to v3, the Groq AI client and the measured runs; advised the switch to Scaleway (EU); analysis, requirements, user stories, midterm documents, Chapter 11; client questions; the eight improvements after the client meeting of 17 November; demo script and demo of 25 November; weekly report. 37 of 46 commits. |
| Ivan | App (screens, server, database, hosting) | First app prototype, end-to-end flow into the client's template, field registration, login and hosting configuration; the Scaleway AI client with a spending guard and the Scaleway hosting scripts (30 November); reviews my changes in the app ("Ivan: to review" in E08). |
| Harm | Testing | Test cases (TC) and KPIs (K) that the app is measured against. |
| [Add other team members, e.g. business students] | [their role] | [their work] |

**How I work:** I do not write code by hand. I give instructions to an AI programming tool (Claude Code), check its plan before it starts, make the decisions it cannot make, test the result, and record every decision in the decision log (E08). Every app change I asked for is marked "Ivan: to review" so the owner keeps control.

## 1. Analysing

| Keyword | What I did | Evidence |
|---|---|---|
| Approach | Analysed the current process (4 to 8 hours of report work per project), the stakeholders and the scope. Studied the structure of the client's own documents (report template, work process, project dossier) without using real client data. Measured the linker on 55 fictional lab lines with reference answers written before each run. Linked the conclusions to outside research (AI extraction, hallucination, automation bias, the EU AI Act) in a literature section with an APA reference list. | E01 §2–8, E06 |
| Initiative | Wrote 21 questions for the client; Rolf answered on 6 November (sample codes, hours per project, Word, volume) and I changed the linker and test sets because of it. After the meeting of 17 November I made a gap analysis: what Rolf asked for versus what the code did. | E09, E12 |
| Making choices | Multi-criteria analysis of three options (manual with templates; digital workflow + rules; rules + AI) with weights; option B scored 4.35 of 5. Compared two AI model sizes on Groq: the larger model was not safer, so the smaller one was kept. | E01 §7, §9 |
| Effectiveness | Every number comes from saved runs in the repository and can be repeated with one command; limits are stated (fictional data, 55 lines, no real lab report). | E01 §7, E04 |

## 2. Advising

| Keyword | What I did | Evidence |
|---|---|---|
| Approach | Advice built on the analysis: option B now (structure and traceability without sending data outside), AI only where it measurably helps. | E01 §11 |
| Initiative | Brought open decisions to the client with options: PFAS under section 2.3.4 or separately; sample code M00 or MM00; three additions to his report (IMO number row, desk-findings table, Appendix C list), each with a switch to turn it off. Advised the client not to use real reports until he and the coach agree, and to keep the AI off for any real test. | E09 (questions 10, 17–21), E08 |
| Making choices | Advised the switch from Groq (USA) to Scaleway (EU) so data and AI stay in the EU; the old provider stays only to repeat old runs. | E08 (entry 6 Dec), E11 (Scaleway client, 30 Nov), E13 |
| Effectiveness | Short documents written for someone new (plain English, step lists); the weekly report summarises the week for the coach and team. | E13, E14, weekly report (to add) |

## 3. Designing

| Keyword | What I did | Evidence |
|---|---|---|
| Approach | Functional and non-functional requirements and 6 epics of user stories; solution design with the data chain analysis result → sample → source → location → object → survey; a contract (JSON schemas) between the AI part and the app. | E02, E03, E05 |
| Initiative | Turned the client's feedback of 17 November into designs: one page per step in his working order, substance groups apart, the "bronblad" (Source Record) as the centre of the report. | E08 (entries 18–21 Nov), weekly report (to add) |
| Making choices | Design choices recorded with the alternatives, for example: a link check with errors versus warnings; the screen keeps no copy of the code mapping; the survey location kept apart from the ship; export additions behind a switch. In the DPIA quick scan every risk is linked to the design choice it led to. | E08, E15 §7 |
| Effectiveness | Each design decision says why, so another developer can follow it; Ivan reviews every app change. | E08, E12 |

## 4. Realising

| Keyword | What I did | Evidence |
|---|---|---|
| Approach | Worked in small steps: plan → approval → build → test → report, for each of the eight improvements after the client meeting. Every behaviour change has a test: 178 + 174 automated tests pass; each step was also checked in a browser. | E10, E11, weekly report (to add) |
| Initiative | After the client meeting of 17 November I rebuilt the prototype in eight steps within a week and prepared a demo for 25 November. Found and fixed bugs during my checks (for example user text being blanked in the report export). | E10, weekly report (to add), demo script (link below) |
| Making choices | Prompt iterations v1 → v2 → v3, each based on the mistakes measured in the previous version; rules first and AI second, because a wrong link that looks right is the worst outcome. | E04, E01 §7 |
| Effectiveness | The prototype runs with fictional demo data; setup guides for the AI provider and for hosting on Scaleway (EU); demo to the client on 25 November [confirm, and add Rolf's reaction]. | E13, E14 |

## 5. Managing and controlling

| Keyword | What I did | Evidence |
|---|---|---|
| Approach | Version control in GitHub on my own branch, never directly on main; 46 commits with clear messages; a decision log with date, reason and who agreed. | E11, E08 |
| Initiative | Kept the client and team in the loop: questions log with answers, handoff document after the client meeting, weekly report, demo script. [Add: screenshots of the team planning board / sprint planning, if you have them] | E09, E12, weekly report (to add) |
| Making choices | Safety rules kept throughout: fictional data only, API keys only in the environment, a named inspector for every decision, no link when in doubt; a hard spending limit on the AI calls. A DPIA quick scan and AI Act assessment lists the risks, what James already does and what RVL still has to decide. | E08, E14, E15 |
| Effectiveness | Another person can continue: setup steps, manual test lists with results, and a handoff document that explains the project, the rules and what is open. | E10, E12, E13, E14 |

## Still to add (my own next steps)

- Advising: a short advice document that refers to the conclusions of the analysis, and the client's feedback on it; Rolf's answers to the open decisions in E15 §6.
- Managing: proof of planning and refinement (sprint board screenshots); a handover plan (owner, maintenance, costs, API key on the client's account).
- Realising: the client's feedback from the demo of 25 November, and what I change because of it.
- The weekly report of 17–24 November as a PDF in this folder (it is referred to above, but the file is missing).

## Evidence files (folder evidence)

| # | File | What it shows |
|---|---|---|
| E01 | E01-problem-analysis-and-advice.pdf | Current process, stakeholders, measurements, options with weighted scores, risks, advice |
| E02 | E02-requirements.pdf | Functional and non-functional requirements |
| E03 | E03-user-stories.pdf | Six epics of user stories with acceptance criteria |
| E04 | E04-chapter-11-prompting.pdf | Prompt iterations and what was measured |
| E05 | E05-midterm-solution-design.pdf | Workflow, data flow and architecture |
| E06 | E06-midterm-realisation-and-validation.pdf | What was built and how it was validated |
| E07 | E07-midterm-management-and-control.pdf | Plan, decisions, risks and review points |
| E08 | E08-decision-log.pdf | Every decision with date, reason and who agreed |
| E09 | E09-client-questions-and-answers.pdf | Questions to the client and his answers |
| E10 | E10-test-and-browser-checks.pdf | Manual and browser checks with results |
| E11 | E11-commit-history.pdf | All commits with date and author |
| E12 | E12-handoff-after-client-meeting.pdf | Gap analysis after the meeting of 17 Nov and how the project is organised |
| E13 | E13-setup-ai-provider-scaleway.pdf | How to set up the EU AI provider (for whoever continues) |
| E14 | E14-hosting-guide-scaleway.pdf | How to put the app online on Scaleway (EU) with a login and a spending limit for the AI |
| E15 | E15-dpia-quick-scan.pdf | Personal data, data flow, EU AI Act assessment, risks with measures, open decisions for RVL, and the design choice each risk led to |

Demo script for the client demo of 25 November (online document): https://claude.ai/artifact/FcHb8T7zanPgUgvkbcKFZG
