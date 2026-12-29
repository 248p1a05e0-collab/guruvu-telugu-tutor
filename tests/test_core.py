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
        assert question.source.rstrip().endswith((".", "?", "!", "।")), question.source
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
        from app import main as app_main  # noqa: E402  (imported after the env is set)

        app_main.settings.mock = True
        app_main.client = None
        app_main.store.directory.mkdir(parents=True, exist_ok=True)

        with TestClient(app_main.app) as client:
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


def test_access_tokens_expire_and_cannot_be_forged() -> None:
    from app.guard import mint_token, token_ok

    secret = "test-key"
    token = mint_token(secret, ttl_seconds=600, now=1000)
    assert token_ok(secret, token, now=1100) is True
    assert token_ok(secret, token, now=1700) is False
    assert token_ok("other-key", token, now=1100) is False
    assert token_ok(secret, token[:-1] + ("0" if token[-1] != "0" else "1"), now=1100) is False
    assert token_ok(secret, "nonsense", now=1100) is False
    assert token_ok("", token, now=1100) is False


def test_guard_fails_closed_and_caps_hard() -> None:
    from app.guard import SpendGuard

    closed = SpendGuard(secret="", ip_hourly=5, daily=10)
    decision = closed.authorised("anything")
    assert decision.allowed is False and decision.status == 503

    guard = SpendGuard(secret="k", ip_hourly=2, daily=3)
    assert guard.authorised(None).status == 401
    assert guard.authorised("wrong").status == 401
    assert guard.authorised("k").allowed is True

    assert guard.take("1.1.1.1").allowed is True
    assert guard.take("1.1.1.1").allowed is True
    third = guard.take("1.1.1.1")
    assert third.allowed is False and third.code == "ip_cap_reached"
    assert guard.take("2.2.2.2").allowed is True
    fourth = guard.take("3.3.3.3")
    assert fourth.allowed is False and fourth.code == "daily_cap_reached"


def test_live_routes_refuse_without_the_key_and_after_the_cap() -> None:
    import os
    import tempfile

    from fastapi.testclient import TestClient

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["GURUVU_DATA_DIR"] = tmp
        from app import main as app_main  # noqa: E402

        class FakeClient:
            async def chat(self, messages, **kwargs):
                return "ఇది ఒక జవాబు."

            async def speak(self, text, **kwargs):
                return b"RIFF0000WAVE"

        app_main.store.directory.mkdir(parents=True, exist_ok=True)
        app_main.client = FakeClient()   # pretend the key is on
        app_main.settings.mock = False
        app_main.guard.secret = "demo-key"
        app_main.guard.ip_hourly = 2
        app_main.guard.daily = 50
        app_main.guard._hits.clear()
        app_main.guard._day_count = 0

        with TestClient(app_main.app) as http:
            missing = http.post("/api/ask-text", json={"question": "కణం అంటే ఏమిటి?"})
            assert missing.status_code == 401, missing.text
            assert missing.json()["error"] == "access_key_required"

            wrong = http.post("/api/ask-text", json={"question": "కణం?"}, headers={"X-Guruvu-Key": "nope"})
            assert wrong.status_code == 401
            assert wrong.json()["error"] == "access_key_invalid"

            first = http.post(
                "/api/ask-text", json={"question": "కణం అంటే ఏమిటి?"}, headers={"X-Guruvu-Key": "demo-key"}
            )
            assert first.status_code == 200, first.text
            assert first.json()["answer"] == "ఇది ఒక జవాబు."
            assert first.json()["mock"] is False

            second = http.post(
                "/api/ask-text", json={"question": "మళ్లీ?"}, headers={"X-Guruvu-Key": "demo-key"}
            )
            assert second.status_code == 200, second.text

            capped = http.post(
                "/api/ask-text", json={"question": "మళ్లీ?"}, headers={"X-Guruvu-Key": "demo-key"}
            )
            assert capped.status_code == 429, capped.text
            assert capped.json()["error"] == "ip_cap_reached"

            # keyless demo: no key, no model, still answers everyone
            app_main.client = None
            demo = http.post("/api/ask-text", json={"question": "డెమో?"})
            assert demo.status_code == 200, demo.text
            assert demo.json()["mock"] is True


