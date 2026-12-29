# 11. Prompting

James · AI-assisted linking of lab results for RVL Asbest · Draft · 29 December 2026

**Draft written with help from Claude (AI) on the basis of my own measurements in the repository. To rework in my own words before hand-in.** Every number comes from the saved runs in `ai/runs/`; the full prompts, change notes and line-by-line results are in Appendix A (`docs/iteration-log.md`).

## 11.1 The task and why prompting matters here

The AI in James has one narrow job: for a lab-report line that the rules cannot link safely, propose which registered sample it belongs to, or say that no sample can be chosen. A named inspector approves every proposal; the AI never decides.

That makes the prompt a safety instrument, not a style choice. The worst outcome is not a missed link (the inspector links it by hand) but a convincing wrong link: a result placed on the wrong sample that passes review. So the question for every prompt version was not "does it link more lines?" but "does it make fewer wrong links without losing too many correct ones?"

Four design decisions frame the prompt:

- **A fixed answer format.** The prompt asks for JSON in the shape of the contract agreed with Ivan: one proposal per line, a register code or null, a confidence and a reason. The answer is validated; if it breaks the contract, every line becomes "no link". A broken answer is never repaired, because a repaired guess is still a guess.
- **Rules first, AI second.** Clear links and clear conflicts are decided by the rule-based linker and never reach the model. The AI only sees lines the rules are unsure about, and if rules and AI disagree the line gets no link.
- **No self-reported confidence.** An AI-only link is capped at "medium"; "high" is reserved for objective rule checks (exact code, description agrees).
- **Measure, do not judge by eye.** Each prompt version runs on the same fictional test sets with reference answers written before any run, scored as correct, wrong, correct "no link" and missed.

## 11.2 Method

- **Test data:** 67 fictional lab lines in six sets (dev to dev6). They cover simple codes, typed codes, RVL's standard notation with older notations, the two-table lab layout, a bridge with PAH codes, and lab reports with several lines for one sample. A hold-out set of 9 lines is never used for tuning: it is run once per final version.
- **Model:** v1 and v2 were first measured with `openai/gpt-oss-20b` on Groq (November), chosen after comparing it with `openai/gpt-oss-120b` (section 11.3). Since December the team uses Mistral Small 3.2 (`mistral-small-3.2-24b-instruct-2506`) on Scaleway Generative APIs, so the data stays in the EU. The call uses temperature 0 (the setting that makes the answer as repeatable as possible) and a fixed JSON format. Fictional data only; RVL has not yet approved a provider for real data.
- **Comparison:** three variants per run: rules only, AI only, and the hybrid that James actually uses.
- **Rule for prompt changes:** every change answers a mistake measured in the previous version, and the rules are written in general terms, without naming test cases, so the prompt is not tuned to the test.

## 11.3 Iterations

**Prompt v1: the baseline.** A plain task description: "For each lab line, say which sample in the register it belongs to", followed by the register and the lines. No examples and no rules about uncertainty.

| 45 lines, dev to dev4 | Correct | Wrong | No link (OK) | Missed |
| --- | --- | --- | --- | --- |
| Rules only | 31 | 1 | 8 | 5 |
| AI only, v1 (20b) | 35 | 7 | 3 | 0 |
| Hybrid, v1 (20b) | 32 | 2 | 7 | 4 |

On its own the model linked almost everything, including 7 wrong links. The reasons it gave showed the pattern: it followed the place description instead of the code. A chromium-6 line `CH6-01` was linked to the heavy-metals sample HM-1 because both were taken from the same wall. It also guessed a sample for codes that are not in the register, and picked one of two equally fitting samples. The hybrid caught most of this, but still ended with 2 wrong links against 1 for the rules alone.

**Model check: is the model the problem?** I ran the same prompt with the six times larger `gpt-oss-120b`. On its own it made 7 wrong links as well; in the hybrid 2, the same as the small model, at twice the price (about $0.012 against $0.006 for 45 lines). A bigger model did not fix the behaviour, so I kept the smaller model and concluded that the instructions had to change.

**Prompt v2: six rules from the measured mistakes.** v2 is v1 plus six rules, each aimed at one observed error:

1. The sample ID is the strongest evidence; the description only confirms it.
2. Spelling does not matter, a different prefix is a different test; older notations count as the same prefix (CH6 = CR6, PAC = PAH, M = MM).
3. A code that is not in the register gives no link.
4. The result must fit the test of the code (lead belongs to HM, Cr(VI) to CR6).
5. Two equally fitting samples give no link.
6. "High" confidence only for an exact code confirmed by the description.

| 45 lines, dev to dev4 | Correct | Wrong | No link (OK) | Missed |
| --- | --- | --- | --- | --- |
| AI only, v2 (20b) | 27 | 2 | 7 | 9 |
| Hybrid, v2 (20b) | 26 | 1 | 8 | 10 |

