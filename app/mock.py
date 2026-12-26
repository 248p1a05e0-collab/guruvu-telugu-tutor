"""Offline stand-in for the Sarvam calls.

It exists for two honest uses: building the page before credits exist, and a
judge opening the repo without a key. Every response is tagged mock=true and
the page labels saved audio as a sample, so nobody mistakes it for a live call.
"""
from __future__ import annotations

import io
import wave
from pathlib import Path

MOCK_TEXT = {
    "te-IN": "ఇది డెమో మోడ్. నిజమైన సర్వం జవాబు కోసం ఏపీఐ కీ మరియు క్రెడిట్స్ కావాలి.",
    "hi-IN": "यह डेमो मोड है। असली सर्वम जवाब के लिए एपीआई कुंजी और क्रेडिट चाहिए।",
    "en-IN": "This is demo mode. A real Sarvam answer needs an API key with credits.",
}

DEMO_QUESTION = "ఫోటోసింథసిస్ అంటే ఏమిటి?"
DEMO_ANSWER = (
    "ఫోటోసింథసిస్ అంటే మొక్కలు సూర్యరశ్మిని ఉపయోగించి తమ ఆహారాని తయారు చేసుకునే ప్రక్రియ అని అర్థం. "
    "ఈ ప్రక్రియలో మొక్కలు గాలిలోని కార్బన్ డయాక్సైడ్ ను, మట్టిలోని నీటిని తీసుకుని ఆక్సిజన్ ను బయటకు వదులుతాయి. "
    "ఇది మనకు చాలా అవసరమైన ఆక్సిజన్ ను ఇస్తుంది. అలాగే ఒక చిన్న మొక్క పెరగడానికి కూడా ఇది చాలా ముఖ్యం. "
    "ఈ ప్రక్రియ ఎలా జరుగుతుందో మీకు అర్థమైందా?"
)
_SAMPLE_AUDIO = Path(__file__).resolve().parent.parent / "docs" / "sample-answer.wav"


def demo_response(question: str, language: str, chapter_title: str | None = None) -> dict:
    """Return an offline text reply or the saved audio for the exact sample question."""
    is_sample_question = (
        language == "te-IN"
        and not chapter_title
        and " ".join(question.split()) == DEMO_QUESTION
    )
    if is_sample_question and _SAMPLE_AUDIO.is_file():
        return {
            "answer": DEMO_ANSWER,
            "audio": _SAMPLE_AUDIO.read_bytes(),
            "notice": "Saved sample playback: this recorded Bulbul answer matches the Telugu sample question. No Sarvam API call was made.",
        }
    return {
        "answer": mock_answer(question, language, chapter_title),
        "audio": None,
        "notice": "Offline demo: no Sarvam call was made. New questions get text-only replies; live speech and PDF parsing need a Sarvam key.",
    }


def mock_transcript(language: str) -> str:
    return {
        "te-IN": "ఇది డెమో ప్రశ్న.",
        "hi-IN": "यह डेमो सवाल है.",
        "en-IN": "This is a demo question.",
    }.get(language, "This is a demo question.")


def mock_answer(question: str, language: str, chapter_title: str | None = None) -> str:
    if chapter_title:
        return (
            f"[DEMO] Chapter '{chapter_title}' is loaded and the question was: {question}. "
            "In live mode Sarvam 105B answers from the parsed chapter text."
        )
    return f"[DEMO] You asked: {question}. In live mode Sarvam 105B answers this in the chosen language."


def silent_wav(seconds: float = 0.6, rate: int = 22050) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))
    return buffer.getvalue()
