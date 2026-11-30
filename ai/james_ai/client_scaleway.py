"""Scaleway Generative APIs client for the existing proposal-only AI interface.

Scaleway is a French company and the models run on its own servers in Paris.
The API is OpenAI compatible. The secret key is read from the process
environment (SCW_SECRET_KEY), never from a file. Request content is never
written to the usage log; only operational metadata and token-based cost are.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Optional


API_URL = "https://api.scaleway.ai/v1/chat/completions"
USER_AGENT = "james-rvl/0.1"
MAX_RETRY_WAIT = 30.0   # seconds
# Check the exact model name in the Scaleway console or at GET /v1/models before use.
DEFAULT_MODEL = "mistral-small-3.2-24b-instruct-2506"
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "proposals": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "sample": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    "confidence": {"anyOf": [
                        {"type": "string", "enum": ["high", "medium", "low"]},
                        {"type": "null"},
                    ]},
                    "reason": {"type": "string"},
                },
                "required": ["n", "sample", "confidence", "reason"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["proposals"],
    "additionalProperties": False,
}
PRICES_PER_MILLION_EUR = {
    # (input, output) in euro per million tokens, as listed by Scaleway.
    # Update when Scaleway changes them. Unknown models log no cost.
    "mistral-small-3.2-24b-instruct-2506": (0.15, 0.35),
}

_log = logging.getLogger("james.scaleway")
if not _log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("Scaleway usage %(message)s"))
    _log.addHandler(_handler)
    _log.setLevel(logging.INFO)
    _log.propagate = False

_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


class ScalewayClient:
    """Call Scaleway chat completions and return the model's raw text response."""

    def __init__(self, model: Optional[str] = None, timeout: Optional[float] = None,
                 prompt_version: Optional[str] = None):
        self.api_key = os.environ.get("SCW_SECRET_KEY", "").strip()
        if not self.api_key:
            raise RuntimeError("SCW_SECRET_KEY is not set in the environment")
        self.model = model or os.environ.get("JAMES_SCALEWAY_MODEL", DEFAULT_MODEL).strip()
        self.timeout = timeout if timeout is not None else float(os.environ.get("JAMES_SCALEWAY_TIMEOUT", "60"))
        self.prompt_version = (prompt_version or os.environ.get("JAMES_PROMPT") or "v1_baseline")
        self.max_tokens = int(os.environ.get("JAMES_SCALEWAY_MAX_TOKENS", "4096"))

    def _send(self, request: urllib.request.Request) -> dict:
        """POST once; on HTTP 429 wait as asked (capped), then try once more."""
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code != 429 or attempt == 2:
                    raise
                try:
                    wait = float(exc.headers.get("retry-after", "10"))
                except (TypeError, ValueError, AttributeError):
                    wait = 10.0
                time.sleep(min(max(wait, 1.0), MAX_RETRY_WAIT))
        raise AssertionError("unreachable")

    def _redact(self, value: str) -> str:
        value = value.replace(self.api_key, "[REDACTED]")
        return _UUID.sub("[REDACTED]", value)

    def complete(self, text: str) -> str:
        """Send one prompt; failures are raised for ai_step to turn into no-link results."""
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": text}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "james_link_proposals",
                    "strict": True,
                    "schema": RESPONSE_SCHEMA,
                },
            },
            "max_tokens": self.max_tokens,
            "temperature": 0,
        }).encode("utf-8")
        request = urllib.request.Request(
            API_URL,
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        start = time.monotonic()
        try:
            payload = self._send(request)
        except urllib.error.HTTPError as exc:
            # Surface only structured error fields; never headers or the request body.
            details = ""
            try:
                raw_error = exc.read().decode("utf-8", errors="replace")
                error_payload = json.loads(raw_error) if raw_error else {}
                error = error_payload.get("error", error_payload) if isinstance(error_payload, dict) else {}
                if isinstance(error, dict):
                    fields = [error.get("code"), error.get("type"), error.get("message")]
                    safe = [self._redact(v)[:500] for v in fields if isinstance(v, str) and v]
                    if safe:
                        details = ": " + " | ".join(safe)
                if not details and raw_error:
                    details = ": " + self._redact(raw_error)[:500]
            except (json.JSONDecodeError, AttributeError):
                pass
            raise RuntimeError(f"Scaleway returned HTTP {exc.code}{details}") from None
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Scaleway request failed ({type(exc.reason).__name__})") from None

        choices = payload.get("choices") or []
        if not choices:
            raise RuntimeError("Scaleway response contained no choices")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if not isinstance(content, str):
            raise RuntimeError("Scaleway response did not contain text")

        usage = payload.get("usage") or {}
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        prices = PRICES_PER_MILLION_EUR.get(self.model)
        estimated_cost = None
        if prices and isinstance(input_tokens, int) and isinstance(output_tokens, int):
            estimated_cost = round((input_tokens * prices[0] + output_tokens * prices[1]) / 1_000_000, 8)
        record = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "provider": "scaleway",
            "model": self.model,
            "prompt_version": self.prompt_version,
            "prompt_fingerprint": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
            "prompt_characters": len(text),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost_eur": estimated_cost,
            "elapsed_seconds": round(time.monotonic() - start, 3),
        }
        _log.info(json.dumps(record, sort_keys=True))
        return content