The AI's own wrong links dropped from 7 to 2, and the one wrong link left in the hybrid comes from the rules, not the AI: the model now correctly refused a heavy-metals result on a chromium-6 code. But the model became too cautious. Its reasons explained why: "Lab code Pac-01 is not present in the register". It applied rule 3 before rule 2, so older notations and spellings (CH6-02, M2, Pac-01, CR603) were refused. In the hybrid the rules linked these lines correctly, the AI said "no", and the disagreement turned five correct links into "no link". It also refused plain codes like S-03 because rule 4 only listed RVL test prefixes.

**Prompt v3: the order of the rules.** v3 changes two sentences. Rule 3 now says: first read the code as in rule 2, and only if it is then still not in the register, answer null. Rule 4 now applies only to codes whose prefix names a test, and lists every RVL test prefix, including the older notation ZM = HM from RVL's code list. v3 was measured in December on Mistral (see below).

**Move to Mistral on Scaleway (16 December).** For data protection the team moved to an EU provider. I ran prompt v2 again on the same 45 lines, now with Mistral Small 3.2:

| 45 lines, dev to dev4, v2 | Correct | Wrong | No link (OK) | Missed |
| --- | --- | --- | --- | --- |
| Rules only | 32 | 1 | 8 | 4 |
| AI only | 34 | 2 | 7 | 2 |
| Hybrid | 32 | 2 | 7 | 4 |

(The rules score 32 instead of 31 because the rules gained the older notation ZM = HM in between.) Mistral was less cautious than gpt-oss with v2. It found one link the rules missed (`S-0 4`, a typo for S-04), but it also made one wrong link that reached the hybrid: `PCB-01` linked to SS-1. PCB is not one of RVL's codes (RVL uses PBS, SS and OS for PCB), so the model guessed.

**A gap in the measurement: lines that belong together (29 December).** Rolf tested James on a sample HM-1 with four lab lines: lead, cadmium, total chromium and chromium-6. James gave all four "no link", because the rules stop when several lines point to one sample. While fixing this I found that our scorer had a blind spot. It sent every test line to James as if it were a report with only one line. A rule that compares lines with each other therefore never ran during measurement, and none of our numbers could show this problem. I changed the scorer so that test lines from the same lab report are linked together, and wrote a new set, dev6: 12 fictional lines in 4 reports. Three of those reports should give "no link": the same test twice, a description that contradicts the other lines, and a line whose test cannot be read. The older sets have no lines that belong together, so their scores did not change.

Measured with Mistral Small 3.2 on Scaleway, prompt v2, after the fix:

| dev6, 12 lines | Correct | Wrong | No link (OK) | Missed |
| --- | --- | --- | --- | --- |
| Rules only | 6 | 0 | 6 | 0 |
| AI only | 5 | 5 | 2 | 0 |
| Hybrid | 6 | 0 | 6 | 0 |

On its own, the AI linked lines that conflict with each other: 5 wrong links. In the hybrid none of them got through, because the rules see the conflict across the lines first and those lines never reach the AI. The fix added no wrong link on dev to dev5 in any variant. The hold-out set, run once with this version (prompt v2), gave 6 correct, 0 wrong, 2 correct "no link" and 1 missed for rules, AI and hybrid alike.

**v3 on Mistral, and one rule moved into code (29 December).** I ran prompt v3 on all 67 lines (dev to dev6). Then I added one rule to the code instead of the prompt: a line whose code starts with letters that are neither an RVL test prefix nor used in the register is never sent to the AI. Whatever the rules found stays. This answers the `PCB-01` mistake, which v3 made again. I ran v3 a second time with that rule:

| 67 lines, dev to dev6 | Rules only | AI only | Hybrid |
| --- | --- | --- | --- |
| v2 (29 Dec) | 46 correct / 1 wrong | 47 / 8 | 46 / 2 |
| v3 | 46 / 1 | 46 / 8 | 47 / 2 |
| v3 + code rule | 46 / 1 | 46 / 7 | 47 / 1 |

- **v3 did what it was written for:** the AI and the rules now agree on the older notation `ZM-03` (HM-3). With v2 they disagreed, so the hybrid gave no link.
- **The code rule removed the `PCB-01` wrong link.** The one wrong link left in the hybrid is made by the rules alone, and the AI is never asked about that line.
- **What this does and does not show:** the hybrid now makes as many wrong links as the rules (1) and gets one more line right (`S-0 4`). But that is one line of made-up data, after a rule I wrote because I had seen that exact line go wrong. So it is not evidence that the AI adds value over the rules. On v2 the honest summary was the reverse: the hybrid made 2 wrong links against 1 for the rules alone.
- **The same prompt gave different answers.** On dev2, AI only made 2 wrong links in the first v3 run and 1 in the second, with the same prompt and the same lines, at temperature 0. One run is one sample, not a fixed score.

