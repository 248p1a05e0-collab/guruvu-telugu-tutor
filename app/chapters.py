"""Chapter store: text parsed from a PDF, split into teachable chunks.

No embeddings, no extra service: retrieval is a small TF-IDF style overlap
score. It runs instantly on a laptop and works on Telugu text, where words are
whitespace separated just like English.
"""
from __future__ import annotations

import json
import math
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

# Devanagari and Telugu vowel signs are combining marks, not \w, so the
# scripts are spelled out: without this a Hindi word breaks at its first matra.
_WORD = re.compile(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", re.UNICODE)


def _tokens(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text)]


def chunk_text(text: str, size: int = 1400, overlap: int = 200) -> list[str]:
    """Split a chapter into ~size-character chunks on paragraph boundaries."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text.strip()] if text.strip() else []
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(current) + len(paragraph) + 2 <= size:
            current = f"{current}\n\n{paragraph}".strip()
            continue
        if current:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            current = f"{tail}\n\n{paragraph}".strip()
        else:
            # A single huge paragraph: hard-split it.
            while len(paragraph) > size:
                chunks.append(paragraph[:size])
                paragraph = paragraph[size - overlap :]
            current = paragraph
    if current:
        chunks.append(current)
    return chunks


@dataclass
class Chapter:
    id: str
    title: str
    text: str
    chunks: list[str]
    language: str
    source: str
    pages: int
    created_at: float = field(default_factory=time.time)
    _idf: dict[str, float] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        doc_freq: dict[str, int] = {}
        for chunk in self.chunks:
            for token in set(_tokens(chunk)):
                doc_freq[token] = doc_freq.get(token, 0) + 1
        total = max(len(self.chunks), 1)
        self._idf = {t: math.log(1 + total / (1 + n)) for t, n in doc_freq.items()}

    def search(self, query: str, k: int = 3) -> list[str]:
        terms = _tokens(query)
        if not terms or not self.chunks:
            return self.chunks[:k]
        scored: list[tuple[float, int]] = []
        for index, chunk in enumerate(self.chunks):
            counts: dict[str, int] = {}
            for token in _tokens(chunk):
                counts[token] = counts.get(token, 0) + 1
            score = 0.0
            for term in set(terms):
                if term in counts:
                    weight = self._idf.get(term, 1.0)
                    score += weight * (1 + math.log(counts[term]))
            if score > 0:
                scored.append((score, index))
        scored.sort(reverse=True)
        picked = [self.chunks[i] for _, i in scored[:k]]
        return picked or self.chunks[:k]

    def to_meta(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "source": self.source,
            "language": self.language,
            "pages": self.pages,
            "chunks": len(self.chunks),
            "characters": len(self.text),
            "created_at": self.created_at,
        }


class ChapterStore:
    """Chapters live in memory and on disk, so a restart keeps them."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self._chapters: dict[str, Chapter] = {}
        self._load()

    def _load(self) -> None:
        for path in sorted(self.directory.glob("*.json")):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                chapter = Chapter(
                    id=raw["id"],
                    title=raw["title"],
                    text=raw["text"],
                    chunks=raw["chunks"],
                    language=raw.get("language", "te-IN"),
                    source=raw.get("source", "upload"),
                    pages=raw.get("pages", 0),
                    created_at=raw.get("created_at", time.time()),
                )
                self._chapters[chapter.id] = chapter
            except Exception:
                continue

    def add(self, *, title: str, text: str, language: str, source: str, pages: int) -> Chapter:
        chapter = Chapter(
            id=uuid.uuid4().hex[:10],
            title=title,
            text=text,
            chunks=chunk_text(text),
            language=language,
            source=source,
            pages=pages,
        )
        self._chapters[chapter.id] = chapter
        payload = {
            **chapter.to_meta(),
            "text": chapter.text,
            "chunks": chapter.chunks,
        }
        (self.directory / f"{chapter.id}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        return chapter

    def get(self, chapter_id: str | None) -> Chapter | None:
        if not chapter_id:
            return None
        return self._chapters.get(chapter_id)

    def list(self) -> list[dict]:
        return [c.to_meta() for c in sorted(self._chapters.values(), key=lambda c: c.created_at, reverse=True)]

    def delete(self, chapter_id: str) -> bool:
        if chapter_id not in self._chapters:
            return False
        self._chapters.pop(chapter_id)
        path = self.directory / f"{chapter_id}.json"
        if path.exists():
            path.unlink()
        return True
