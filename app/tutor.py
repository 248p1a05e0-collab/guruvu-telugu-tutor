"""Prompts and session memory for the Guruvu tutor."""
from __future__ import annotations

from dataclasses import dataclass, field

LANGUAGE_NAMES = {
    "te-IN": "Telugu",
    "hi-IN": "Hindi",
    "en-IN": "English",
}

_BASE = """You are Guruvu (గురువు), a patient voice tutor for Indian students.
You are talking out loud, so your answer is spoken by a text to speech engine:
- Write only the words to be spoken. No markdown, no bullet points, no emoji, no headings.
- Keep it short: three to six sentences. One idea at a time.
- Speak slowly and simply, the way a good teacher explains to a beginner.
- Use a small everyday example when it helps.
- End with one short question that checks whether the student understood.
- If the student writes in English but the lesson language is {language}, answer in {language} and keep technical terms in English.
"""

_CHAPTER = """
The student uploaded a chapter. Teach only from the chapter text below.
If the answer is not in the chapter, say plainly that this chapter does not cover it, then give the closest thing the chapter does say. Never invent page content.
Quote a short line from the chapter when it makes the point clearer.

CHAPTER: {title}
---
{context}
---
"""

_NO_CHAPTER = """
No chapter is loaded. Teach from your own knowledge, and say so if you are unsure.
"""


@dataclass
class Session:
    id: str
    language: str = "te-IN"
    chapter_id: str | None = None
    history: list[dict[str, str]] = field(default_factory=list)

    def remember(self, question: str, answer: str, limit: int = 8) -> None:
        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})
        self.history = self.history[-limit:]

    def reset(self) -> None:
        self.history.clear()


def build_messages(
    *,
    language: str,
    question: str,
    history: list[dict[str, str]],
    chapter_title: str | None = None,
    chapter_context: str | None = None,
) -> list[dict[str, str]]:
    language_name = LANGUAGE_NAMES.get(language, "Telugu")
    system = _BASE.format(language=language_name)
    if chapter_context:
        system += _CHAPTER.format(title=chapter_title or "chapter", context=chapter_context)
    else:
        system += _NO_CHAPTER
    messages: list[dict[str, str]] = [{"role": "system", "content": system.strip()}]
    messages.extend(history[-8:])
    messages.append({"role": "user", "content": question.strip()})
    return messages
