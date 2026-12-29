"""Is every document that is in force, or soon will be, really in the index?

Compares the document register (corpus/data) with what is indexed. No search method can find a document that was
never indexed, and the assistant then answers from the old wording without any sign that something is missing.
Looks ahead, so a gap is found before the document takes effect:  python -m larkspur.index --check
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .corpus import DATA, Chunk, load_chunks

LEAD_DAYS = 14


@dataclass(frozen=True)
class Gap:
    doc_id: str
    kind: str                # missing | changed | withdrawn
    effective_from: str
    chunk_ids: tuple[str, ...]


def register() -> list[Chunk]:
    """Every clause the business has issued, including documents that take effect later."""
    return load_chunks() + load_chunks(DATA / "docs_later.jsonl")


def gaps(issued: list[Chunk], indexed: dict[str, str], *, asof: date, lead_days: int = LEAD_DAYS) -> list[Gap]:
    """indexed: chunk_id -> text in the index. Documents that expired or start after the look-ahead are not required."""
    horizon = (asof + timedelta(days=lead_days)).isoformat()
    found: dict[tuple[str, str], list[str]] = {}
    start = {c.doc_id: c.effective_from for c in issued}
    for c in issued:
        if c.effective_from > horizon or (c.effective_to and c.effective_to < asof.isoformat()):
            continue
        if c.chunk_id not in indexed:
            found.setdefault((c.doc_id, "missing"), []).append(c.chunk_id)
        elif indexed[c.chunk_id] != c.text:
            found.setdefault((c.doc_id, "changed"), []).append(c.chunk_id)
    for cid in indexed.keys() - {c.chunk_id for c in issued}:      # still searchable, no longer issued
        found.setdefault((cid.split("#")[0], "withdrawn"), []).append(cid)
    return [Gap(d, k, start.get(d, ""), tuple(sorted(ids))) for (d, k), ids in sorted(found.items())]
