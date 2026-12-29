"""Compare rules only, AI only and hybrid on one test set, in one table.

    python3 -m ai.james_ai.compare --set dev --replay ai/replays/dev_v1.json

Every case is one lab line, sent as its own request. The AI answers come from
a replay file (answers pasted from the prompt lab); without one, every AI line
is "no recorded answer" and so no link. To make a replay file to fill in:

    python3 -m ai.james_ai.compare --set dev --export-prompts ai/replays/dev_v1.json

It lists the exact prompt and key per case with "answer": null; answers already
in the file are kept. Paste each model answer into its "answer" field.
"""
import argparse
import json
import sys
import time
from pathlib import Path
from typing import List, Optional

from .ai_step import (DEFAULT_PROMPT, PROMPTS_DIR, ReplayClient, build_prompt, prompt_key, propose,
                      usage_mark, usage_since)
from .evaluate import outcome
from .hybrid import hybrid, rules_response
from .linker import parse_report
from .score import CASES_FILE, HOLD, OUTCOMES, RUNS_DIR, load_cases, report_groups, save_run

VARIANTS = ("rules", "ai", "hybrid")


class PacedClient:
    """Wait between real calls, so a free tier's tokens-per-minute limit is not hit."""

    def __init__(self, client, pause: float):
        self.client, self.pause, self.calls = client, pause, 0

    def complete(self, text: str) -> str:
        if self.calls and self.pause > 0:
            time.sleep(self.pause)
        self.calls += 1
        return self.client.complete(text)

    def usage_mark(self):                      # usage records live in the real client underneath
        return usage_mark(self.client)

    def usage_since(self, mark):
        return usage_since(self.client, mark)


class MemoizedClient:
    """Reuse the exact AI reply when the comparison asks the same prompt twice."""

    def __init__(self, client):
        self.client = client
        self.answers = {}

    def complete(self, text: str) -> str:
        if text not in self.answers:
            try:
                self.answers[text] = self.client.complete(text)
            except Exception as exc:
                self.answers[text] = exc
        answer = self.answers[text]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def usage_mark(self):                      # an answer from memory makes no call, so no record
        return usage_mark(self.client)

    def usage_since(self, mark):
        return usage_since(self.client, mark)


def usage_fields(records: List[dict], lines: int, provider: str, model: Optional[str]) -> dict:
    """What a run cost: the six fields saved with every run.

    Replay makes no calls: zeros. Groq calls are not recorded: null, so it never looks free.
    A model without a price in PRICES_PER_MILLION_EUR: cost null with a note, never 0 or a guess."""
    if provider == "groq":
        return {"usage": [], "calls": None, "tokens_in": None, "tokens_out": None, "cost_eur": None,
                "cost_per_100_lines": None, "cost_note": "usage not recorded for Groq"}
    out = {"usage": records, "calls": len(records),
           "tokens_in": sum(r.get("input_tokens") or 0 for r in records),
           "tokens_out": sum(r.get("output_tokens") or 0 for r in records)}
    costs = [r.get("estimated_cost_eur") for r in records]
    if any(c is None for c in costs):
        out.update(cost_eur=None, cost_per_100_lines=None,
                   cost_note=f"no price for model {model} in PRICES_PER_MILLION_EUR (client_scaleway.py)")
        return out
    cost = round(float(sum(costs)), 6)         # always a decimal number, also when no call was made
    out.update(cost_eur=cost, cost_per_100_lines=round(cost / lines * 100, 4) if lines else None)
    return out


def case_request(case: dict, register: List[dict]) -> dict:
    """One test case as a one-line contract request."""
    row = parse_report("---\n" + case["line"])[1][0]
    raw = row.raw_id.strip()
    return {"report_id": case["id"], "register": register,
            "rows": [{"n": 1, "raw_id": None if raw in ("", "-", "—") else raw,
                      "description": row.desc, "result": row.result}]}


