"""Check yourself: quiz questions built straight from the chapter text.

No model call and no credits: a question is one sentence of the chapter with a
key term blanked out, and the three wrong options are other key terms from the
same chapter. A quiz therefore can never ask about something the chapter does
not say, and it costs nothing to run, which matters on a free Sarvam key.

Telugu and Hindi are whitespace separated, so the same code builds a quiz for
Telugu, Hindi and English chapters without any language specific rules.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

from .chapters import Chapter, _tokens

BLANK = "_____"

# Words that carry no meaning alone, so they make poor blanks.
STOPWORDS = {
    "అనేది", "అంటే", "ఇది", "ఈ", "ఆ", "ఒక", "మరియు", "లో", "నుండి", "కు", "కి",
    "గా", "గల", "అని", "తో", "కూడా", "లేదా", "అవి", "వాటిని", "ఉన్న", "ఉంటాయి",
    "జరుగుతుంది", "చేసే", "అనే", "ఇవి", "మనం", "దీనిలో", "వివిధ", "కాబట్టి",
    "అన్నీ", "ప్రతి", "ఉంటుంది", "అవుతుంది", "వాటిని", "కలిగి", "మీరు",
    "the", "and", "that", "this", "with", "from", "into", "which", "have", "has",
    "for", "are", "was", "were", "its", "their", "when", "what", "how",
    "का", "की", "के", "है", "हैं", "और", "में", "से", "को", "यह", "वह", "एक",
}

_SENTENCE = re.compile(r"(?<=[.?!।])\s+")
_WORD = re.compile(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", re.UNICODE)

# Telugu and Hindi verbs and case endings: a blank there reads like a grammar
# exercise instead of a question about the chapter, so they are not used.
_BAD_ENDINGS = (
    "ుతుంది", "ుతాయి", "ుతారు", "బడతాయి", "బడుతుంది", "బడింది", "ుంది", "ాయి",
    "ింది", "ారు", "లో", "లోని", "కి", "కు", "ను", "ని", "పై", "తో", "గా", "కై", "మై", "వల్లే", "ుకునే", "ామే", "ుతూ",
    "है", "हैं", "ता", "ती", "ते", "ने", "को", "में", "से",
)


def _is_clean_term(term: str) -> bool:
    """True for a word that reads well as a blank: a real term, not a verb or case form."""
    if len(term) < 3 or term in STOPWORDS:
        return False
    return not term.endswith(_BAD_ENDINGS)


def sentences(text: str) -> list[str]:
    """Split a chapter into sentences, keeping the punctuation and never
    gluing a heading onto the sentence under it."""
    out: list[str] = []
    for line in text.splitlines():
        line = " ".join(line.split())
        if not line:
            continue
        out.extend(part.strip() for part in _SENTENCE.split(line) if part.strip())
    return out


def _term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(
        rf"(?<![\w\u0900-\u097F\u0C00-\u0C7F]){re.escape(term)}(?![\w\u0900-\u097F\u0C00-\u0C7F])"
    )


def blank_out(sentence: str, term: str) -> str:
    """Replace the first whole-word occurrence of term with a blank."""
    return _term_pattern(term).sub(BLANK, sentence, count=1)


@dataclass
class Question:
    id: str
    prompt: str
    options: list[str]
    answer_index: int
    source: str

    def public(self) -> dict:
        """What the browser gets: the prompt and options, never the answer."""
        return {"id": self.id, "prompt": self.prompt, "options": list(self.options)}


def _distractors(term: str, vocabulary: list[str], rng: random.Random, k: int = 3, avoid: set[str] | None = None) -> list[str]:
    avoid = avoid or set()
    usable = [t for t in vocabulary if t != term and t not in avoid]
    close = [t for t in usable if abs(len(t) - len(term)) <= max(4, len(term) // 2)]
    pool = close if len(close) >= k else usable
    rng.shuffle(pool)
    picked: list[str] = []
    for candidate in pool:
        if candidate not in picked:
            picked.append(candidate)
        if len(picked) == k:
            break
    return picked


def _term_counts(lines: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for line in lines:
        for token in set(_tokens(line)):
            counts[token] = counts.get(token, 0) + 1
    return counts


def _pick_term(line: str, counts: dict[str, int], avoid: set[str] | None = None) -> str | None:
    """The best word to blank in a sentence: a clean term this chapter uses once."""
    avoid = avoid or set()
    terms = [t for t in _tokens(line) if _is_clean_term(t)]
    rare = [t for t in terms if counts.get(t, 0) == 1]
    pool = rare or terms
    preferred = [t for t in pool if t not in avoid] or pool
    if not preferred:
        return None
    return max(preferred, key=lambda t: (len(t), t))


def build_quiz(chapter: Chapter, count: int = 4, seed: int | None = None) -> list[Question]:
    """Build up to `count` multiple choice questions from one chapter."""
    lines = sentences(chapter.text)
    if not lines:
        return []

    counts = _term_counts(lines)

    vocabulary = sorted(t for t in counts if _is_clean_term(t))
    if len(vocabulary) < 4:
        return []

    candidates: list[tuple[int, str, str]] = []
    for line in lines:
        if not (40 <= len(line) <= 260):
            continue
        # A heading is not a sentence: it has no verb and no full stop, so a
        # blank in it makes no sense as a question.
        if not line.rstrip().endswith((".", "?", "!", "।")):
            continue
        # A good blank is a term this chapter uses once, so it names one idea.
        term = _pick_term(line, counts)
        if term is None:
            continue
        candidates.append((len(line) + 4 * len(term), line, term))

    if not candidates:
        return []

    rng = random.Random(seed if seed is not None else sum(ord(c) for c in chapter.id))
    strongest = sorted(candidates, key=lambda c: -c[0])[: max(count * 4, count)]
    rng.shuffle(strongest)

    chosen: list[tuple[int, str, str]] = []
    used_lines: set[str] = set()
    for candidate in strongest + candidates:
        if candidate[1] in used_lines:
            continue
        chosen.append(candidate)
        used_lines.add(candidate[1])
        if len(chosen) == count:
            break

    questions: list[Question] = []
    for index, (_, line, term) in enumerate(chosen, start=1):
        # never offer a word the sentence itself already shows
        options = _distractors(term, vocabulary, rng, avoid=set(_tokens(line))) + [term]
        rng.shuffle(options)
        questions.append(
            Question(
                id=f"q{index}",
                prompt=blank_out(line, term),
                options=options,
                answer_index=options.index(term),
                source=line,
            )
        )
    return questions


def build_review_quiz(chapter: Chapter, misses: list[dict], seed: int | None = None) -> list[Question]:
    """Questions for the sentences a student just got wrong.

    `misses` carries the sentences and the answer they missed, so the retry
    blanks a different word in the same sentence: the student meets the idea
    again instead of memorising one blank.
    """
    if not misses:
        return []
    lines = sentences(chapter.text)
    counts = _term_counts(lines)
    vocabulary = sorted(t for t in counts if _is_clean_term(t))
    if len(vocabulary) < 4:
        return []

    rng = random.Random(seed if seed is not None else sum(ord(c) for c in chapter.id) + len(misses))
    questions: list[Question] = []
    for index, miss in enumerate(misses, start=1):
        line = (miss.get("source") or "").strip()
        if not line:
            continue
        term = _pick_term(line, counts, avoid={miss.get("answer") or ""})
        if term is None:
            continue
        options = _distractors(term, vocabulary, rng, avoid=set(_tokens(line))) + [term]
        rng.shuffle(options)
        questions.append(
            Question(
                id=f"q{index}",
                prompt=blank_out(line, term),
                options=options,
                answer_index=options.index(term),
                source=line,
            )
        )
    return questions


def grade(questions: list[Question], answers: dict[str, int]) -> dict:
    """Score the answers and say what the chapter actually said."""
    results = []
    score = 0
    for question in questions:
        chosen = answers.get(question.id)
        correct = chosen == question.answer_index
        score += 1 if correct else 0
        results.append(
            {
                "id": question.id,
                "prompt": question.prompt,
                "correct": correct,
                "chosen": chosen,
                "correct_index": question.answer_index,
                "answer": question.options[question.answer_index],
                "source": question.source,
            }
        )
    total = len(questions)
    if total and score == total:
        verdict = "perfect"
    elif total and score * 2 >= total:
        verdict = "good"
    else:
        verdict = "again"
    return {"score": score, "total": total, "verdict": verdict, "results": results}
