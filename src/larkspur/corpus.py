"""Load the corpus and cut it into chunks. One chunk per clause: clauses are the unit handlers cite.
A clause that is a table becomes one chunk per row."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "corpus" / "data"


@dataclass(frozen=True)
class Chunk:
    chunk_id: str            # "<doc_id>#<clause_id>"
    doc_id: str
    clause_id: str
    clause_code: str
    title: str
    heading: str
    text: str
    country: str
    language: str
    doc_type: str
    product: str
    teams: tuple[str, ...]
    classification: str
    effective_from: str
    effective_to: str | None
    supersedes: str | None
    amends: str | None = None
    extra: dict = field(default_factory=dict, compare=False, hash=False)

    @property
    def body(self) -> str:
        return f"{self.heading}\n{self.text}"

    @property
    def embed_text(self) -> str:
        """What gets embedded: the document title travels with every clause (pilot 2026-12-21: a claim
        reference that lived only in the title made the clause unfindable)."""
        return f"{self.title}\n{self.heading}\n{self.text}"


def load_docs(path: Path | None = None) -> list[dict]:
    path = path or DATA / "docs.jsonl"
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def table_rows(text: str) -> list[str] | None:
    """A clause that is a "a | b | c" table -> one text per row, each carrying the column names. Else None."""
    lines = [[x.strip() for x in l.split("|")] for l in text.strip().split("\n")]
    if len(lines) < 2 or len(lines[0]) < 2 or any(len(l) != len(lines[0]) for l in lines):
        return None
    return ["; ".join(f"{h}: {v}" for h, v in zip(lines[0], row)) for row in lines[1:]]


def split_table(c: Chunk) -> list[Chunk]:
    """One chunk per table row. A whole table in one chunk dilutes every row: in the DE scenario most questions
    about a new cover table could not find it with word-match search. With OpenAI embeddings both ways worked
    (see account/scenario-de/)."""
    rows = table_rows(c.text)
    if rows is None:
        return [c]
    return [replace(c, chunk_id=f"{c.chunk_id}-row{i}", clause_id=f"{c.clause_id}-row{i}", text=t)
            for i, t in enumerate(rows, 1)]


def chunk_by_clause(docs: list[dict], *, split_tables: bool = True) -> list[Chunk]:
    out = []
    for d in docs:
        for c in d["clauses"]:
            out.append(Chunk(
                chunk_id=f"{d['doc_id']}#{c['clause_id']}", doc_id=d["doc_id"], clause_id=c["clause_id"],
                clause_code=c["clause_code"], title=d["title"], heading=c["heading"], text=c["text"],
                country=d["country"], language=d["language"], doc_type=d["doc_type"], product=d["product"],
                teams=tuple(d["teams"]), classification=d["classification"],
                effective_from=d["effective_from"], effective_to=d.get("effective_to"),
                supersedes=d.get("supersedes"), amends=c.get("amends"),
            ))
    return [r for c in out for r in split_table(c)] if split_tables else out


def load_chunks(path: Path | None = None, *, split_tables: bool = True) -> list[Chunk]:
    return chunk_by_clause(load_docs(path), split_tables=split_tables)


def load_users() -> list[dict]:
    return json.loads((DATA / "users.json").read_text())


def load_templates() -> dict[str, dict]:
    return {t["template_id"]: t for t in json.loads((DATA / "templates.json").read_text())}
