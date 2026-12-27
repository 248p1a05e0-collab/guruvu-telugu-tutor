"""Small checks that need no network: chunking, retrieval, prompts, WAV joining.

Run:  python tests/test_core.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import mock  # noqa: E402
from app.chapters import Chapter, chunk_text  # noqa: E402
from app.sarvam import _join_wavs, _split_text  # noqa: E402
from app.tutor import build_messages  # noqa: E402

CHAPTER = """
అధ్యాయం 1: జీవశాస్త్రం పరిచయం

జీవశాస్త్రం అనేది జీవులను అధ్యయనం చేసే శాస్త్రం. మొక్కలు, జంతువులు, సూక్ష్మజీవులు అన్నీ దీనిలో ఉంటాయి.

అధ్యాయం 2: కణం నిర్మాణం

కణం అనేది జీవుల ప్రాథమిక నిర్మాణం మరియు కార్యాచరణ ప్రమాణం. కణ త్వచం కణాన్ని రక్షిస్తుంది. కేంద్రకం కణ నియంత్రణ కేంద్రం.

అధ్యాయం 3: ఫోటోసింథసిస్

ఫోటోసింథసిస్ అనేది మొక్కలు సూర్యరశ్మి సహాయంతో ఆహారం తయారు చేసుకునే ప్రక్రియ. ఇది క్లోరోఫిల్ ఉన్న ఆకుపచ్చని భాగాలలో జరుగుతుంది. ఈ ప్రక్రియలో కార్బన్ డయాక్సైడ్ మరియు నీరు ఉపయోగించబడతాయి, ఆక్సిజన్ విడుదల అవుతుంది.

అధ్యాయం 4: శ్వాసక్రియ

శ్వాసక్రియలో గ్లూకోజ్ విచ్ఛిన్నమై శక్తి విడుదల అవుతుంది. ఇది మైటోకాండ్రియాలో జరుగుతుంది.
"""


def test_offline_demo_uses_saved_audio_only_for_the_sample_question() -> None:
    sample = mock.demo_response(mock.DEMO_QUESTION, "te-IN")
    assert sample["answer"] == mock.DEMO_ANSWER
    assert sample["audio"].startswith(b"RIFF")
    assert "No Sarvam API call was made" in sample["notice"]

    other = mock.demo_response("What is a fraction?", "en-IN")
    assert other["audio"] is None
    assert "no Sarvam call was made" in other["notice"]


def test_chunking_keeps_paragraphs() -> None:
    chunks = chunk_text(CHAPTER, size=200, overlap=40)
    assert len(chunks) >= 2, chunks
    assert all(len(c) <= 320 for c in chunks), [len(c) for c in chunks]


def test_retrieval_finds_the_right_paragraph() -> None:
    chapter = Chapter(
        id="t1",
        title="Biology",
        text=CHAPTER,
        chunks=chunk_text(CHAPTER, size=180, overlap=30),
        language="te-IN",
        source="test",
        pages=1,
    )
    top = chapter.search("ఫోటోసింథసిస్ ఏమిటి? క్లోరోఫిల్", k=1)[0]
    assert "ఫోటోసింథసిస్" in top, top
    top2 = chapter.search("కేంద్రకం అంటే ఏమిటి", k=1)[0]
    assert "కేంద్రకం" in top2, top2


def test_prompt_contains_chapter_and_language() -> None:
    messages = build_messages(
        language="te-IN",
        question="ఇది ఏమిటి?",
        history=[],
        chapter_title="Biology",
        chapter_context="ఫోటోసింథసిస్ అనేది ఒక ప్రక్రియ.",
    )
    system = messages[0]["content"]
    assert "Telugu" in system
    assert "Biology" in system
    assert "ఫోటోసింథసిస్" in system
    assert messages[-1]["role"] == "user"


def test_tts_split_respects_limit() -> None:
    text = " ".join(["ఇది ఒక వాక్యం."] * 400)
    pieces = _split_text(text, 2400)
    assert all(len(p) <= 2400 for p in pieces), [len(p) for p in pieces]
    assert "".join(pieces).count("వాక్యం") == 400


def test_wav_join() -> None:
    import io
    import wave

    def wav(seconds: float) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * int(8000 * seconds))
        return buffer.getvalue()

    joined = _join_wavs([wav(0.5), wav(0.5)])
    with wave.open(io.BytesIO(joined), "rb") as w:
        assert abs(w.getnframes() - 8000) < 10, w.getnframes()


def test_quiz_comes_from_the_chapter() -> None:
    from app.quiz import BLANK, build_quiz, grade
    from app.sample_chapter import SAMPLE_TEXT

    chapter = Chapter(
        id="quiz1",
        title="Sample",
        text=SAMPLE_TEXT,
        chunks=chunk_text(SAMPLE_TEXT),
        language="te-IN",
        source="test",
        pages=2,
    )
    questions = build_quiz(chapter, count=4)
    assert len(questions) == 4, questions
    for question in questions:
        assert BLANK in question.prompt
        assert len(question.options) == 4
        assert len(set(question.options)) == 4
        assert question.options[question.answer_index] in question.source
        # putting the answer back must give the chapter sentence exactly
        assert question.prompt.replace(BLANK, question.options[question.answer_index]) == question.source
        assert "answer_index" not in question.public()

    perfect = grade(questions, {q.id: q.answer_index for q in questions})
    assert perfect["score"] == 4 and perfect["verdict"] == "perfect"

    wrong = grade(questions, {q.id: (q.answer_index + 1) % 4 for q in questions})
    assert wrong["score"] == 0 and wrong["verdict"] == "again"

    # same seed, same quiz
    first = build_quiz(chapter, count=4, seed=7)
    second = build_quiz(chapter, count=4, seed=7)
    assert [q.prompt for q in first] == [q.prompt for q in second]


def test_quiz_refuses_a_chapter_with_nothing_to_ask() -> None:
    from app.quiz import build_quiz

    tiny = Chapter(id="tiny", title="Tiny", text="కణం.", chunks=["కణం."], language="te-IN", source="test", pages=1)
    assert build_quiz(tiny, count=4) == []


def test_sample_chapter_and_quiz_over_http() -> None:
    import os
    import tempfile

    from fastapi.testclient import TestClient

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["GURUVU_DATA_DIR"] = tmp
        os.environ["SARVAM_MOCK"] = "1"
        from app.main import app  # noqa: E402  (imported after the env is set)

        with TestClient(app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["ok"] is True

            sample = client.post("/api/chapter/sample")
            assert sample.status_code == 200, sample.text
            chapter_id = sample.json()["chapter"]["id"]

            # loading it twice must not make a second copy
            assert client.post("/api/chapter/sample").json()["created"] is False

            quiz = client.post("/api/quiz", json={"chapter_id": chapter_id, "count": 4})
            assert quiz.status_code == 200, quiz.text
            body = quiz.json()
            assert body["count"] == 4
            for question in body["questions"]:
                assert "_____" in question["prompt"]
                assert len(question["options"]) == 4
                assert "answer_index" not in question

            empty = client.post("/api/quiz/grade", json={"quiz_id": body["quiz_id"], "answers": {}})
            assert empty.status_code == 200
            assert empty.json()["score"] == 0
            assert len(empty.json()["results"]) == 4

            missing = client.post("/api/quiz", json={"chapter_id": "nope", "count": 4})
            assert missing.status_code == 404


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} checks passed")