def test_review_quiz_drills_the_sentences_you_missed() -> None:
    from app.quiz import BLANK, build_quiz, build_review_quiz
    from app.sample_chapter import SAMPLE_TEXT

    chapter = Chapter(
        id="rev1",
        title="Sample",
        text=SAMPLE_TEXT,
        chunks=chunk_text(SAMPLE_TEXT),
        language="te-IN",
        source="test",
        pages=2,
    )
    questions = build_quiz(chapter, count=4, seed=5)
    misses = [{"source": q.source, "answer": q.options[q.answer_index]} for q in questions[:2]]
    review = build_review_quiz(chapter, misses, seed=5)

    assert len(review) == 2, review
    assert [q.source for q in review] == [q.source for q in questions[:2]]
    for old, new in zip(questions[:2], review):
        assert BLANK in new.prompt
        assert len(new.options) == 4
        assert new.prompt.replace(BLANK, new.options[new.answer_index]) == new.source
    # at least one retry asks about a different word than the one that was missed
    assert any(
        new.options[new.answer_index] != old.options[old.answer_index]
        for old, new in zip(questions[:2], review)
    )
    assert build_review_quiz(chapter, []) == []


def test_review_route_over_http() -> None:
    import os
    import tempfile

    from fastapi.testclient import TestClient

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["GURUVU_DATA_DIR"] = tmp
        from app import main as app_main  # noqa: E402

        app_main.settings.mock = True
        app_main.client = None
        app_main.store.directory.mkdir(parents=True, exist_ok=True)

        with TestClient(app_main.app) as http:
            chapter_id = http.post("/api/chapter/sample").json()["chapter"]["id"]
            quiz = http.post("/api/quiz", json={"chapter_id": chapter_id, "count": 4}).json()

            # nothing answered: everything is a miss, so every sentence comes back
            graded = http.post("/api/quiz/grade", json={"quiz_id": quiz["quiz_id"], "answers": {}}).json()
            assert graded["score"] == 0
            review = http.post("/api/quiz/review", json={"quiz_id": quiz["quiz_id"]})
            assert review.status_code == 200, review.text
            body = review.json()
            assert body["reviewed"] == 4
            assert body["count"] == 4
            sources = {row["source"] for row in graded["results"]}
            assert len(sources) == 4

            # now answer everything right: the review is a fresh set, not a drill
            right = {row["id"]: row["correct_index"] for row in graded["results"]}
            perfect = http.post(
                "/api/quiz/grade", json={"quiz_id": body["quiz_id"], "answers": {}}
            ).json()
            assert perfect["total"] == 4
            # grade the fresh set correctly, then ask for a review again
            correct_answers = {row["id"]: row["correct_index"] for row in perfect["results"]}
            scored = http.post(
                "/api/quiz/grade", json={"quiz_id": body["quiz_id"], "answers": correct_answers}
            ).json()
            assert scored["score"] == 4
            again = http.post("/api/quiz/review", json={"quiz_id": body["quiz_id"]}).json()
            assert again["reviewed"] == 0
            assert again["count"] == 4

            missing = http.post("/api/quiz/review", json={"quiz_id": "nope"})
            assert missing.status_code == 404


def test_sample_chapter_in_every_lesson_language() -> None:
    import os
    import tempfile

    from fastapi.testclient import TestClient

    from app.sample_chapter import SAMPLES

    assert set(SAMPLES) == {"te-IN", "hi-IN", "en-IN"}

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["GURUVU_DATA_DIR"] = tmp
        from app import main as app_main  # noqa: E402

        app_main.settings.mock = True
        app_main.client = None
        app_main.store.directory.mkdir(parents=True, exist_ok=True)

        with TestClient(app_main.app) as http:
            for language, script_range in (("te-IN", (0x0C00, 0x0C7F)), ("hi-IN", (0x0900, 0x097F))):
                first = http.post(f"/api/chapter/sample?language={language}").json()
                assert first["chapter"]["language"] == language
                again = http.post(f"/api/chapter/sample?language={language}").json()
                assert again["created"] is False
                assert again["chapter"]["id"] == first["chapter"]["id"]

                quiz = http.post(
                    "/api/quiz", json={"chapter_id": first["chapter"]["id"], "count": 4}
                ).json()
                assert quiz["count"] >= 3
                for question in quiz["questions"]:
                    low, high = script_range
                    assert any(low <= ord(ch) <= high for ch in question["prompt"]), question["prompt"]

            english = http.post("/api/chapter/sample?language=en-IN").json()
            assert english["chapter"]["language"] == "en-IN"
            quiz = http.post("/api/quiz", json={"chapter_id": english["chapter"]["id"], "count": 4}).json()
            assert quiz["count"] >= 3
            for question in quiz["questions"]:
                assert all(ord(ch) < 0x0900 for ch in question["prompt"]), question["prompt"]

            # an unknown language falls back to Telugu rather than failing
            fallback = http.post("/api/chapter/sample?language=fr-FR").json()
            assert fallback["chapter"]["language"] == "te-IN"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} checks passed")
