"""Index the corpus into Postgres:  python -m larkspur.index [--later] [--replace]
Check that nothing in force is missing:  python -m larkspur.index --check [--asof 2027-01-05]   (exit 1 on a gap)

Applies db/*.sql first (idempotent). Needs LARKSPUR_PG_OWNER_DSN.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql

from .corpus import DATA, load_chunks
from .embed import HashEmbedder
from .freshness import LEAD_DAYS, gaps, register
from .pgstore import index_chunks

DB = Path(__file__).resolve().parents[2] / "db"


def migrate(owner_dsn: str) -> None:
    app_password = os.environ.get("LARKSPUR_APP_DB_PASSWORD")   # AWS: from Secrets Manager
    with psycopg.connect(owner_dsn, autocommit=True) as conn:
        if app_password:
            # Before the SQL files, so the role never exists with their local dev password.
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'larkspur_app'").fetchone()
            conn.execute(sql.SQL("{} ROLE larkspur_app LOGIN PASSWORD {}").format(
                sql.SQL("ALTER" if exists else "CREATE"), sql.Literal(app_password)))
        for f in sorted(DB.glob("*.sql")):
            conn.execute(f.read_text())


def check(owner_dsn: str, embedder: str, asof: date) -> int:
    """Only rows of the embedder the app searches with count: others are invisible to it."""
    with psycopg.connect(owner_dsn) as conn:
        indexed = dict(conn.execute("SELECT chunk_id, text FROM chunks WHERE embedder = %s", (embedder,)).fetchall())
    found = gaps(register(), indexed, asof=asof)
    for g in found:
        print(f"{g.kind.upper():9} {g.doc_id} (in force from {g.effective_from or 'unknown'}): {', '.join(g.chunk_ids)}")
    print(f"{len(indexed)} entries indexed; {len(found)} gaps for {asof} plus {LEAD_DAYS} days")
    return 1 if found else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--later", action="store_true", help="also ingest docs_later.jsonl (phase 2 scenario)")
    ap.add_argument("--replace", action="store_true", help="delete this embedder's rows first")
    ap.add_argument("--embedder", choices=["hash", "openai"], default="hash")
    ap.add_argument("--embed-cache", default="var/embed_cache.json")
    ap.add_argument("--check", action="store_true", help="change nothing; compare the index with the document register")
    ap.add_argument("--asof", type=date.fromisoformat, default=None, help="with --check: the date to check for (default today)")
    a = ap.parse_args()
    dsn = os.environ["LARKSPUR_PG_OWNER_DSN"]
    if a.check:
        sys.exit(check(dsn, "openai:text-embedding-3-small:512" if a.embedder == "openai" else HashEmbedder.name,
                       a.asof or date.today()))
    migrate(dsn)
    chunks = load_chunks() + (load_chunks(DATA / "docs_later.jsonl") if a.later else [])
    if a.embedder == "openai":
        from .embed import CachedEmbedder
        from .openai_client import OpenAIEmbedder
        embedder = CachedEmbedder(OpenAIEmbedder(), Path(a.embed_cache))
    else:
        embedder = HashEmbedder()
    n = index_chunks(dsn, chunks, embedder, replace=a.replace)
    print(f"indexed {n} chunks")


if __name__ == "__main__":
    main()
