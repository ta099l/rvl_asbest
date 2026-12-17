"""compare.py --save writes what a run cost: usage, calls, tokens_in, tokens_out, cost_eur, cost_per_100_lines.

Fictional test set 'dev' only. Scaleway is faked: no network, no real key."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ai.james_ai import client_scaleway, compare, iteration_log
from ai.james_ai.client_scaleway import ScalewayClient
from ai.james_ai.score import load_cases

FAKE_KEY = "11111111-2222-3333-4444-555555555555"   # not a real key
NEW_FIELDS = ("usage", "calls", "tokens_in", "tokens_out", "cost_eur", "cost_per_100_lines")
NO_LINK = '{"proposals": [{"n": 1, "sample": null, "confidence": null, "reason": "fake answer"}]}'


def fake_response(*args, **kwargs):
    body = {"choices": [{"message": {"content": NO_LINK}}], "usage": {"prompt_tokens": 100, "completion_tokens": 20}}
    return io.BytesIO(json.dumps(body).encode("utf-8"))


class RunFileUsage(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.runs)
        client_scaleway.BUDGET = client_scaleway._Budget()
        self.addCleanup(setattr, client_scaleway, "BUDGET", client_scaleway._Budget())

    def saved(self, *args) -> dict:
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(compare.main(["--set", "dev", "--save", *args], runs_dir=self.runs), 0)
        files = sorted(self.runs.glob("*.json"))
        self.assertEqual(len(files), 1)
        return json.loads(files[0].read_text(encoding="utf-8"))

    def faked_scaleway(self, *args):
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY}), \
                mock.patch.object(client_scaleway._log, "info"), \
                mock.patch.object(client_scaleway.urllib.request, "urlopen", side_effect=fake_response) as urlopen:
            run = self.saved("--provider", "scaleway", *args)
        return run, urlopen.call_count

    def test_a_replay_run_saves_the_six_fields_as_zeros(self):
        run = self.saved()
        self.assertEqual({k: run[k] for k in NEW_FIELDS},
                         {"usage": [], "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_eur": 0.0,
                          "cost_per_100_lines": 0.0})
        self.assertIsInstance(run["cost_eur"], float)
        for old in ("set", "variant", "prompt", "lines", "ai_answered", "sent_to_ai", "counts", "cases", "replay",
                    "provider", "model", "run_at", "commit"):
            self.assertIn(old, run)                                  # every existing field stays

    def test_a_faked_scaleway_run_saves_calls_tokens_and_cost(self):
        run, sent = self.faked_scaleway()
        self.assertGreater(sent, 0)
        self.assertEqual(run["calls"], sent)                         # real calls only, not the memoized repeats
        self.assertEqual((run["tokens_in"], run["tokens_out"]), (100 * sent, 20 * sent))
        one = (100 * 0.15 + 20 * 0.35) / 1_000_000
        self.assertAlmostEqual(run["cost_eur"], round(one * sent, 6), places=9)
        self.assertEqual(run["cost_per_100_lines"], round(run["cost_eur"] / run["lines"] * 100, 4))
        self.assertEqual(len(run["usage"]), sent)
        self.assertNotIn(FAKE_KEY, json.dumps(run))

    def test_a_model_without_a_price_gives_null_and_a_note_never_zero(self):
        run, _ = self.faked_scaleway("--model", "example-unpriced-model")
        self.assertIsNone(run["cost_eur"])
        self.assertIsNone(run["cost_per_100_lines"])
        self.assertIn("example-unpriced-model", run["cost_note"])
        self.assertGreater(run["calls"], 0)                          # the calls and tokens are still counted

    def test_a_run_fully_answered_from_memory_costs_0_not_null(self):
        """No call was made and the price is known: cost 0.0 is the truth."""
        data = load_cases()
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY}), \
                mock.patch.object(client_scaleway._log, "info"), \
                mock.patch.object(client_scaleway.urllib.request, "urlopen", side_effect=fake_response):
            client = compare.MemoizedClient(compare.PacedClient(ScalewayClient(), 0))
            compare.compare_set(data, "dev", client)                 # first pass: real (faked) calls
            mark = compare.usage_mark(client)
            second = compare.compare_set(data, "dev", client)        # second pass: every answer from memory
            fields = compare.usage_fields(compare.usage_since(client, mark), second["lines"], "scaleway",
                                          client_scaleway.DEFAULT_MODEL)
        self.assertEqual((fields["calls"], fields["cost_eur"], fields["cost_per_100_lines"]), (0, 0.0, 0.0))
        self.assertIsInstance(fields["cost_eur"], float)
        self.assertNotIn("cost_note", fields)

    def test_groq_gives_null_with_a_note_because_its_usage_is_not_recorded(self):
        fields = compare.usage_fields([], 12, "groq", "openai/gpt-oss-20b")
        self.assertEqual((fields["calls"], fields["cost_eur"], fields["cost_note"]),
                         (None, None, "usage not recorded for Groq"))

    def test_old_run_files_without_usage_still_load_and_print(self):
        old = sorted(Path(compare.RUNS_DIR).glob("*_compare.json"))[0]      # a run saved before this change
        shutil.copy(old, self.runs)
        runs = iteration_log.load_runs(self.runs)
        self.assertEqual(len(runs), 1)
        self.assertNotIn("calls", runs[0])
        self.assertNotIn("AI usage", compare.table(runs[0], details=False))


if __name__ == "__main__":
    unittest.main()