**Hold-out set, v3 + code rule (run once).** The 9 hold-out lines gave 6 correct, 0 wrong, 2 correct "no link" and 1 missed, for rules, AI and hybrid alike: the same as v2. The missed line is one the rules keep back because its evidence conflicts, so the AI never sees it. The hold-out set shows no harm from v3 and the code rule, and no gain either. This is the final version for this round; from here, the hold-out set is not used again for this version.

## 11.4 What I learned about prompting

- **Measure behaviour, then change instructions.** Every useful change in v2 came from reading the model's own reasons on wrong lines. Without the line-by-line results I would not have seen that the model followed the place instead of the code.
- **A bigger model is not a better prompt.** Six times the model size gave the same wrong links. The cheap fix was clearer instructions, not more compute.
- **Rules interact.** Each v2 rule was sensible on its own; together they conflicted because the model applied them in the order it read them. Prompts need the same care as code: the order and the scope of each rule matter.
- **Safety and coverage pull in opposite directions.** v2 removed most wrong links but missed more correct ones. For RVL a missed link costs inspector time and a wrong link can end up in a signed report, so I accept fewer links if they are safer, but not a prompt that refuses correct, well-documented notations.
- **A test can only show what it can see.** Our scorer sent every line on its own, so a problem that needs several lines together stayed invisible for weeks. When a client finds something the scores missed, check the measurement as well as the model.
- **One run is not evidence.** The same prompt answered the same line differently on two days. Prompt versions must be compared over repeated runs.
- **Do not tune on the test.** Rules are written in general terms and never quote a test line, and the hold-out set is used once, on the final version only. One example in rule 2 (`CR601`) also occurs in a dev3 test line, which slightly favours that line; in v3 I replaced a second example (`S-03`) for exactly that reason.
- **A fix for a line you have seen proves little (overfitting).** Overfitting means fitting your solution to the test so closely that the score improves without the system getting better, like learning the answers of one exam instead of the subject. The code rule for `PCB-01` is written in general terms, but I wrote it after seeing that line fail, so fixing that line was certain. Only lines it has never seen, such as the hold-out set or real reports, can show whether it helps.
- **Check that a test can fail.** For several fixes I removed the fix on purpose and ran the tests again, to see that they then fail. For the code rule I wrote the test first and saw it fail before the rule existed. This is a manual check based on the idea of mutation testing (deliberately breaking code to see if the tests notice), not a mutation-testing tool. A test that passes either way protects nothing.
- **James does not learn by itself.** The inspector's decisions are saved, but they do not change the prompt or the rules automatically. A change only happens as a new version that a person writes, measures and records. That is on purpose: a system that learned from every approval would also learn from approvals that were wrong, and nobody could say which version made which proposal.

## 11.5 Reflection (to write in my own words)

*Questions to answer here:*

- What surprised me most when I read the model's reasons for its wrong links?
- Why did I choose to keep the smaller model, and would I choose differently if RVL had a larger budget?
- What did I find hard about writing rules for a model, compared with writing rules in code?
- What would I do differently if I started the prompt work again?
- What is still unclear to me about how far the AI can be trusted in this task?
- Should a rule that I can write in code ever stay in the prompt?

## 11.6 Limits and next steps

- **Small, made-up data.** All test lines are fictional and written by the team. 67 lines is a small set: one line moves a score by about 1.5 points.
- **No real reports.** No real lab report has been sent to the model, and none will be until RVL approves a provider and the data that may be used.
- **The AI has not shown value over the rules yet.** On dev to dev6 with v2, the hybrid made 2 wrong links against 1 for the rules alone. With v3 and the code rule it makes 1, the same as the rules, with one more correct line. That one line comes after a rule fitted to that data, and the hold-out set shows no difference between rules and hybrid. None of the 9 hold-out lines would trigger the code rule (all their codes start with S, which the register uses, or they have no code), so the equal hold score shows "no harm", not that the code rule is useful. If the AI keeps adding nothing on real reports, that is a valid result.
- **One run is one sample.** The call already uses temperature 0, yet the same prompt gave different answers (dev2: 2 wrong, then 1). v3 was measured twice, once without and once with the code rule, not three times as planned. A next round should repeat each version several times and report the spread.
- **The live app still uses prompt v2.** v3 and the code rule are the measured final version. Switching the live app to v3 is a separate decision for Ivan and me.
- **Next:** the remaining wrong link of the rules (dev4, a result whose test does not fit the code) should become a rule in code, so safety does not depend on the prompt alone. After that, a new set of fresh lines, written before any run, is needed to test the code rule fairly.
