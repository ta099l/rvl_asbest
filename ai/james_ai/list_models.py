"""List the models Scaleway offers today, from its live API, so the model is chosen from the list and not from memory.

    python -m ai.james_ai.list_models

Reads the key from the environment (SCW_SECRET_KEY), the same key as client_scaleway.py. Prints one model id
per line; put the one you choose in JAMES_SCALEWAY_MODEL.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import List, Optional

from .client_scaleway import API_URL, USER_AGENT, _UUID

MODELS_URL = API_URL.rsplit("/chat/completions", 1)[0] + "/models"


def _safe(text: str, key: str) -> str:
    """Never show the key: not as typed, and nothing that looks like a Scaleway secret key (a UUID)."""
    return _UUID.sub("[REDACTED]", text.replace(key, "[REDACTED]") if key else text)


def list_models(timeout: float = 20.0) -> List[str]:
    """The model ids from GET /v1/models, sorted. Raises RuntimeError with a message that holds no key."""
    key = os.environ.get("SCW_SECRET_KEY", "").strip()
    if not key:
        raise RuntimeError("SCW_SECRET_KEY is not set in the environment")
    request = urllib.request.Request(MODELS_URL, method="GET",
                                     headers={"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        hint = " (check the key)" if exc.code in (401, 403) else ""
        raise RuntimeError(f"Scaleway returned HTTP {exc.code}{hint}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = type(getattr(exc, "reason", exc)).__name__
        raise RuntimeError(_safe(f"Scaleway could not be reached ({reason})", key)) from None
    return sorted(m["id"] for m in payload.get("data", []) if isinstance(m, dict) and m.get("id"))


def main(argv: Optional[List[str]] = None) -> int:
    argparse.ArgumentParser(description="List the Scaleway models (live).").parse_args(argv)
    try:
        models = list_models()
    except RuntimeError as e:
        print(f"Could not list the models: {e}", file=sys.stderr)
        return 1
    for m in models:
        print(m)
    print(f"\n{len(models)} models. Choose one and set JAMES_SCALEWAY_MODEL to its id.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
