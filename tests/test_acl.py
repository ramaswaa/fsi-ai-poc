from datetime import date

from larkspur.acl import can_read, sql_filter
from larkspur.corpus import load_chunks
from larkspur.corpus import DATA

from conftest import AS_OF, USERS, claims_for


def readable(sub, chunks, as_of=AS_OF):
    return {c.chunk_id for c in chunks if can_read(claims_for(sub), c, as_of)}


def test_admin_reads_nothing(chunks):
    assert readable("u-admin", chunks) == set()
    assert sql_filter(claims_for("u-admin"), AS_OF)[0] == "FALSE"


def test_country_boundary(chunks):
    r = readable("u-de-home", chunks)
    assert all(c.split("-")[0] in {"DE", "GRP"} for c in r)
    assert "DE-PROC-HOME#P1" in r and "FR-HOME-PW-2026#2.1" not in r


def test_team_boundary(chunks):
    assert "IE-PROC-HOME#P1" in readable("u-ie-home", chunks)
    assert "FR-PROC-MOTOR#P1" in readable("u-fr-motor", chunks)
    assert "FR-PROC-MOTOR#P1" not in readable("u-compliance", chunks)


def test_classification_boundary(chunks):
    assert "GRP-AUTH-MATRIX#A1" not in readable("u-de-home", chunks)
    assert "GRP-AUTH-MATRIX#A1" in readable("u-de-senior", chunks)
    siu = "GRP-SIU-INDICATORS#F1"
    assert [s for s in USERS if siu in readable(s, chunks)] == ["u-siu"]


def test_expired_and_future_documents_excluded(chunks):
    r = readable("u-ie-home", chunks)
    assert "IE-MOTOR-PW-2026#3.1" in r and "IE-MOTOR-PW-2023#3.1" not in r
    assert "IE-MOTOR-PW-2023#3.1" in readable("u-ie-home", chunks, as_of=date(2025, 6, 1))
    later = load_chunks(DATA / "docs_later.jsonl")
    assert readable("u-de-home", later) == set()
    assert readable("u-de-home", later, as_of=date(2027, 1, 20)) == {f"DE-HOME-END-02#N1-row{i}" for i in range(1, 5)}


def test_sql_filter_parameters():
    where, p = sql_filter(claims_for("u-de-senior"), AS_OF)
    assert "%(countries)s" in where and p["countries"] == ["DE"]
    assert p["classifications"] == ["public", "internal", "confidential"]
