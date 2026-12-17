import io
import json
import os
import unittest
from unittest import mock

from ai.james_ai import client_scaleway
from ai.james_ai.client_scaleway import ScalewayClient

FAKE_KEY = "11111111-2222-3333-4444-555555555555"   # not a real key


def fake_response(content: str):
    body = {"choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
    return io.BytesIO(json.dumps(body).encode("utf-8"))


class ScalewayRequest(unittest.TestCase):
    def setUp(self):
        client_scaleway.BUDGET = client_scaleway._Budget()
        env = mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY})
        env.start()
        self.addCleanup(env.stop)

    def sent_request(self):
        with mock.patch.object(client_scaleway.urllib.request, "urlopen",
                               return_value=fake_response('{"proposals": []}')) as urlopen, \
                mock.patch.object(client_scaleway._log, "info"):
            answer = ScalewayClient().complete("prompt text")
        self.assertEqual(answer, '{"proposals": []}')
        return urlopen.call_args[0][0]

    def test_request_goes_to_scaleway_in_paris(self):
        req = self.sent_request()
        self.assertEqual(req.full_url, "https://api.scaleway.ai/v1/chat/completions")

    def test_key_comes_from_the_environment(self):
        req = self.sent_request()
        self.assertEqual(req.get_header("Authorization"), f"Bearer {FAKE_KEY}")

    def test_request_asks_for_strict_json_and_holds_no_secret(self):
        req = self.sent_request()
        body = json.loads(req.data.decode("utf-8"))
        self.assertEqual(body["response_format"]["type"], "json_schema")
        self.assertNotIn(FAKE_KEY, req.data.decode("utf-8"))

    def test_error_message_hides_the_key(self):
        body = json.dumps({"error": {"code": "unauthorized", "type": "auth",
                                     "message": f"Bad key {FAKE_KEY} for project 99999999-aaaa-bbbb-cccc-dddddddddddd"}})
        err = client_scaleway.urllib.error.HTTPError(client_scaleway.API_URL, 401, "Unauthorized", {},
                                                     io.BytesIO(body.encode("utf-8")))
        with mock.patch.object(client_scaleway.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                ScalewayClient().complete("prompt text")
        text = str(ctx.exception)
        self.assertIn("HTTP 401", text)
        self.assertNotIn(FAKE_KEY, text)
        self.assertNotIn("99999999-aaaa", text)

    def rate_limited(self, wait="2"):
        return client_scaleway.urllib.error.HTTPError(client_scaleway.API_URL, 429, "Too Many Requests",
                                                      {"retry-after": wait}, io.BytesIO(b"{}"))

    def test_rate_limit_waits_as_asked_and_tries_once_more(self):
        with mock.patch.object(client_scaleway.urllib.request, "urlopen",
                               side_effect=[self.rate_limited("2"), fake_response('{"proposals": []}')]) as urlopen, \
                mock.patch.object(client_scaleway.time, "sleep") as sleep, \
                mock.patch.object(client_scaleway._log, "info"):
            self.assertEqual(ScalewayClient().complete("prompt text"), '{"proposals": []}')
        sleep.assert_called_once_with(2.0)
        self.assertEqual(urlopen.call_count, 2)

    def test_second_rate_limit_gives_up(self):
        with mock.patch.object(client_scaleway.urllib.request, "urlopen",
                               side_effect=[self.rate_limited("999"), self.rate_limited()]) as urlopen, \
                mock.patch.object(client_scaleway.time, "sleep") as sleep:
            with self.assertRaises(RuntimeError) as ctx:
                ScalewayClient().complete("prompt text")
        self.assertIn("HTTP 429", str(ctx.exception))
        sleep.assert_called_once_with(client_scaleway.MAX_RETRY_WAIT)
        self.assertEqual(urlopen.call_count, 2)

    def test_usage_log_has_no_prompt_text(self):
        with mock.patch.object(client_scaleway.urllib.request, "urlopen",
                               return_value=fake_response('{"proposals": []}')), \
                mock.patch.object(client_scaleway._log, "info") as info:
            ScalewayClient().complete("secret prompt text")
        logged = info.call_args[0][0]
        self.assertNotIn("secret prompt text", logged)
        self.assertIn('"provider": "scaleway"', logged)

    def test_missing_key_stops_before_any_call(self):
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": ""}):
            with self.assertRaises(RuntimeError):
                ScalewayClient()


class ScalewaySpendingGuard(unittest.TestCase):
    """A hard limit in code: past it nothing is sent, so nothing can be billed."""

    def setUp(self):
        client_scaleway.BUDGET = client_scaleway._Budget()
        self.addCleanup(setattr, client_scaleway, "BUDGET", client_scaleway._Budget())

    def run_calls(self, env, count):
        sent = 0
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY, **env}), \
                mock.patch.object(client_scaleway._log, "info"), \
                mock.patch.object(client_scaleway.urllib.request, "urlopen",
                                  side_effect=lambda *a, **k: fake_response('{"proposals": []}')) as urlopen:
            client = ScalewayClient()
            for _ in range(count):
                try:
                    client.complete("prompt text")
                except RuntimeError as exc:
                    last = str(exc)
                    break
            else:
                last = ""
            sent = urlopen.call_count
        return sent, last

    def test_daily_call_limit_stops_before_sending(self):
        sent, message = self.run_calls({"JAMES_AI_DAILY_CALLS": "3"}, 10)
        self.assertEqual(sent, 3)
        self.assertIn("daily limit", message)

    def test_per_minute_limit_stops_a_burst(self):
        sent, message = self.run_calls({"JAMES_AI_CALLS_PER_MINUTE": "2"}, 10)
        self.assertEqual(sent, 2)
        self.assertIn("per-minute limit", message)

    def test_daily_token_limit_stops_further_calls(self):
        sent, message = self.run_calls({"JAMES_AI_DAILY_TOKENS": "30"}, 10)   # 15 tokens per fake call
        self.assertEqual(sent, 2)
        self.assertIn("token limit", message)

    def test_count_survives_a_restart_when_a_file_is_set(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            env = {"JAMES_AI_DAILY_CALLS": "3", "JAMES_AI_USAGE_FILE": os.path.join(folder, "usage.json")}
            first, _ = self.run_calls(env, 2)
            client_scaleway.BUDGET = client_scaleway._Budget()   # a new process
            second, message = self.run_calls(env, 5)
        self.assertEqual((first, second), (2, 1))
        self.assertIn("daily limit", message)


# ---------- usage records: kept by the client, handed to the AI run (6 Dec 2026) ----------
REQUEST = {"report_id": "LAB-1", "register": [{"code": "S-01", "location": "Engine room", "material": "Insulation",
                                               "colour": "grey"}],
           "rows": [{"n": 1, "raw_id": "S01", "description": "Pipe insulation, engine room", "result": "Chrysotile 5%"}]}
ANSWER = '{"proposals": [{"n": 1, "sample": "S-01", "confidence": "high", "reason": "ANSWER-TEXT-7731"}]}'


def response_with(tokens_in: int, tokens_out: int, content: str = ANSWER):
    body = {"choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": tokens_in, "completion_tokens": tokens_out}}
    return io.BytesIO(json.dumps(body).encode("utf-8"))


