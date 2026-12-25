"""Offline stand-in for the Sarvam calls.

It exists for two honest uses: building the page before credits exist, and a
judge opening the repo without a key. Every response it produces is tagged
mock=true, and the page shows a red banner, so nobody mistakes it for a real
Sarvam answer.
"""
from __future__ import annotations

import io
import wave

MOCK_TEXT = {
    "te-IN": "ఇది డెమో మోడ్. నిజమైన సర్వం జవాబు కోసం ఏపీఐ కీ మరియు క్రెడిట్స్ కావాలి.",
    "hi-IN": "यह डेमो मोड है। असली सर्वम जवाब के लिए एपीआई कुंजी और क्रेडिट चाहिए।",
    "en-IN": "This is demo mode. A real Sarvam answer needs an API key with credits.",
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
