"""The DE scenario: the fix is real, the control proves it, and the quick path equals the full pipeline."""

import json
from datetime import date

import pytest

from larkspur import simulate as sim
from larkspur.audit import verify
from larkspur.corpus import DATA, load_chunks, table_rows
from larkspur.freshness import gaps, register
from larkspur.health import metrics, window


def test_table_rows_carry_their_column_names():
    rows = [c for c in load_chunks(DATA / "docs_later.jsonl")]
    assert [c.clause_id for c in rows] == ["N1-row1", "N1-row2", "N1-row3", "N1-row4"]
    assert "Deckung: Schäden durch Aquarien" in rows[1].text and "Höchstbetrag: 2.500 EUR" in rows[1].text
    assert all(c.amends == "DE-HOME-PW-2026#2.1" for c in rows)


@pytest.mark.parametrize("text", ["plain text", "a | b", "one line\nanother line", "a | b\nc | d | e"])
def test_text_that_is_not_a_table_is_left_alone(text):
    assert table_rows(text) is None


def test_main_corpus_is_unchanged_by_table_splitting():
    assert load_chunks() == load_chunks(split_tables=False)      # so every recorded eval reply stays valid


def test_unindexed_document_fails_with_any_search_and_indexing_fixes_it():
    r = sim.repro()
    def right(key):
        return sum(x[key] == "right" for x in r)
    assert right("words_before") == right("openai_before") == 0
    assert right("words_after") >= 7 and right("openai_after") == 8
    assert any(x["openai_before"].startswith("WRONG") for x in r)       # old wording given as the answer


INDEXED = {c.chunk_id: c.text for c in load_chunks()}


def test_check_finds_the_gap_before_the_document_takes_effect():
    assert gaps(register(), INDEXED, asof=date(2026, 12, 21)) == []
    (g,) = gaps(register(), INDEXED, asof=date(2027, 1, 4))
    assert (g.doc_id, g.kind, len(g.chunk_ids)) == ("DE-HOME-END-02", "missing", 4)
    assert gaps(register(), {c.chunk_id: c.text for c in register()}, asof=date(2027, 1, 4)) == []


def test_check_finds_changed_and_withdrawn_text():
    odd = {**INDEXED, "IE-HOME-PW-2026#4.1": "old text", "OLD-DOC#1": "gone"}
    assert {(g.doc_id, g.kind) for g in gaps(register(), odd, asof=date(2026, 12, 21))} == {
        ("IE-HOME-PW-2026", "changed"), ("OLD-DOC", "withdrawn")}


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    d = tmp_path_factory.mktemp("sim")
    return {fix: (sim.simulate(d / f"{fix}.jsonl", fix=fix), d / f"{fix}.jsonl") for fix in (True, False)}


def test_quick_path_equals_full_pipeline(runs):
    table = sim.outcomes()
    keep = ("answers", "users", "states", "ratings", "downs", "no_source")
    for fix, (full, path) in runs.items():
        assert verify(path)[0]
        quick = sim.quick_events(table, sim.SEED, fix=fix)
        for w in range(sim.WEEKS):
            end = date.fromordinal(sim.START.toordinal() + 7 * w + 6)
            a, b = (metrics(window(e, end, 7), e) for e in (full, quick))
            assert {k: a[k] for k in keep} == {k: b[k] for k in keep}


def test_control_differs_only_after_the_fix(runs):
    def states(ev):
        return [(e["ts"], e["sub"], e["state"]) for e in ev if e["type"] == "answer"]
    fixed, control = states(runs[True][0]), states(runs[False][0])
    cut = "2027-01-25"
    assert [s for s in fixed if s[0] < cut] == [s for s in control if s[0] < cut]
    assert [s[:2] for s in fixed] == [s[:2] for s in control]
    late = [sum(s[2] == "no_source" for s in ev if s[0] >= cut) for ev in (fixed, control)]
    assert late[0] < late[1]
    table = sim.outcomes()
    assert sim.wrong_answers(table, fix=True, week=4)[0] < sim.wrong_answers(table, fix=False, week=4)[0]


@pytest.mark.parametrize("name,args", [("model.md", []), ("model-v3.md", ["--prompt", "v3"])])
def test_model_md_matches_the_recorded_replies(name, args):
    import subprocess
    import sys
    md = sim.OUT / name
    before = md.read_text()
    subprocess.run([sys.executable, "scripts/scenario_model.py", *args], cwd=sim.ROOT, check=True, capture_output=True)
    assert md.read_text() == before