class UsageRecords(unittest.TestCase):
    def setUp(self):
        client_scaleway.BUDGET = client_scaleway._Budget()
        self.addCleanup(setattr, client_scaleway, "BUDGET", client_scaleway._Budget())
        for p in (mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY}),
                  mock.patch.object(client_scaleway._log, "info")):
            self.log = p.start()
            self.addCleanup(p.stop)

    def test_the_client_keeps_exactly_the_record_it_logs(self):
        with mock.patch.object(client_scaleway.urllib.request, "urlopen", return_value=response_with(10, 5)):
            client = ScalewayClient()
            client.complete("prompt text")
        logged = json.loads(self.log.call_args[0][0])
        self.assertEqual(client.usage, [logged])
        self.assertEqual((logged["input_tokens"], logged["output_tokens"], logged["estimated_cost_eur"]),
                         (10, 5, round((10 * 0.15 + 5 * 0.35) / 1_000_000, 8)))

    def test_a_record_holds_no_prompt_text_no_answer_text_and_no_key(self):
        with mock.patch.object(client_scaleway.urllib.request, "urlopen", return_value=response_with(10, 5)):
            client = ScalewayClient()
            client.complete("PROMPT-TEXT-4410 about sample S-01")
        stored = json.dumps(client.usage)
        for secret in ("PROMPT-TEXT-4410", "ANSWER-TEXT-7731", FAKE_KEY):
            self.assertNotIn(secret, stored)

    def test_one_client_reused_for_two_runs_gives_each_run_only_its_own_records(self):
        from ai.james_ai.ai_step import propose
        with mock.patch.object(client_scaleway.urllib.request, "urlopen",
                               side_effect=[response_with(10, 5), response_with(20, 7)]):
            client = ScalewayClient()
            first = propose(REQUEST, client)
            second = propose(dict(REQUEST, report_id="LAB-2"), client)
        self.assertEqual(first.response["proposals"][0]["sample"], "S-01")
        self.assertEqual([(u["input_tokens"], u["output_tokens"]) for u in first.usage], [(10, 5)])
        self.assertEqual([(u["input_tokens"], u["output_tokens"]) for u in second.usage], [(20, 7)])
        self.assertEqual(len(client.usage), 2)                      # the client still has both

    def test_two_runs_at_the_same_time_in_two_threads_do_not_mix_their_records(self):
        """The app shares one client between request threads: each run must get its own record only."""
        import threading
        from ai.james_ai.ai_step import propose
        both_inside = threading.Barrier(2, timeout=5)

        def answer(request, timeout=None):
            both_inside.wait()                                      # both threads are mid-call together
            tokens = 111 if b"LAB-A" in request.data else 222
            return response_with(tokens, 1)

        runs = {}
        with mock.patch.object(client_scaleway.urllib.request, "urlopen", side_effect=answer):
            client = ScalewayClient()
            def run(r):        # the marker goes in the lab line: the prompt holds the lines, not the report id
                rows = [dict(REQUEST["rows"][0], description=f"{r} pipe insulation, engine room")]
                runs[r] = propose(dict(REQUEST, report_id=r, rows=rows), client)
            threads = [threading.Thread(target=run, args=(r,)) for r in ("LAB-A", "LAB-B")]
            for t in threads:
                t.start()
            for t in threads:
                t.join(5)
        self.assertEqual([u["input_tokens"] for u in runs["LAB-A"].usage], [111])
        self.assertEqual([u["input_tokens"] for u in runs["LAB-B"].usage], [222])

    def test_a_failed_call_leaves_no_record(self):
        from ai.james_ai.ai_step import propose
        with mock.patch.object(client_scaleway.urllib.request, "urlopen",
                               side_effect=client_scaleway.urllib.error.URLError(OSError("down"))):
            run = propose(REQUEST, ScalewayClient())
        self.assertIsNone(run.response["proposals"][0]["sample"])
        self.assertEqual(run.usage, [])


