"""Guruvu - a Telugu-first voice tutor on Sarvam AI.

Run it:  uvicorn app.main:app --reload --port 8000
Open it: http://127.0.0.1:8000
"""
from __future__ import annotations

import base64
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import mock
from .chapters import ChapterStore
from .config import ROOT, settings
from .guard import SpendGuard
from .quiz import build_quiz, build_review_quiz, grade as grade_quiz
from .sample_chapter import SAMPLE_PAGES, SAMPLE_SOURCE, sample_for, sample_source
from .sarvam import CreditsExhausted, SarvamClient, SarvamError
from .tutor import LANGUAGE_NAMES, Session, build_messages

STATIC = ROOT / "static"

store = ChapterStore(settings.data_dir)
sessions: dict[str, Session] = {}
quizzes: dict[str, dict] = {}
client: SarvamClient | None = None
guard = SpendGuard(
    secret=settings.access_key,
    ip_hourly=settings.ip_hourly_cap,
    daily=settings.daily_cap,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client
    if settings.api_key and not settings.mock:
        client = SarvamClient(settings.api_key, settings.base_url)
    yield
    if client is not None:
        await client.aclose()


app = FastAPI(title="Guruvu", description="Telugu-first voice tutor on Sarvam AI", lifespan=lifespan)


def get_session(session_id: str | None, language: str) -> Session:
    sid = session_id or uuid.uuid4().hex[:12]
    session = sessions.get(sid)
    if session is None:
        session = Session(id=sid, language=language)
        sessions[sid] = session
    if language in LANGUAGE_NAMES:
        session.language = language
    return session


def _error_response(exc: SarvamError) -> JSONResponse:
    if isinstance(exc, CreditsExhausted):
        return JSONResponse(
            status_code=402,
            content={
                "error": "no_credits",
                "message": "The Sarvam key is valid but the account has no credits. Add credits on indus.sarvam.ai, then try again.",
                "sarvam": exc.to_dict(),
            },
        )
    return JSONResponse(status_code=502, content={"error": "sarvam_error", "sarvam": exc.to_dict()})


async def answer_question(
    *,
    session: Session,
    question: str,
    chapter_id: str | None,
    speak: bool,
) -> dict:
    """One tutor turn: chapter context -> Sarvam 105B -> Bulbul speech."""
    timings: dict[str, float] = {}
    chapter = store.get(chapter_id)
    context = None
    if chapter is not None:
        context = "\n\n".join(chapter.search(question))

    messages = build_messages(
        language=session.language,
        question=question,
        history=session.history,
        chapter_title=chapter.title if chapter else None,
        chapter_context=context,
    )

    started = time.perf_counter()
    text = await client.chat(messages, model=settings.llm_model)
    timings["llm_ms"] = round((time.perf_counter() - started) * 1000)

    audio_b64 = None
    if speak and text:
        started = time.perf_counter()
        speaker = settings.voices.get(session.language, settings.voices["te-IN"])
        wav = await client.speak(text, language_code=session.language, speaker=speaker, model=settings.tts_model)
        timings["tts_ms"] = round((time.perf_counter() - started) * 1000)
        audio_b64 = base64.b64encode(wav).decode("ascii")

    session.remember(question, text)
    return {
        "session_id": session.id,
        "language": session.language,
        "answer": text,
        "audio": audio_b64,
        "audio_mime": "audio/wav",
        "chapter": chapter.to_meta() if chapter else None,
        "timings": timings,
        "mock": False,
    }


def _live() -> bool:
    """True only when a request would really reach Sarvam and spend credits."""
    return not settings.mock and client is not None


def _client_ip(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _spend_guard(request: Request) -> JSONResponse | None:
    """Refuse a paid call that the access key or a cap does not allow.

    Returns an error response when the call must not happen, otherwise None.
    In mock mode nothing is spent, so the keyless demo stays open to everyone.
    """
    if not _live():
        return None
    supplied = request.headers.get("x-guruvu-key") or request.query_params.get("key")
    decision = guard.authorised(supplied)
    if not decision.allowed:
        return JSONResponse(
            status_code=decision.status,
            content={"error": decision.code, "message": decision.message},
        )
    decision = guard.take(_client_ip(request))
    if not decision.allowed:
        return JSONResponse(
            status_code=decision.status,
            content={"error": decision.code, "message": decision.message},
            headers={"Retry-After": "900"},
        )
    return None


@app.post("/api/ask")
async def ask(
    request: Request,
    audio: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    language: str = Form(default="te-IN"),
    session_id: str | None = Form(default=None),
    chapter_id: str | None = Form(default=None),
    speak: bool = Form(default=True),
):
    """Voice in, voice out. Audio is optional so the same route serves typing."""
    blocked = _spend_guard(request)
    if blocked is not None:
        return blocked
    session = get_session(session_id, language)
    timings: dict[str, float] = {}
    started = time.perf_counter()
    question = (text or "").strip()

    if settings.mock or client is None:
        transcript = question or mock.mock_transcript(session.language)
        chapter = store.get(chapter_id)
        demo = mock.demo_response(transcript, session.language, chapter.title if chapter else None)
        return {
            "session_id": session.id,
            "language": session.language,
            "transcript": transcript,
            "answer": demo["answer"],
            "audio": base64.b64encode(demo["audio"]).decode("ascii") if speak and demo["audio"] else None,
            "audio_mime": "audio/wav",
            "chapter": chapter.to_meta() if chapter else None,
            "timings": {"total_ms": round((time.perf_counter() - started) * 1000)},
            "mock": True,
            "notice": demo["notice"],
        }

    if audio is not None and audio.filename:
        blob = await audio.read()
        if blob:
            try:
                stt = await client.transcribe(
                    blob,
                    filename=audio.filename or "clip.webm",
                    content_type=audio.content_type or "audio/webm",
                    language_code=session.language,
                    model=settings.stt_model,
                )
            except SarvamError as exc:
                return _error_response(exc)
            timings["stt_ms"] = round((time.perf_counter() - started) * 1000)
            question = (stt["transcript"] or "").strip() or question
            if stt.get("language_code") in LANGUAGE_NAMES:
                session.language = stt["language_code"]

    if not question:
        raise HTTPException(status_code=422, detail="No speech recognised. Try again a little closer to the mic.")

    try:
        result = await answer_question(session=session, question=question, chapter_id=chapter_id, speak=speak)
    except SarvamError as exc:
        return _error_response(exc)

    result["transcript"] = question
    result["timings"] = {**timings, **result["timings"]}
    result["timings"]["total_ms"] = round((time.perf_counter() - started) * 1000)
    return result


class TextAsk(BaseModel):
    question: str
    language: str = "te-IN"
    session_id: str | None = None
    chapter_id: str | None = None
    speak: bool = True


@app.post("/api/ask-text")
async def ask_text(body: TextAsk, request: Request):
    blocked = _spend_guard(request)
    if blocked is not None:
        return blocked
    session = get_session(body.session_id, body.language)
    if settings.mock or client is None:
        chapter = store.get(body.chapter_id)
        demo = mock.demo_response(body.question, session.language, chapter.title if chapter else None)
        return {
            "session_id": session.id,
            "language": session.language,
            "transcript": body.question,
            "answer": demo["answer"],
            "audio": base64.b64encode(demo["audio"]).decode("ascii") if body.speak and demo["audio"] else None,
            "audio_mime": "audio/wav",
            "chapter": chapter.to_meta() if chapter else None,
            "timings": {},
            "mock": True,
            "notice": demo["notice"],
        }
    try:
        result = await answer_question(
            session=session, question=body.question, chapter_id=body.chapter_id, speak=body.speak
        )
    except SarvamError as exc:
        return _error_response(exc)
    result["transcript"] = body.question
    return result


@app.post("/api/chapter")
async def upload_chapter(
    request: Request,
    file: UploadFile = File(...),
    language: str = Form(default="te-IN"),
    title: str | None = Form(default=None),
):
    """Parse a chapter PDF with Sarvam Vision and store it for teaching."""
    blocked = _spend_guard(request)
    if blocked is not None:
        return blocked
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Upload a PDF chapter.")
    blob = await file.read()
    if not blob:
        raise HTTPException(status_code=422, detail="The file is empty.")
    if len(blob) > 40 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Keep the PDF under 40 MB (20 pages per job).")

    if settings.mock or client is None:
        raise HTTPException(
            status_code=503,
            detail="Demo mode cannot parse a PDF. Add Sarvam credits and restart to use Document AI.",
        )

    try:
        parsed = await client.parse_pdf(blob, filename=file.filename, language=language, model=settings.docai_model)
    except SarvamError as exc:
        return _error_response(exc)

    if not parsed["text"].strip():
        raise HTTPException(status_code=422, detail="Document AI read the PDF but found no text.")

    chapter = store.add(
        title=(title or Path(file.filename).stem).strip(),
        text=parsed["text"],
        language=language,
        source=file.filename,
        pages=parsed["pages"],
    )
    return {"chapter": chapter.to_meta(), "job_id": parsed["job_id"]}


@app.get("/api/chapters")
async def list_chapters():
    return {"chapters": store.list()}


class QuizRequest(BaseModel):
    chapter_id: str
    count: int = 4
    seed: int | None = None


class QuizAnswers(BaseModel):
    quiz_id: str
    answers: dict[str, int] = {}


@app.post("/api/chapter/sample")
async def load_sample_chapter(language: str = "te-IN"):
    """Load the built in chapter for this language, so the tutor works with no PDF and no key."""
    if language not in LANGUAGE_NAMES:
        language = "te-IN"
    source = sample_source(language)
    for meta in store.list():
        if meta.get("source") == source:
            return {"chapter": meta, "created": False}
    sample = sample_for(language)
    chapter = store.add(
        title=sample["title"],
        text=sample["text"],
        language=language,
        source=source,
        pages=SAMPLE_PAGES,
    )
    return {"chapter": chapter.to_meta(), "created": True}


@app.post("/api/quiz")
async def make_quiz(body: QuizRequest):
    """Build a quiz from a chapter. No model call, so it costs no credits."""
    chapter = store.get(body.chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail="Load a chapter first, then start the quiz.")
    count = max(1, min(int(body.count or 4), 6))
    questions = build_quiz(chapter, count=count, seed=body.seed)
    if not questions:
        raise HTTPException(
            status_code=422,
            detail="This chapter is too short to build a quiz. Upload a longer chapter.",
        )
    quiz_id = uuid.uuid4().hex[:12]
    quizzes[quiz_id] = {"chapter": chapter.to_meta(), "chapter_obj": chapter, "questions": questions, "answers": {}}
    if len(quizzes) > 200:
        for stale in list(quizzes)[:-200]:
            quizzes.pop(stale, None)
    return {
        "quiz_id": quiz_id,
        "chapter": chapter.to_meta(),
        "count": len(questions),
        "questions": [q.public() for q in questions],
    }


@app.post("/api/quiz/grade")
async def check_quiz(body: QuizAnswers):
    """Score the answers and quote the chapter line each one came from."""
    entry = quizzes.get(body.quiz_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="That quiz has expired. Start a new one.")
    result = grade_quiz(entry["questions"], body.answers)
    entry["answers"] = dict(body.answers)
    result["chapter"] = entry["chapter"]
    return result


class QuizReview(BaseModel):
    quiz_id: str
    seed: int | None = None


@app.post("/api/quiz/review")
async def review_quiz(body: QuizReview):
    """Drill exactly the sentences this student got wrong.

    The retry blanks a different word in the same sentence, so the student meets
    the idea again instead of memorising one blank. Nothing missed means a fresh
    set from the same chapter.
    """
    entry = quizzes.get(body.quiz_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="That quiz has expired. Start a new one.")
    chapter = entry.get("chapter_obj")
    if chapter is None:
        raise HTTPException(status_code=409, detail="That quiz can no longer be reviewed. Start a new one.")

    answers = entry.get("answers") or {}
    misses = [
        {"source": q.source, "answer": q.options[q.answer_index]}
        for q in entry["questions"]
        if answers.get(q.id) != q.answer_index
    ]
    questions = build_review_quiz(chapter, misses, seed=body.seed)
    if not questions:
        questions = build_quiz(chapter, count=4, seed=body.seed)

    quiz_id = uuid.uuid4().hex[:12]
    quizzes[quiz_id] = {
        "chapter": entry["chapter"],
        "chapter_obj": chapter,
        "questions": questions,
        "answers": {},
    }
    if len(quizzes) > 200:
        for stale in list(quizzes)[:-200]:
            quizzes.pop(stale, None)
    return {
        "quiz_id": quiz_id,
        "chapter": entry["chapter"],
        "count": len(questions),
        "reviewed": len(misses),
        "questions": [q.public() for q in questions],
    }


@app.delete("/api/chapter/{chapter_id}")
async def delete_chapter(chapter_id: str, request: Request):
    blocked = _spend_guard(request)
    if blocked is not None:
        return blocked
    if not store.delete(chapter_id):
        raise HTTPException(status_code=404, detail="No such chapter")
    return {"deleted": chapter_id}


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "mock": settings.mock or client is None,
        "key_present": bool(settings.api_key),
        "models": {
            "speech_to_text": settings.stt_model,
            "chat": settings.llm_model,
            "text_to_speech": settings.tts_model,
            "document_ai": settings.docai_model,
        },
        "voices": settings.voices,
        "chapters": len(store.list()),
        "guard": {**guard.snapshot(), "live": _live()},
        "features": ["voice_tutor", "chapter_grounding", "check_yourself_quiz", "sample_chapter"],
    }


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