def report_request(group: List[dict], register: List[dict]) -> dict:
    """Cases that were on one lab report (same "report" value) as one request with a row per case."""
    if len(group) == 1:
        return case_request(group[0], register)
    rows = []
    for i, c in enumerate(group, start=1):
        r = case_request(c, register)["rows"][0]
        rows.append(dict(r, n=i))
    return {"report_id": group[0]["report"], "register": register, "rows": rows}


def set_requests(data: dict, set_name: str) -> List[tuple]:
    register = data["registers"][data["sets"][set_name]["register"]]
    return [(c, case_request(c, register)) for c in data["cases"] if c["set"] == set_name]


def compare_set(data: dict, set_name: str, client: ReplayClient, version: str = DEFAULT_PROMPT,
                prompts_dir: Path = PROMPTS_DIR) -> dict:
    cases = []
    register = data["registers"][data["sets"][set_name]["register"]]
    for group in report_groups([c for c in data["cases"] if c["set"] == set_name]):
        req = report_request(group, register)          # lines of one lab report go together (dev6, 29 Dec 2026)
        h = hybrid(req, client, version, prompts_dir)
        a = propose(req, client, version, prompts_dir)
        rules = rules_response(req)["proposals"]
        for i, c in enumerate(group):
            got = {"rules": rules[i], "ai": a.response["proposals"][i], "hybrid": h.response["proposals"][i]}
            cases.append({"id": c["id"], "tag": c["tag"], "line": c["line"], "truth": c["truth"],
                          "ai_answered": not (a.answer is None), "sent_to_ai": (i + 1) in h.sent,
                          **{v: {"sample": got[v]["sample"], "reason": got[v]["reason"],
                                 "outcome": outcome(got[v]["sample"], c["truth"])} for v in VARIANTS}})
    counts = {v: {k: sum(x[v]["outcome"] == k for x in cases) for k in OUTCOMES} for v in VARIANTS}
    return {"set": set_name, "variant": "compare", "prompt": version, "lines": len(cases),
            "ai_answered": sum(x["ai_answered"] for x in cases),
            "sent_to_ai": sum(x["sent_to_ai"] for x in cases), "counts": counts, "cases": cases}


def table(result: dict, details: bool = True) -> str:
    provider = result.get("provider", "replay")
    model = f", model {result['model']}" if result.get("model") else ""
    out = [f"Set {result['set']}: {result['lines']} lines, prompt {result['prompt']}, "
           f"provider {provider}{model}, "
           f"AI answers found for {result['ai_answered']} of {result['lines']}, "
           f"hybrid sent {result['sent_to_ai']} to the AI", "",
           f"  {'variant':8}" + "".join(f"{k:>18}" for k in OUTCOMES)]
    for v in VARIANTS:
        out.append(f"  {v:8}" + "".join(f"{result['counts'][v][k]:>18}" for k in OUTCOMES))
    if "calls" in result:                      # runs saved before 6 Dec 2026 have no usage fields
        if result["cost_eur"] is None:
            out += ["", f"AI usage: {result.get('cost_note')}"]
        else:
            out += ["", f"AI usage: {result['calls']} calls, {result['tokens_in']} tokens in, "
                        f"{result['tokens_out']} out, EUR {result['cost_eur']:.6f} "
                        f"(EUR {result['cost_per_100_lines']} per 100 lines)"]
    if not details:
        return "\n".join(out)
    short = {"correct": "ok", "wrong": "WRONG", "abstained_ok": "none ok", "abstained_missed": "missed"}
    out += ["", f"  {'case':5}{'reference':11}" + "".join(f"{v:20}" for v in VARIANTS)]
    for x in result["cases"]:
        cells = "".join(f"{(x[v]['sample'] or '-') + ' ' + short[x[v]['outcome']]:20}" for v in VARIANTS)
        out.append(f"  {x['id']:5}{x['truth'] or '-':11}{cells}" + ("" if x["sent_to_ai"] else "(rules only)"))
    return "\n".join(out)


