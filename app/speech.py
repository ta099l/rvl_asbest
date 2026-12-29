"""Speech to text for field notes: convert the recording, send it to Scaleway Whisper (EU), return the text.

The recording is never written to the project folder and never stored. ffmpeg converts it in a temporary
folder that is removed at once. The key and the spending guard are the same as for the AI step.
"""
import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from ai.james_ai import client_scaleway

STT_URL = "https://api.scaleway.ai/v1/audio/transcriptions"
DEFAULT_STT_MODEL = "whisper-large-v3"
MAX_SECONDS = 120
# A fixed hint that helps Whisper with our words. It holds no project data.
VOCAB_HINT = ("Scheepsinspectie. Monster MM-12, bronblad B03, asbest, isolatie, pakking, flens, leiding, "
              "machinekamer, dek, kg, m2.")


class SpeechError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def to_wav(audio: bytes) -> bytes:
    """Any browser recording (webm, mp4, ogg) to 16 kHz mono WAV, the format Scaleway accepts."""
    if not audio:
        raise SpeechError("The recording is empty.", 400)
    if shutil.which("ffmpeg") is None:
        raise SpeechError("The server cannot convert audio (ffmpeg is not installed). Type the note instead.", 503)
    with tempfile.TemporaryDirectory(prefix="james-audio-") as tmp:
        src, dst = Path(tmp) / "in.bin", Path(tmp) / "out.wav"
        src.write_bytes(audio)
        try:
            run = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", str(MAX_SECONDS), "-vn",
                                  "-ac", "1", "-ar", "16000", str(dst)], capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            raise SpeechError("Converting the recording took too long.", 502)
        if run.returncode != 0 or not dst.exists() or dst.stat().st_size <= 44:
            raise SpeechError("The recording could not be read. Try again or type the note.", 400)
        return dst.read_bytes()


def seconds_of(wav: bytes) -> float:
    return max(len(wav) - 44, 0) / 32000.0        # 16 kHz, 16 bit, mono


def _multipart(fields: dict, filename: str, data: bytes, content_type: str):
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                  f"Content-Type: {content_type}\r\n\r\n").encode("utf-8") + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def transcribe(wav: bytes, client) -> str:
    """Send the WAV to Scaleway and return the text. `client` is a ScalewayClient (key, retry, redaction)."""
    model = os.environ.get("JAMES_SCALEWAY_STT_MODEL", DEFAULT_STT_MODEL).strip()
    fields = {"model": model, "language": os.environ.get("JAMES_STT_LANGUAGE", "nl"),
              "response_format": "json", "temperature": "0", "prompt": VOCAB_HINT}
    body, ctype = _multipart(fields, "note.wav", wav, "audio/wav")
    request = urllib.request.Request(STT_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {client.api_key}", "Content-Type": ctype, "User-Agent": client_scaleway.USER_AGENT})
    try:
        client_scaleway.BUDGET.reserve()          # same hard limits as the AI step; raises before anything is sent
    except RuntimeError as e:
        raise SpeechError(str(e), 503)
    try:
        payload = client._send(request)
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            raw = json.loads(exc.read().decode("utf-8", errors="replace") or "{}")
            err = raw.get("error", raw) if isinstance(raw, dict) else {}
            msg = err.get("message") if isinstance(err, dict) else None
            detail = ": " + client._redact(msg)[:300] if isinstance(msg, str) else ""
        except (ValueError, AttributeError):
            pass
        raise SpeechError(f"Speech recognition returned HTTP {exc.code}{detail}", 502) from None
    except urllib.error.URLError as exc:
        raise SpeechError(f"Speech recognition could not be reached ({type(exc.reason).__name__}).", 502) from None
    text = payload.get("text") if isinstance(payload, dict) else None
    if not isinstance(text, str):
        raise SpeechError("Speech recognition gave no text.", 502)
    client_scaleway.BUDGET.add_tokens(int(seconds_of(wav) / 0.08))     # Scaleway counts 80 ms as one token
    text = text.strip()
    if not text:
        raise SpeechError("Nothing was heard in the recording. Try again closer to the microphone.", 422)
    return text
