"""Ping each Sarvam endpoint once and print exactly what came back.

Run it after adding credits:  python scripts/selftest.py
It never hides a failure behind a friendly message.
"""
from __future__ import annotations

import base64
import io
import json
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.sarvam import CreditsExhausted, SarvamClient, SarvamError  # noqa: E402


def tone_wav(seconds: float = 1.0, rate: int = 16000) -> bytes:
    """A short 440 Hz tone so speech-to-text has a real audio file to reject."""
    import math
    import struct

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * t / rate))) for t in range(int(rate * seconds))
        )
        w.writeframes(frames)
    return buffer.getvalue()


async def main() -> int:
    if not settings.api_key:
        print("SARVAM_API_KEY is empty. Put it in .env first.")
        return 2
    print(f"base url : {settings.base_url}")
    print(f"key      : {settings.api_key[:8]}… ({len(settings.api_key)} chars)")
    client = SarvamClient(settings.api_key, settings.base_url)
    failures = 0
    try:
        # 1. speech to text
        try:
            result = await client.transcribe(tone_wav(), filename="tone.wav", content_type="audio/wav", language_code="te-IN")
            print(f"[ok]   speech-to-text  -> {result['transcript']!r}")
        except SarvamError as exc:
            failures += 1
            print(f"[FAIL] speech-to-text  -> {exc.status} {exc.code}: {exc.message}")

        # 2. chat
        try:
            text = await client.chat(
                [{"role": "user", "content": "Telugu lo rendu vaakyaalu cheppu."}],
                model=settings.llm_model,
                max_tokens=120,
            )
            print(f"[ok]   chat            -> {text[:80]!r}")
        except SarvamError as exc:
            failures += 1
            print(f"[FAIL] chat            -> {exc.status} {exc.code}: {exc.message}")

        # 3. text to speech
        try:
            audio = await client.speak("నమస్కారం.", language_code="te-IN", speaker=settings.voices["te-IN"], model=settings.tts_model)
            print(f"[ok]   text-to-speech  -> {len(audio)} bytes of {audio[:4]!r}")
        except SarvamError as exc:
            failures += 1
            print(f"[FAIL] text-to-speech  -> {exc.status} {exc.code}: {exc.message}")
    finally:
        await client.aclose()
    print(json.dumps({"failures": failures}))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    import asyncio

    raise SystemExit(asyncio.run(main()))
