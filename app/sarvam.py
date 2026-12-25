"""Thin async client for the four Sarvam APIs Guruvu uses.

- Saaras v4        POST /speech-to-text          speech in
- Sarvam 105B      POST /v2/chat/completions     the tutor's brain
- Bulbul v4 Flash  POST /text-to-speech          speech out
- Sarvam Vision    POST /doc-ai/v1/job/parse     reads the chapter PDF

Errors are surfaced, never swallowed: a caller can tell "no credits" apart
from "bad request" and show the right thing to the user.
"""
from __future__ import annotations

import asyncio
import base64
import io
import wave
from typing import Any

import httpx


class SarvamError(RuntimeError):
    """A non-200 answer from Sarvam, with the fields needed to explain it."""

    def __init__(self, status: int, code: str, message: str, request_id: str | None = None):
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.request_id = request_id

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "code": self.code,
            "message": self.message,
            "request_id": self.request_id,
        }


class CreditsExhausted(SarvamError):
    """The key is valid but the account has no credits (HTTP 402)."""


def _split_text(text: str, limit: int = 2400) -> list[str]:
    """Split text into pieces Bulbul accepts, preferring sentence boundaries."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return [text] if text else []
    pieces: list[str] = []
    current = ""
    for sentence in text.replace("?", "?|").replace("!", "!|").replace("।", "।|").replace(".", ".|").split("|"):
        sentence = sentence.strip()
        if not sentence:
            continue
        while len(sentence) > limit:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:limit])
            sentence = sentence[limit:]
        if len(current) + len(sentence) + 1 > limit:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def _join_wavs(blobs: list[bytes]) -> bytes:
    """Concatenate WAV files with matching formats into one WAV."""
    if not blobs:
        return b""
    if len(blobs) == 1:
        return blobs[0]
    try:
        frames = []
        params = None
        for blob in blobs:
            with wave.open(io.BytesIO(blob), "rb") as w:
                if params is None:
                    params = w.getparams()
                frames.append(w.readframes(w.getnframes()))
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setparams(params)
            for chunk in frames:
                w.writeframes(chunk)
        return out.getvalue()
    except Exception:
        # If the pieces are not plain WAV, return the first one rather than
        # handing the browser something it cannot play.
        return blobs[0]


class SarvamClient:
    def __init__(self, api_key: str, base_url: str, *, timeout: float = 90.0):
        self.base_url = base_url
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(timeout, connect=15.0),
            headers={"api-subscription-key": api_key},
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _fail(response: httpx.Response) -> None:
        try:
            body = response.json()
        except Exception:
            body = {}
        error = body.get("error") if isinstance(body, dict) else None
        if not isinstance(error, dict):
            error = body if isinstance(body, dict) else {}
        code = str(error.get("code") or body.get("code") or f"http_{response.status_code}")
        message = (
            error.get("message")
            or body.get("message")
            or body.get("detail")
            or (response.text or "")[:300]
            or "request failed"
        )
        request_id = error.get("request_id") or body.get("request_id")
        if response.status_code == 402 or code == "insufficient_quota_error":
            raise CreditsExhausted(402, code, str(message), request_id)
        raise SarvamError(response.status_code, code, str(message), request_id)

    # ------------------------------------------------------------ speech to text
    async def transcribe(
        self,
        audio: bytes,
        *,
        filename: str = "clip.webm",
        content_type: str = "audio/webm",
        language_code: str = "unknown",
        model: str = "saaras:v4",
        mode: str = "transcribe",
    ) -> dict[str, Any]:
        files = {"file": (filename, audio, content_type)}
        data = {"model": model, "mode": mode, "language_code": language_code}
        response = await self._http.post("/speech-to-text", files=files, data=data)
        if response.status_code != 200:
            self._fail(response)
        body = response.json()
        return {
            "transcript": (body.get("transcript") or "").strip(),
            "language_code": body.get("language_code"),
            "request_id": body.get("request_id"),
        }

    # ------------------------------------------------------------- chat / brain
    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str = "sarvam-105b-conversations",
        temperature: float = 0.4,
        max_tokens: int = 700,
    ) -> str:
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        response = await self._http.post("/v2/chat/completions", json=payload)
        if response.status_code != 200:
            self._fail(response)
        body = response.json()
        try:
            return (body["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError):
            raise SarvamError(200, "empty_completion", "the model returned no text")

    # ------------------------------------------------------------ text to speech
    async def speak(
        self,
        text: str,
        *,
        language_code: str,
        speaker: str,
        model: str = "bulbul:v4-flash",
        pace: float = 1.0,
    ) -> bytes:
        audio: list[bytes] = []
        for piece in _split_text(text):
            payload = {
                "text": piece,
                "language_code": language_code,
                "speaker": speaker,
                "model": model,
                "output_audio_codec": "wav",
                "speech_sample_rate": 22050,
                "pace": pace,
            }
            response = await self._http.post("/text-to-speech", json=payload)
            if response.status_code != 200:
                self._fail(response)
            for encoded in response.json().get("audios") or []:
                audio.append(base64.b64decode(encoded))
        return _join_wavs(audio)

    # --------------------------------------------------------------- document AI
    async def parse_pdf(
        self,
        pdf: bytes,
        *,
        filename: str = "chapter.pdf",
        language: str = "te-IN",
        model: str = "sarvam-vision-v1",
        poll_seconds: float = 3.0,
        timeout_seconds: float = 240.0,
    ) -> dict[str, Any]:
        files = {"file": (filename, pdf, "application/pdf")}
        data = {"language": language, "output_format": "json", "model": model}
        response = await self._http.post("/doc-ai/v1/job/parse", files=files, data=data)
        if response.status_code not in (200, 201):
            self._fail(response)
        job_id = response.json().get("job_id")
        if not job_id:
            raise SarvamError(200, "no_job_id", "Document AI did not return a job id")

        waited = 0.0
        status = "pending"
        terminal = {"completed", "partially_completed", "failed", "rejected"}
        while status not in terminal:
            if waited > timeout_seconds:
                raise SarvamError(504, "docai_timeout", f"job {job_id} still {status} after {int(waited)}s")
            await asyncio.sleep(poll_seconds)
            waited += poll_seconds
            poll = await self._http.get(f"/doc-ai/v1/job/{job_id}/status")
            if poll.status_code != 200:
                self._fail(poll)
            status = (poll.json().get("status") or "").lower()

        if status in {"failed", "rejected"}:
            raise SarvamError(422, "docai_failed", f"Document AI job {job_id} ended as {status}")

        results = await self._http.get(f"/doc-ai/v1/job/{job_id}/results")
        if results.status_code != 200:
            self._fail(results)
        body = results.json()
        text = self._blocks_to_text(body)
        return {"job_id": job_id, "status": status, "text": text, "pages": self._page_count(body)}

    @staticmethod
    def _page_count(body: dict[str, Any]) -> int:
        total = 0
        for document in body.get("documents") or []:
            pages = document.get("pages") or []
            total += len(pages) or int(document.get("page_count") or 0)
        return total

    @staticmethod
    def _blocks_to_text(body: dict[str, Any]) -> str:
        """Turn Document AI parse blocks into plain text in reading order."""
        out: list[str] = []
        for document in body.get("documents") or []:
            for page in document.get("pages") or []:
                blocks = page.get("blocks") or []
                ordered = sorted(blocks, key=lambda b: b.get("reading_order", 0))
                page_text = "\n".join((b.get("text") or "").strip() for b in ordered if (b.get("text") or "").strip())
                if page_text:
                    out.append(page_text)
        if out:
            return "\n\n".join(out)
        # Fallback shapes, in case the response nests text differently.
        result = body.get("result") or {}
        if isinstance(result, dict):
            for key in ("text", "markdown", "content"):
                if isinstance(result.get(key), str) and result[key].strip():
                    return result[key]
        return ""