def export_prompts(data: dict, set_name: str, path: Path, version: str = DEFAULT_PROMPT,
                   prompts_dir: Path = PROMPTS_DIR) -> int:
    """Write (or update) a replay file with one empty answer per case. Returns how many are empty."""
    old = json.loads(path.read_text(encoding="utf-8"))["answers"] if path.exists() else {}
    answers = dict(old)
    cases: dict = {}
    for c, req in set_requests(data, set_name):
        text = build_prompt(req, version, prompts_dir)
        key = prompt_key(text)
        cases.setdefault(key, []).append(c["id"])   # identical lines share one prompt
        answers[key] = {"prompt": version, "report_id": ", ".join(cases[key]), "text": text,
                        "answer": old.get(key, {}).get("answer")}
    note = (f"Prompts for set {set_name}, prompt {version}. Paste each model answer into 'answer' "
            "(raw text or JSON). Answers are only used for the exact prompt above them.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"note": note, "answers": answers}, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return sum(a["answer"] is None for a in answers.values())


def main(argv: Optional[List[str]] = None, cases_file: Path = CASES_FILE,
         runs_dir: Path = RUNS_DIR) -> int:
    data = load_cases(cases_file)
    ap = argparse.ArgumentParser(description="Compare rules only, AI only and hybrid on a test set.")
    ap.add_argument("--set", required=True, choices=sorted(data["sets"]), dest="set_name")
    ap.add_argument("--replay", type=Path, help="replay file with recorded AI answers")
    ap.add_argument("--provider", choices=("replay", "groq", "scaleway"), default="replay",
                    help="use saved answers (default) or call Groq or Scaleway with fictional test data")
    ap.add_argument("--model", help="model ID of the provider; defaults to the provider's own default")
    ap.add_argument("--pause", type=float, default=0, metavar="SECONDS",
                    help="wait between Groq calls (8 keeps the free tier under its limit)")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT, help="prompt version in ai/prompts/")
    ap.add_argument("--export-prompts", type=Path, metavar="FILE",
                    help="write the prompts of this set to a replay file to fill in, then stop")
    ap.add_argument("--save", action="store_true",
                    help="also save a dev run to ai/runs/ (hold-out runs are always saved)")
    args = ap.parse_args(argv)

    if args.export_prompts:
        if args.set_name == HOLD:
            ap.error("do not export the hold-out set; run it once with a final replay file")
        empty = export_prompts(data, args.set_name, args.export_prompts, args.prompt)
        print(f"Wrote {args.export_prompts}: {empty} prompts still need an answer.")
        return 0

    if args.provider != "replay" and args.replay:
        ap.error("--replay can only be used with --provider replay")
    if args.provider == "replay" and args.model:
        ap.error("--model can only be used with --provider groq or scaleway")
    if args.provider == "groq":
        from .client_groq import GroqClient
        client = GroqClient(model=args.model, prompt_version=args.prompt)
        model = client.model
    elif args.provider == "scaleway":
        from .client_scaleway import ScalewayClient
        client = ScalewayClient(model=args.model, prompt_version=args.prompt)
        model = client.model
    else:
        client = ReplayClient(args.replay)
        model = None
    client = MemoizedClient(PacedClient(client, args.pause))   # a repeated prompt is not paced
    mark = usage_mark(client)
    result = compare_set(data, args.set_name, client, args.prompt)
    result["replay"] = str(args.replay) if args.replay else None
    result["provider"] = args.provider
    result["model"] = model
    result.update(usage_fields(usage_since(client, mark), result["lines"], args.provider, model))
    if args.set_name == HOLD:
        print("WARNING: hold-out set. Use it once per final version and never tune on it.\n")
        print(table(result, details=False))
        print(f"\nSaved: {save_run(result, runs_dir)}")
    else:
        print(table(result))
        if args.provider == "replay" and not args.replay:
            print("\nNo replay file given: the AI column shows what happens when the AI gives no answer.")
        if args.save:
            print(f"\nSaved: {save_run(result, runs_dir)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