class ListModels(unittest.TestCase):
    def test_lists_the_model_ids_from_the_live_endpoint_with_the_same_key(self):
        from ai.james_ai import list_models as lm
        body = io.BytesIO(json.dumps({"data": [{"id": "model-b"}, {"id": "model-a"}, {"object": "x"}]}).encode())
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY}), \
                mock.patch.object(lm.urllib.request, "urlopen", return_value=body) as urlopen:
            self.assertEqual(lm.list_models(), ["model-a", "model-b"])
        req = urlopen.call_args[0][0]
        self.assertEqual((req.full_url, req.get_method()), ("https://api.scaleway.ai/v1/models", "GET"))
        self.assertEqual(req.get_header("Authorization"), f"Bearer {FAKE_KEY}")

    def test_clear_errors_that_never_show_the_key(self):
        from ai.james_ai import list_models as lm
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": ""}):
            with self.assertRaisesRegex(RuntimeError, "SCW_SECRET_KEY"):
                lm.list_models()
        err = client_scaleway.urllib.error.HTTPError("u", 401, "Unauthorized", {}, io.BytesIO(b"{}"))
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY}), \
                mock.patch.object(lm.urllib.request, "urlopen", side_effect=err):
            with self.assertRaisesRegex(RuntimeError, r"HTTP 401 \(check the key\)") as ctx:
                lm.list_models()
        self.assertNotIn(FAKE_KEY, str(ctx.exception))
        with mock.patch.dict(os.environ, {"SCW_SECRET_KEY": FAKE_KEY}), \
                mock.patch.object(lm.urllib.request, "urlopen",
                                  side_effect=client_scaleway.urllib.error.URLError(OSError("down"))):
            with self.assertRaisesRegex(RuntimeError, "could not be reached"):
                lm.list_models()


if __name__ == "__main__":
    unittest.main()

