# Dictation on the Fieldwork page (field note to sample form)

An inspector records or types a note on site. James turns it into a **proposal** for the "Register a sample" form.
With the box "Register the sample straight away" ticked (default) the sample is registered at once; it stays editable and every change is logged. With the box off, the inspector checks the filled form and presses Register sample.

## Flow

1. Browser: Record button (MediaRecorder, max 60 seconds) or a text box (also works with the keyboard dictation of a phone, or a tool such as Wispr Flow).
2. `POST /api/fieldnote-audio` (raw recording) or `POST /api/fieldnote` (`{"text": ...}`). Login required.
3. `app/speech.py`: ffmpeg converts the recording to 16 kHz mono WAV in a temporary folder (removed at once). The WAV goes to Scaleway Whisper (`/v1/audio/transcriptions`). The recording is never stored.
4. `app/fieldnote.py`: the text goes to the Scaleway chat model with a fixed schema. Every value is checked again in `clean()`: code format (MM-12), source (B03), quantity (number), unit and condition (allowed values only), duplicate codes. Empty when not understood. Warnings are shown to the inspector.
5. The form is filled in (green outline) and registered, or left for the inspector to check.

## Privacy and limits

- Same provider, key, EU region and spending guard as the lab AI step. Audio counts as calls and as tokens (80 ms = 1 token).
- The model only gets the note text and the allowed values, not the project data and not the register. If the inspector says a ship or client name, it is part of the note: it goes to Scaleway (EU) under the same terms as the lab AI and is not stored. The form has no ship field, so it is not used.
- Off in replay mode (`JAMES_AI_PROVIDER` not `scaleway`): the routes answer 503 with a plain message.
- Settings: `JAMES_SCALEWAY_STT_MODEL` (default `whisper-large-v3`, check the exact name in `GET /v1/models`), `JAMES_STT_LANGUAGE` (default `nl`).
- The server needs ffmpeg (installed by `deploy/scaleway/setup.sh`).

## Not done or not measured

- The quality of Whisper on Dutch ship terms and sample numbers is not measured yet. Test with fictitious recordings before any claim.
- Needs internet on the device. No offline mode.
- A recording is attached to nothing: the note is not kept, and the photo is not linked to the note.
- Contract v1 (lab linking) is unchanged. `ScalewayClient.complete()` got two optional arguments (`schema`, `schema_name`) so this feature can reuse the key, retry and limits.

Tests: `python3 -m unittest app.test_fieldnote`
