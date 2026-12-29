"""Embedders. HashEmbedder is deterministic and offline (tests, CI, local dev); The OpenAI one is in openai_client.py."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

_WORD = re.compile(r"\w+", re.UNICODE)


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashEmbedder:
    """Bag of hashed words and 5-letter prefixes (a crude stemmer). Not semantic; good enough to test wiring."""

    name = "hash-v1"

    def __init__(self, dim: int = 512):
        self.dim = dim

    def _features(self, text: str) -> list[str]:
        feats = []
        for w in _WORD.findall(text.lower()):
            if len(w) < 2:
                continue
            feats.append("w:" + w)
            if len(w) > 5:
                feats.append("p:" + w[:5])
        return feats

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for f in self._features(t):
                h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
                v[h % self.dim] += 1.0 if (h >> 63) == 0 else -1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class EmbeddingCacheMiss(Exception):
    pass


class CachedEmbedder:
    """Disk cache in front of a real embedder: each text is paid for once, and CI replays offline.

    offline=True never calls the inner embedder: a miss raises, so CI fails loudly instead of spending.
    """

    def __init__(self, inner: "Embedder | None", path, *, name: str | None = None, dim: int | None = None,
                 offline: bool = False):
        import json
        from pathlib import Path
        self.inner, self.path, self.offline = inner, Path(path), offline
        self.name = name or inner.name
        self.dim = dim or inner.dim
        self._cache: dict[str, list[float]] = {}
        if self.path.exists():
            self._cache = json.loads(self.path.read_text())
        self.misses = 0

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self.name}\x00{text}".encode()).hexdigest()[:24]

    def embed(self, texts: list[str]) -> list[list[float]]:
        keys = [self._key(t) for t in texts]
        todo = [(k, t) for k, t in zip(keys, texts) if k not in self._cache]
        todo = list(dict(todo).items())
        if todo:
            if self.offline or self.inner is None:
                raise EmbeddingCacheMiss(f"{len(todo)} texts not in {self.path.name}")
            vecs = self.inner.embed([t for _, t in todo])
            for (k, _), v in zip(todo, vecs):
                self._cache[k] = [round(x, 6) for x in v]
            self.misses += len(todo)
            self.save()
        return [self._cache[k] for k in keys]

    def save(self) -> None:
        import json
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._cache, sort_keys=True))
