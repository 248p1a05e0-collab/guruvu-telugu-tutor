# గురువు Guruvu

A Telugu-first voice tutor for students. Ask a question in your language and, in live mode, Guruvu transcribes it, explains it, then speaks the answer. Upload a chapter PDF and it can answer from that chapter.

**Public demo:** https://guruvu-telugu-tutor.onrender.com

The public instance runs without an API key. Tap the Telugu photosynthesis sample to hear a saved Bulbul recording from an earlier real Sarvam run. That sample does not make a new API call. Other typed questions return an offline text-only demo answer. The microphone and chapter parser are disabled in offline mode so the demo does not imply those live services ran.

![Offline demo answer and the four Sarvam models used in live mode](docs/screen-demo.png)

## Why Guruvu

Many Indian students read textbooks in English, discuss lessons in Telugu, and have no one to ask when they get stuck. Guruvu is a tutor that can speak the student's language and, in live mode, stay grounded in the chapter they are studying.

## Live-mode pipeline

| Sarvam product | Model | Role |
| --- | --- | --- |
| Speech to text | `saaras:v4` | Transcribes a spoken question |
| Chat completions | `sarvam-105b-conversations` | Writes a short, spoken-style explanation |
| Text to speech | `bulbul:v4-flash` | Speaks the answer |
| Document AI | `sarvam-vision-v1` | Parses an uploaded chapter PDF |

For a voice question, the path is Saaras v4 → chapter lookup (if a chapter is loaded) → Sarvam 105B → Bulbul v4 Flash. PDF parsing uses Sarvam Vision. The page shows these models in both modes, but the offline demo makes no Sarvam calls.

## Run locally

Requirements: Python 3.10 or newer.

```bash
git clone https://github.com/248p1a05e0-collab/guruvu-telugu-tutor.git
cd guruvu-telugu-tutor
SARVAM_MOCK=1 bash run.sh
```

This starts the keyless offline demo at `http://127.0.0.1:8000`. Try the Telugu photosynthesis sample for the saved audio. Other typed questions show clearly labeled demo text.

For live Sarvam calls, copy `.env.example` to `.env`, add your own API key locally, set `SARVAM_MOCK=0`, and run `bash run.sh`. Never commit `.env`. Microphone and PDF chapter parsing need live mode. The public Render instance does not store the API key.

## Chapter mode

In live mode, upload a PDF chapter. Sarvam Vision extracts the text, Guruvu splits it into passages, and each question retrieves the closest passages. The tutor is instructed to answer from those passages and say when the chapter does not cover something. Retrieval is local TF-IDF-style word overlap; it does not use an embedding service or vector database.

## Screenshots and sample

- [Offline demo with the saved voice answer](docs/screen-demo.png)
- [Live-mode answer screen](docs/screen-answer.png)
- [Responsive mobile layout](docs/screen-mobile.png)
- [Home screen](docs/screen-home.png)
- [Saved Telugu sample audio](docs/sample-answer.wav)

The bundled WAV is a real Bulbul answer generated in an earlier one-off Sarvam run. Its text is the response shown for the exact sample question. Playing it from the demo does not call Sarvam again.

## Checks

```bash
python tests/test_core.py
```

These local checks cover chapter retrieval, tutor prompts, audio handling, and the offline sample path. They make no Sarvam API calls. `scripts/selftest.py` calls live endpoints and can consume credits; do not run it unless you intentionally want a live API check.

## Project layout

```text
app/
  main.py      FastAPI routes and mode-aware responses
  sarvam.py    Sarvam API client and error mapping
  tutor.py     Teaching prompt and per-session history
  chapters.py  PDF chapter chunking and local retrieval
  mock.py      Honest keyless demo responses and saved sample audio
static/        Responsive browser UI
tests/        Local checks and an API stub
 docs/         Screenshots and the saved audio sample
```

## Known limits

- The public instance is an offline demo. New questions do not use a Sarvam model there.
- Microphone transcription and PDF parsing require an API key and credits in live mode.
- The browser microphone path still needs a device-level check on the user's laptop.

## Possible next improvements

- Stream Bulbul audio so speech starts before the full answer is ready.
- Let students keep a library of chapters by subject.
- Add barge-in so a student can interrupt the answer.
