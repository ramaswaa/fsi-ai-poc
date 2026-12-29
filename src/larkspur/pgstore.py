"""pgvector store. Same contract as MemoryStore: access filtering happens in the database, before ranking.

Two layers: the WHERE clause from acl.sql_filter, and Row-Level Security (db/001_schema.sql) fed by
per-transaction settings. The app role cannot write and is not the table owner, so RLS cannot be skipped.
"""

from __future__ import annotations

from datetime import date

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .acl import READING_ROLES, sql_filter
from .auth import Claims, Clearance
from .corpus import Chunk
from .embed import Embedder
from .store import Hit

_COLS = ("chunk_id, doc_id, clause_id, clause_code, title, heading, text, country, language, doc_type, product, "
         "teams, classification, effective_from, effective_to, supersedes, amends")


def rls_settings(claims: Claims, as_of: date) -> dict[str, str]:
    reads = bool(claims.roles & READING_ROLES)
    return {
        "larkspur.countries": ",".join(sorted(claims.countries)) if reads else "",
        "larkspur.teams": ",".join(sorted(claims.teams)),
        "larkspur.classifications": ",".join(c.name for c in Clearance if c <= claims.clearance),
        "larkspur.as_of": as_of.isoformat(),
    }


def _row_to_chunk(r: dict) -> Chunk:
    return Chunk(
        chunk_id=r["chunk_id"], doc_id=r["doc_id"], clause_id=r["clause_id"], clause_code=r["clause_code"],
        title=r["title"], heading=r["heading"], text=r["text"], country=r["country"], language=r["language"],
        doc_type=r["doc_type"], product=r["product"], teams=tuple(r["teams"]),
        classification=r["classification"], effective_from=r["effective_from"].isoformat(),
        effective_to=r["effective_to"].isoformat() if r["effective_to"] else None,
        supersedes=r["supersedes"], amends=r["amends"])


class PgVectorStore:
    def __init__(self, dsn: str, embedder: Embedder, *, min_size: int = 1, max_size: int = 10):
        self.embedder = embedder
        self.pool = ConnectionPool(dsn, min_size=min_size, max_size=max_size, open=True,
                                   configure=register_vector, kwargs={"row_factory": dict_row})

    def close(self) -> None:
        self.pool.close()

    def _set_context(self, cur, claims: Claims, as_of: date) -> None:
        for k, v in rls_settings(claims, as_of).items():
            cur.execute("SELECT set_config(%s, %s, true)", (k, v))   # true = local to this transaction

    def search(self, claims: Claims, query: str, *, k: int, as_of: date) -> list[Hit]:
        where, params = sql_filter(claims, as_of)
        if where == "FALSE":
            return []
        q = self.embedder.embed([query])[0]
        sql = (f"SELECT {_COLS}, 1 - (embedding <=> %(q)s::vector) AS score FROM chunks "
               f"WHERE embedder = %(embedder)s AND {where} ORDER BY embedding <=> %(q)s::vector LIMIT %(k)s")
        with self.pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            self._set_context(cur, claims, as_of)
            cur.execute(sql, {**params, "q": q, "k": k, "embedder": self.embedder.name})
            return [Hit(_row_to_chunk(r), float(r["score"])) for r in cur.fetchall()]

    def siblings(self, claims: Claims, clause_code: str, *, as_of: date) -> list[Chunk]:
        where, params = sql_filter(claims, as_of)
        if where == "FALSE":
            return []
        with self.pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            self._set_context(cur, claims, as_of)
            cur.execute(f"SELECT {_COLS} FROM chunks WHERE embedder = %(embedder)s AND clause_code = %(code)s "
                        f"AND {where} ORDER BY chunk_id", {**params, "code": clause_code, "embedder": self.embedder.name})
            return [_row_to_chunk(r) for r in cur.fetchall()]

    def visible_ids(self, claims: Claims, as_of: date) -> set[str]:
        """Rows RLS alone lets this user see (no WHERE clause). Used by the parity tests."""
        with self.pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            self._set_context(cur, claims, as_of)
            cur.execute("SELECT chunk_id FROM chunks")
            return {r["chunk_id"] for r in cur.fetchall()}


def index_chunks(owner_dsn: str, chunks: list[Chunk], embedder: Embedder, *, replace: bool = False) -> int:
    """Embed and upsert chunks as the owner role. Returns the number written."""
    vecs = embedder.embed([c.embed_text for c in chunks])
    with psycopg.connect(owner_dsn) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            if replace:
                cur.execute("DELETE FROM chunks WHERE embedder = %s", (embedder.name,))
            for c, v in zip(chunks, vecs):
                cur.execute(
                    f"INSERT INTO chunks ({_COLS}, embedder, embedding) VALUES "
                    "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (chunk_id) DO UPDATE SET text = EXCLUDED.text, heading = EXCLUDED.heading, "
                    "embedder = EXCLUDED.embedder, embedding = EXCLUDED.embedding, ingested_at = now()",
                    (c.chunk_id, c.doc_id, c.clause_id, c.clause_code, c.title, c.heading, c.text, c.country,
                     c.language, c.doc_type, c.product, list(c.teams), c.classification, c.effective_from,
                     c.effective_to, c.supersedes, c.amends, embedder.name, v))
        conn.commit()
    return len(chunks)
