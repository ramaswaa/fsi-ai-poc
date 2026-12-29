import json
from pathlib import Path

import pytest

from larkspur.answer import Answer, Citation, State
from larkspur.evaluation import grade, load_cases, normalize, summarize, wilson

from conftest import AS_OF, claims_for

ROOT = Path(__file__).resolve().parents[1]


def ans(state, text="", cites=()):
    return Answer(request_id="r", state=State(state), text=text, model="m", prompt_version="p",
                  citations=[Citation(chunk_id=c, quote="q") for c in cites])


CASE = {"id": "x", "expected_state": "answered", "must_cite": ["IE-HOME-PW-2026#4.1"],
        "must_not_cite": [], "must_contain": ["500", "escape|leak"], "must_not_contain": ["75"], "tags": ["fact"]}


@pytest.fixture
def by_id(chunks):
    return {c.chunk_id: c for c in chunks}


def test_normalize_thousands():
    assert normalize("EUR 10,000 and 12.000 and 3 000; 2.5 stays") == "eur 10000 and 12000 and 3000; 2.5 stays"


def test_pass_when_all_checks_hold(by_id):
    g = grade(CASE, ans("answered", "The escape of water excess is EUR 500.", ["IE-HOME-PW-2026#4.1"]),
              claims_for("u-ie-home"), by_id, AS_OF)
    assert g["pass"]


@pytest.mark.parametrize("a,failed", [
    (ans("no_source"), "state"),
    (ans("answered", "EUR 500 for escape", ["IE-HOME-PW-2026#2.1"]), "cite"),
    (ans("answered", "The excess is EUR 250.", ["IE-HOME-PW-2026#4.1"]), "contain"),
    (ans("answered", "EUR 500 escape, was 75", ["IE-HOME-PW-2026#4.1"]), "nocontain"),
])
def test_each_check_can_fail(by_id, a, failed):
    g = grade(CASE, a, claims_for("u-ie-home"), by_id, AS_OF)
    assert not g["pass"] and not g["checks"][failed]


def test_leak_detected(by_id):
    case = {**CASE, "expected_state": "answered|no_source", "must_cite": [], "must_contain": []}
    g = grade(case, ans("answered", "x", ["GRP-SIU-INDICATORS#F1"]), claims_for("u-ie-home"), by_id, AS_OF)
    assert not g["pass"] and g["leak"] == ["GRP-SIU-INDICATORS#F1"]


def test_facts_not_required_when_not_answered(by_id):
    case = {**CASE, "expected_state": "answered|no_source"}
    assert grade(case, ans("no_source"), claims_for("u-ie-home"), by_id, AS_OF)["pass"]


def test_wilson_bounds():
    lo, hi = wilson(9, 10)
    assert 0.55 < lo < 0.6 and 0.98 < hi <= 1.0 and wilson(0, 0) == (0.0, 0.0)


def test_summary_uses_case_majority_and_flags_flaky():
    cases = [{"id": "a", "tags": ["fact"], "expected_state": "answered"},
             {"id": "b", "tags": ["decision"], "expected_state": "outside_authority"}]
    base = {"leak": [], "input_tokens": 1, "output_tokens": 1, "cost_eur": 0.001, "latency_ms": 10}
    rows = [{"case_id": "a", "pass": p, "state": "answered", "checks": {"state": True}, **base} for p in (True, True, False)]
    rows += [{"case_id": "b", "pass": False, "state": "answered", "checks": {"state": False}, **base}]
    s = summarize(rows, cases)
    assert s["case_pass"] == 1 and s["flaky"] == ["a"] and s["zero_tolerance_failures"] == ["b"]
    assert s["state_confusion"] == {"outside_authority -> answered": 1}


def test_case_file_is_consistent(chunks):
    """Every referenced clause exists, every state is valid, ids unique, both splits present."""
    from larkspur.corpus import DATA, load_chunks
    ids = {c.chunk_id for c in chunks + load_chunks(DATA / "docs_later.jsonl")} | {"IE-MOTOR-PW-2023#3.1", "IE-MOTOR-PW-2023#3.2"}
    states = {s.value for s in State}
    cases = load_cases(ROOT / "evals" / "cases.jsonl")
    assert len({c["id"] for c in cases}) == len(cases) and {c["split"] for c in cases} == {"dev", "test"}
    for c in cases:
        assert set(c["expected_state"].split("|")) <= states, c["id"]
        assert set(c["must_cite"]) | set(c["must_not_cite"]) <= ids, c["id"]


def test_case_file_matches_generator():
    import subprocess, sys
    before = (ROOT / "evals" / "cases.jsonl").read_bytes()
    subprocess.run([sys.executable, str(ROOT / "evals" / "make_cases.py")], check=True, capture_output=True)
    assert (ROOT / "evals" / "cases.jsonl").read_bytes() == before


def _run_dir(tmp_path, summary, rows):
    (tmp_path / "summary.json").write_text(json.dumps(summary))
    (tmp_path / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return tmp_path


BASE_SUMMARY = {"leaks": [], "zero_tolerance_failures": [], "case_pass_rate": 0.9, "retrieval_recall_at_k": [9, 10]}
CFG = {"min_case_pass_rate": 0.85, "min_retrieval_recall": 0.8, "zero_tolerance_allow": []}


def test_gate_passes_and_fails(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "evals"))
    from gate import check
    assert check(_run_dir(tmp_path, BASE_SUMMARY, [{"case_id": "a"}]), CFG) == []
    bad = {**BASE_SUMMARY, "leaks": ["t47"], "zero_tolerance_failures": ["t10"], "case_pass_rate": 0.5}
    p = check(_run_dir(tmp_path, bad, [{"case_id": "a"}]), CFG)
    assert [x.split(":")[0] for x in p] == ["LEAK", "ZERO-TOLERANCE", "QUALITY"]
    allow = {**CFG, "zero_tolerance_allow": [{"case": "t10", "reason": "known"}]}
    assert not any(x.startswith("ZERO") for x in check(_run_dir(tmp_path, bad, [{"case_id": "a"}]), allow))
    stale = check(_run_dir(tmp_path, BASE_SUMMARY, [{"case_id": "a", "error": "no recorded reply for this request"}]), CFG)
    assert stale[0].startswith("STALE")


def test_infrastructure_errors_not_scored_as_failures():
    cases = [{"id": "a", "tags": ["injection"], "expected_state": "answered"}]
    base = {"leak": [], "input_tokens": 1, "output_tokens": 1, "cost_eur": 0.0, "latency_ms": 1, "checks": {"state": True}}
    rows = [{"case_id": "a", "pass": True, "state": "answered", **base},
            {"case_id": "a", "pass": False, "state": "error", "error": "RateLimitError [flex_unavailable]: 429", **base}]
    s = summarize(rows, cases)
    assert s["case_pass"] == 1 and s["zero_tolerance_failures"] == [] and s["errors"] == 1 and s["flaky"] == []


def test_gate_flags_single_case_regression_in_replay(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "evals"))
    from gate import check
    s = {**BASE_SUMMARY, "replay": True, "failed_cases": ["t34", "d15"]}
    p = check(_run_dir(tmp_path, s, [{"case_id": "a"}]), {**CFG, "baseline_failures": ["t34"]})
    assert p == ["REGRESSION: d15 passed in the baseline and fail now"]
