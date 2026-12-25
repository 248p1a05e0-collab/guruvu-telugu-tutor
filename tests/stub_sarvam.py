"""A local stand-in for api.sarvam.ai, used only to test Guruvu's own plumbing.

It is NOT Sarvam. Point SARVAM_BASE_URL at it to check that Guruvu sends the
right fields and handles the right shapes without spending credits.

    uvicorn tests.stub_sarvam:app --port 9099
    SARVAM_BASE_URL=http://127.0.0.1:9099 uvicorn app.main:app --port 8000
"""
from __future__ import annotations

import base64
import io
import math
import struct
import wave

from fastapi import FastAPI, File, Form, Request, UploadFile

app = FastAPI()

JOBS: dict[str, str] = {}


def wav(seconds: float = 1.2, rate: int = 22050) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(6000 * math.sin(2 * math.pi * 320 * t / rate))) for t in range(int(rate * seconds))
        )
        w.writeframes(frames)
    return buffer.getvalue()


@app.post("/speech-to-text")
async def stt(file: UploadFile = File(...), model: str = Form("saaras:v4"), mode: str = Form("transcribe"), language_code: str = Form("unknown")):
    assert file is not None
    return {
        "request_id": "stub-stt",
        "transcript": "ఫోటోసింథసిస్ అంటే ఏమిటి?",
        "language_code": language_code if language_code != "unknown" else "te-IN",
        "model": model,
        "mode": mode,
    }


@app.post("/v2/chat/completions")
async def chat(request: Request):
    body = await request.json()
    system = body["messages"][0]["content"]
    assert "Guruvu" in system, "system prompt missing"
    return {
        "id": "stub-chat",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": "ఫోటోసింథసిస్ అంటే మొక్కలు సూర్యరశ్మి నుంచి ఆహారం తయారు చేసుకోవడం. ఇప్పుడు చెప్పండి, ఈ ప్రక్రియకు కావాల్సిన వాయువు ఏది?"},
            }
        ],
        "model": body.get("model"),
        "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
    }


@app.post("/text-to-speech")
async def tts(request: Request):
    body = await request.json()
    assert body.get("language_code"), "language_code missing"
    assert body.get("speaker"), "speaker missing"
    return {"request_id": "stub-tts", "audios": [base64.b64encode(wav()).decode()]}


@app.post("/doc-ai/v1/job/parse")
async def parse(file: UploadFile = File(...), language: str = Form("te-IN"), output_format: str = Form("json"), model: str = Form("sarvam-vision-v1")):
    job_id = f"stub-{len(JOBS) + 1}"
    JOBS[job_id] = "running"
    return {"job_id": job_id, "status": "pending", "run_id": "stub-run"}


@app.get("/doc-ai/v1/job/{job_id}/status")
async def status(job_id: str):
    JOBS[job_id] = "completed"
    return {"job_id": job_id, "status": "completed", "usage": {"pages_total": 2, "pages_processed": 2}}


@app.get("/doc-ai/v1/job/{job_id}/results")
async def results(job_id: str):
    return {
        "job_id": job_id,
        "type": "digitise",
        "status": "completed",
        "documents": [
            {
                "filename": "chapter.pdf",
                "language": "te-IN",
                "pages": [
                    {
                        "page_num": 1,
                        "blocks": [
                            {"text": "అధ్యాయం 3: ఫోటోసింథసిస్", "reading_order": 0, "layout_tag": "heading"},
                            {"text": "ఫోటోసింథసిస్ అనేది మొక్కలు సూర్యరశ్మిని ఉపయోగించి ఆహారం తయారు చేసుకునే ప్రక్రియ.", "reading_order": 1, "layout_tag": "paragraph"},
                        ],
                    },
                    {
                        "page_num": 2,
                        "blocks": [
                            {"text": "ఈ ప్రక్రియ క్లోరోఫిల్ అనే ఆకుపచ్చ రంగు పదార్థంలో జరుగుతుంది.", "reading_order": 0, "layout_tag": "paragraph"},
                        ],
                    },
                ],
            }
        ],
    }
