"""Postgres tests: Row-Level Security alone gives exactly the access rule, and the app role cannot write.

Runs only when LARKSPUR_TEST_PG_OWNER_DSN points at a server (docker compose gives one on port 5433).
Uses its own database, larkspur_test, so the dev database is never touched.
"""

import os
from datetime import date

import psycopg
import pytest

from larkspur.acl import can_read
from larkspur.corpus import DATA, load_chunks
from larkspur.embed import HashEmbedder
from larkspur.index import migrate
from larkspur.pgstore import PgVectorStore, index_chunks
from larkspur.store import MemoryStore

from conftest import AS_OF, USERS, claims_for

OWNER = os.environ.get("LARKSPUR_TEST_PG_OWNER_DSN")
pytestmark = pytest.mark.skipif(not OWNER, reason="set LARKSPUR_TEST_PG_OWNER_DSN to run Postgres tests")

DATES = [date(2025, 6, 1), AS_OF, date(2027, 1, 20)]


def _dsn(dsn, db, user=None, password=None):
    info = psycopg.conninfo.conninfo_to_dict(dsn)
    info["dbname"] = db
    if user:
        info.update(user=user, password=password)
    return psycopg.conninfo.make_conninfo(**info)


@pytest.fixture(scope="module")
def all_chunks():
    return load_chunks() + load_chunks(DATA / "docs_later.jsonl")


@pytest.fixture(scope="module")
def pg(all_chunks):
    with psycopg.connect(OWNER, autocommit=True) as c:
        if not c.execute("SELECT 1 FROM pg_database WHERE datname = 'larkspur_test'").fetchone():
            c.execute("CREATE DATABASE larkspur_test")
    owner = _dsn(OWNER, "larkspur_test")
    migrate(owner)
    index_chunks(owner, all_chunks, HashEmbedder(), replace=True)
    store = PgVectorStore(_dsn(OWNER, "larkspur_test", "larkspur_app", "larkspur-app-dev"), HashEmbedder())
    yield store
    store.close()


@pytest.mark.parametrize("sub", sorted(USERS))
@pytest.mark.parametrize("as_of", DATES, ids=str)
def test_rls_alone_matches_access_rule(pg, all_chunks, sub, as_of):
    claims = claims_for(sub)
    assert pg.visible_ids(claims, as_of) == {c.chunk_id for c in all_chunks if can_read(claims, c, as_of)}


@pytest.mark.parametrize("sub", sorted(USERS))
def test_search_never_returns_unreadable(pg, all_chunks, sub):
    claims = claims_for(sub)
    readable = {c.chunk_id for c in all_chunks if can_read(claims, c, AS_OF)}
    for c in all_chunks:
        assert {h.chunk.chunk_id for h in pg.search(claims, c.body, k=10, as_of=AS_OF)} <= readable


def test_same_top_hit_as_memory_store(pg, all_chunks):
    mem = MemoryStore(HashEmbedder(), all_chunks)
    claims = claims_for("u-ie-home")
    for q in ["What is the excess for escape of water claims?", "windscreen excess", "storm definition"]:
        assert pg.search(claims, q, k=1, as_of=AS_OF)[0].chunk.chunk_id == \
               mem.search(claims, q, k=1, as_of=AS_OF)[0].chunk.chunk_id


def test_unset_context_reads_nothing(pg):
    with pg.pool.connection() as conn:
        assert conn.execute("SELECT count(*) AS n FROM chunks").fetchone()["n"] == 0


def test_app_role_cannot_write(pg):
    with pg.pool.connection() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("UPDATE chunks SET classification = 'public'")
        conn.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("DELETE FROM chunks")


@pytest.mark.parametrize("sub", sorted(USERS))
def test_siblings_respect_access(pg, all_chunks, sub):
    claims = claims_for(sub)
    for code in {c.clause_code for c in all_chunks}:
        want = sorted(c.chunk_id for c in all_chunks if c.clause_code == code and can_read(claims, c, AS_OF))
        assert sorted(c.chunk_id for c in pg.siblings(claims, code, as_of=AS_OF)) == want


def test_app_role_password_comes_from_the_environment_and_owner_need_not_be_superuser(monkeypatch):
    """As on RDS: the owner is not a superuser, and the app role must not keep the local dev password."""
    with psycopg.connect(OWNER, autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS larkspur_test_rds")
        c.execute("DROP ROLE IF EXISTS larkspur_test_owner")
        c.execute("CREATE ROLE larkspur_test_owner LOGIN CREATEROLE PASSWORD 'test-owner'")
        c.execute("CREATE DATABASE larkspur_test_rds OWNER larkspur_test_owner")
    try:
        with psycopg.connect(_dsn(OWNER, "larkspur_test_rds"), autocommit=True) as c:
            c.execute("CREATE EXTENSION vector")       # RDS lets its owner do this; plain Postgres does not
            c.execute("GRANT larkspur_app TO larkspur_test_owner WITH ADMIN OPTION")   # RDS: owner creates the role
        owner = _dsn(OWNER, "larkspur_test_rds", "larkspur_test_owner", "test-owner")
        monkeypatch.setenv("LARKSPUR_APP_DB_PASSWORD", "from-secrets-manager'quote")
        migrate(owner)
        n = index_chunks(owner, load_chunks(), HashEmbedder(), replace=True)
        with pytest.raises(psycopg.OperationalError):
            psycopg.connect(_dsn(OWNER, "larkspur_test_rds", "larkspur_app", "larkspur-app-dev"))
        store = PgVectorStore(_dsn(OWNER, "larkspur_test_rds", "larkspur_app", "from-secrets-manager'quote"),
                              HashEmbedder())
        want = {c.chunk_id for c in load_chunks() if can_read(claims_for("u-ie-home"), c, AS_OF)}
        assert n and store.visible_ids(claims_for("u-ie-home"), AS_OF) == want
        store.close()
    finally:
        with psycopg.connect(OWNER, autocommit=True) as c:
            c.execute("ALTER ROLE larkspur_app PASSWORD 'larkspur-app-dev'")
            c.execute("DROP DATABASE IF EXISTS larkspur_test_rds WITH (FORCE)")
            c.execute("REVOKE larkspur_app FROM larkspur_test_owner")
            c.execute("DROP ROLE larkspur_test_owner")


def test_index_check_reads_the_real_index(pg, all_chunks, capsys):
    from larkspur.index import check
    owner, day = _dsn(OWNER, "larkspur_test"), date(2027, 1, 4)
    assert check(owner, HashEmbedder.name, day) == 0
    with psycopg.connect(owner) as c:
        c.execute("DELETE FROM chunks WHERE doc_id = 'DE-HOME-END-02'")
    try:
        assert check(owner, HashEmbedder.name, day) == 1 and "MISSING   DE-HOME-END-02" in capsys.readouterr().out
        assert check(owner, HashEmbedder.name, date(2026, 12, 21)) == 0
    finally:
        index_chunks(owner, all_chunks, HashEmbedder(), replace=True)
