# Trying James with Scaleway Generative APIs (EU)

James can call a real AI model at Scaleway, a French cloud provider whose models run in Paris, so data and AI stay in the EU. The client is `ai/james_ai/client_scaleway.py` (Ivan). Putting James online is described in `docs/hosting-scaleway.md`; this page is about testing the AI and reading what it cost.

**Fictional data only** until RVL and the coach approve real reports (CLAUDE.md rule 6). Without these settings James uses the recorded stand-in answers (replay) and works offline.

## 1. The key

1. Log in to the Scaleway console with the team account. At handover this must be **RVL's own account**, so the tool keeps working after the minor.
2. Create an API key for Generative APIs. You use the **secret key**.
3. The secret key is shown once. Keep it in a password manager. **Never** put it in a file in this repository, a chat, or a screenshot.

On Linux or WSL, type it in so it does not land in your shell history:

```
read -s -p "Scaleway secret key: " SCW_SECRET_KEY; echo
export SCW_SECRET_KEY
```

When you are done: `unset SCW_SECRET_KEY`.

## 2. Settings (environment only)

| Setting | What | Default |
| --- | --- | --- |
| `SCW_SECRET_KEY` | the secret key | none: James stops with "SCW_SECRET_KEY is not set" |
| `JAMES_SCALEWAY_MODEL` | the model id, chosen from the live list (step 3) | `mistral-small-3.2-24b-instruct-2506` |
| `JAMES_SCALEWAY_TIMEOUT` | seconds per call | `60` |
| `JAMES_SCALEWAY_MAX_TOKENS` | the answer limit; too low cuts the JSON off | `4096` |
| `JAMES_PROMPT` | prompt version in `ai/prompts/` | `v1_baseline` |
| `JAMES_AI_PROVIDER` | for the app: `replay` or `scaleway` | `replay` |

**Spending guard** (hard limits in the code; past them nothing is sent, and every further line becomes "no link"):

| Setting | Default |
| --- | --- |
| `JAMES_AI_DAILY_CALLS` | 300 calls a day |
| `JAMES_AI_DAILY_TOKENS` | 400,000 tokens a day |
| `JAMES_AI_CALLS_PER_MINUTE` | 40 calls a minute |
| `JAMES_AI_USAGE_FILE` | a file that keeps the day's count over a restart (none: the count starts at zero each start) |

**Prices** are in the code, in `PRICES_PER_MILLION_EUR` in `client_scaleway.py` (euro per million tokens, in / out). Check them on Scaleway's price page on the day you test, and change them there if they differ.

## 3. Choose the model from the live list

```
.venv/bin/python -m ai.james_ai.list_models
```

This prints the model ids Scaleway offers today, using the same `SCW_SECRET_KEY`. If you pick another model than the default: `export JAMES_SCALEWAY_MODEL=<an id from the list>`. A model that is not in `PRICES_PER_MILLION_EUR` still works, but its cost shows as unknown (see section 5).

"HTTP 401 (check the key)" means the key is wrong or has no access to Generative APIs.

## 4. Use it

- Compare on a fictional test set and save the run:
  `.venv/bin/python -m ai.james_ai.compare --set dev4 --provider scaleway --prompt v3_rules_order --save`
- The hold-out set `hold`: run it **once** per final prompt version, never tune on it.
- Run the app: `JAMES_AI_PROVIDER=scaleway .venv/bin/python app/server.py --db james-scaleway.db`, then upload `dev4_lab.pdf` on the **Upload** tab.

Each AI call prints one line in the console:

```
Scaleway usage {"input_tokens": ..., "output_tokens": ..., "estimated_cost_eur": ..., "model": "...", ...}
```

The line never holds the prompt, the answer or the key.

## 5. What a run cost: the fields in the run file

A run saved with `--save` (in `ai/runs/`) now also says what it used. The same record as the console line is kept for every call.

| Field | Plain meaning |
| --- | --- |
| `usage` | one record per real call: time, model, prompt version, a fingerprint of the prompt (not the prompt itself), tokens in and out, estimated cost, seconds |
| `calls` | how many times James really called Scaleway in this run |
| `tokens_in` | the text sent, counted in tokens (a token is about ¾ of a word) |
| `tokens_out` | the text the model wrote back, in tokens |
| `cost_eur` | the estimated cost of the run in euro: tokens × the price in the code |
| `cost_per_100_lines` | `cost_eur` ÷ the number of lab lines × 100, so runs of different sizes can be compared |

What the values mean in special cases:
- **Replay run (no AI called):** `usage` is empty and everything is 0.
- **A prompt asked twice in one run:** answered from memory, no second call, no second cost. A run fully answered from memory costs 0.0.
- **Model without a price in the code:** `cost_eur` and `cost_per_100_lines` are empty (`null`), with a `cost_note` naming the model. Never 0 and never a guessed price.
- **Groq:** its calls are not recorded, so the fields are `null` with the note "usage not recorded for Groq". Zeros would look free.
- **Runs saved before 6 December 2026** have none of these fields. They still open and print as before.

**Careful when you quote a cost per report.** In `compare.py` the "ai" column sends **every** lab line to the AI. In the real app (hybrid) only the lines the rules cannot settle go to the AI. So `cost_per_100_lines` from a comparison is an **upper bound**. The real cost per report is lower; use the hybrid's `sent_to_ai` count to estimate it.

## 6. When something is missing or down

- **No key:** the app still starts with `JAMES_AI_PROVIDER=replay`. With `scaleway` and no key it stops at the start with a clear message.
- **Wrong key, no network or a limit reached:** every line that was sent to the AI becomes **no link**, with the reason on the line. The app keeps running (CLAUDE.md rule 4).
