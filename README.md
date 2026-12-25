# గురువు Guruvu — a Telugu-first voice tutor

Ask a question out loud. Guruvu answers out loud, in Telugu, Hindi or English.
Drop in a chapter PDF and it teaches from that chapter instead of from general knowledge.

Built for the **Sarvam Year-End Hackathon**, Track 4 — *Learn a New Skill*.

![Guruvu home](docs/screen-home.png)

## Why this project

Most Indian students study in a language they do not think in. A textbook explains in English,
the lecture is in Telugu, and the doubt is in the student's head at 11 pm with nobody to ask.
Guruvu is the teacher who is always there, speaks the student's language, and stays on the chapter
they actually have to pass.

Telugu first, on purpose. Almost nobody builds deep Telugu voice apps, and Sarvam's models are the
ones that handle it properly.

## Four Sarvam products in one loop

| Product | Model | Where it is used |
| --- | --- | --- |
| Speech to text | `saaras:v4` | `app/sarvam.py::transcribe` — the student's spoken question becomes text |
| Chat completions | `sarvam-105b-conversations` | `app/sarvam.py::chat` — the tutor's answer, written to be spoken |
| Text to speech | `bulbul:v4-flash` | `app/sarvam.py::speak` — the answer becomes Telugu audio |
| Document AI (Parse) | `sarvam-vision-v1` | `app/sarvam.py::parse_pdf` — the chapter PDF becomes teachable text |

A single turn: **voice → Saaras v4 → chapter lookup → Sarvam 105B → Bulbul v4 Flash → voice.**

## Run it

```bash
git clone https://github.com/248p1a05e0-collab/guruvu-telugu-tutor.git
cd guruvu-telugu-tutor
./run.sh                      # creates .venv, installs, starts on http://127.0.0.1:8000
```

The first run writes `.env` and stops. Put your key in it and run `./run.sh` again:

```
SARVAM_API_KEY=sk_...
```

Then open **http://127.0.0.1:8000** in Chrome or Edge, allow the microphone, and tap the big button.

No key yet? `SARVAM_MOCK=1 ./run.sh` runs the whole page without calling Sarvam. It is clearly
labelled demo mode and never pretends to be a real answer.

### Try it without a microphone

Type the question instead of speaking — same pipeline minus Saaras. `http://127.0.0.1:8000/?demo=1`
opens a worked example.

## Chapter mode

1. Drop a PDF chapter (up to 20 pages per Document AI job) on the right-hand panel.
2. Sarvam Vision parses it into text with layout and reading order.
3. Guruvu splits it into ~1400-character passages and keeps them with the session.
4. Each question pulls the three best-matching passages, and the tutor is told to teach **only**
   from them, and to say so when the chapter does not cover something.

Retrieval is a small TF-IDF overlap score (`app/chapters.py`), so there is no embedding service,
no vector database, and no second API bill. It runs in milliseconds on a laptop and works on Telugu
because Telugu separates words with spaces like English does.

## Languages

Telugu, Hindi and English are switchable at any time; the voice changes with the language:

| Language | Voice |
| --- | --- |
| `te-IN` | `kavitha_te_conversation` |
| `hi-IN` | `aditya_hi_conversational` |
| `en-IN` | `amelia_en_conversational` |

Saaras returns the language it heard, so a Hindi question inside a Telugu session is answered in
Hindi. The tutor prompt is written for speech: short sentences, no markdown, no bullets, one idea
at a time, and it ends with a question that checks understanding.

![Answer](docs/screen-answer.png)

## Project layout

```
app/
  main.py      FastAPI routes: /api/ask, /api/ask-text, /api/chapter, /api/health
  sarvam.py    client for the four Sarvam APIs, with real error mapping
  tutor.py     the teacher prompt and per-session memory
  chapters.py  chunking, retrieval, on-disk chapter store
  mock.py      offline stand-in, always labelled mock
  config.py    settings from .env
static/        the page: record, ask, play (no framework, no build step)
tests/         core checks, plus a local stub of the Sarvam API
scripts/       selftest.py - ping each endpoint once and print the truth
```

## Checks

```bash
python tests/test_core.py      # chunking, retrieval, prompts, audio joining
python scripts/selftest.py     # one real call per endpoint, prints status codes
```

## What has actually been run

Everything below was run on the real Sarvam API, not mocked:

- A spoken Telugu question went through the app's voice endpoint. Saaras v4 heard it exactly:
  "ఫోటోసింథసిస్ అంటే ఏమిటి?" (what is photosynthesis).
- Sarvam 105B answered in Telugu, three sentences, ending with a question that checks understanding.
- Bulbul v4 Flash returned 27 seconds of Telugu audio. Transcribing that file back gives the same
  words, so the audio really is the answer spoken. Listen: [docs/sample-answer.wav](docs/sample-answer.wav).
- Timings for that turn: heard in 1.5s, thought 0.6s, spoke in 3.4s, 5.4s in total.
- A Telugu chapter PDF was printed, uploaded, parsed by Sarvam Vision, and answered from: the reply
  said "this chapter says respiration happens in the mitochondria", with nothing invented.
- Speech to text, text to speech in all three languages, chat, and Document AI each accept the exact
  payloads the app sends.

The one thing not yet proven is a human speaking into a real microphone on his laptop: the browser
recording path is wired and the endpoint it calls is the one tested above, but the first live
recording is his to do.

`scripts/selftest.py` re-runs the three cheap checks whenever the balance looks wrong.

## Next commits

- Real end-to-end recording once credits land (screenshot + audio sample in this README)
- Streaming TTS over WebSocket so the first sentence plays while the rest is still generating
- Barge-in: stop the answer when the student starts talking
- Chapter library with subjects, so a student can keep a whole term's PDFs
- A weekly recap the student can listen to on the way to college
