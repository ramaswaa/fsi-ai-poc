"""Vector store with access filtering before ranking. MemoryStore here; PgVectorStore is in pgstore.py."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from .acl import can_read
from .auth import Claims
from .corpus import Chunk
from .embed import Embedder, cosine


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class Store(Protocol):
    def search(self, claims: Claims, query: str, *, k: int, as_of: date) -> list[Hit]: ...

    def siblings(self, claims: Claims, clause_code: str, *, as_of: date) -> list[Chunk]:
        """Every clause with this clause code that the user may read (same access rule as search)."""
        ...


class MemoryStore:
    def __init__(self, embedder: Embedder, chunks: list[Chunk] | None = None):
        self.embedder = embedder
        self._chunks: list[Chunk] = []
        self._vecs: list[list[float]] = []
        self.ranked_ids: list[str] = []   # chunk IDs passed to the ranker on the last search (for tests)
        if chunks:
            self.add(chunks)

    def add(self, chunks: list[Chunk]) -> None:
        self._chunks.extend(chunks)
        self._vecs.extend(self.embedder.embed([c.embed_text for c in chunks]))

    def search(self, claims: Claims, query: str, *, k: int, as_of: date) -> list[Hit]:
        # Filter first: unreadable chunks are never scored, so they cannot leak through ranking or scores.
        idx = [i for i, c in enumerate(self._chunks) if can_read(claims, c, as_of)]
        self.ranked_ids = [self._chunks[i].chunk_id for i in idx]
        if not idx:
            return []
        q = self.embedder.embed([query])[0]
        scored = sorted(((cosine(q, self._vecs[i]), i) for i in idx), reverse=True)[:k]
        return [Hit(self._chunks[i], s) for s, i in scored]

    def siblings(self, claims: Claims, clause_code: str, *, as_of: date) -> list[Chunk]:
        return [c for c in self._chunks if c.clause_code == clause_code and can_read(claims, c, as_of)]
