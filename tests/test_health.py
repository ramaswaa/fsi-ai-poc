"""Health report: each rule fires on its own signal, missing data is never 'ok', and no user is identifiable."""

import copy
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from larkspur.audit import verify
from larkspur.health import READINESS, RULES, metrics, readiness, report, to_markdown

from conftest import claims_for

ASOF = date(2026, 12, 20)
RULES_CFG, READY = json.loads(RULES.read_text()), json.loads(READINESS.read_text())
STAFF = [{"sub": f"{c.lower()}-{i}", "roles": ["handler"], "countries": [c]} for c in ("IE", "DE") for i in range(4)]


def week(back=0, *, users=STAFF, per_user=8, no_source=0.0, up=0.9, latency=1500, cost=0.001, errors=0, caps=0):
    """One synthetic week. Rates are met exactly by position, so there is no randomness."""
    ts = datetime(2026, 12, 18, 9, tzinfo=timezone.utc) - timedelta(days=7 * back)
    out, total = [], per_user * len(users)
    for n in range(total):
        rid = f"r{back}-{users[0]['sub']}-{n}"
        u = users[n % len(users)]
        state = "no_source" if n < round(no_source * total) else "answered"
        out.append({"type": "answer", "ts": ts.isoformat(), "request_id": rid, "sub": u["sub"], "state": state,
                    "usage": {"input_tokens": 700, "cost_eur": cost}, "latency_ms": latency})
        out.append({"type": "feedback", "ts": ts.isoformat(), "request_id": rid, "sub": u["sub"],
                    "rating": "up" if n < round(up * total) else "down"})
    out += [{"type": "error", "ts": ts.isoformat(), "sub": users[0]["sub"]}] * errors
    out += [{"type": "breaker", "ts": ts.isoformat(), "sub": users[0]["sub"]}] * caps
    return out


def run(events, ready=READY, **kw):
    return report(events, users=STAFF, asof=ASOF, rules=RULES_CFG, ready_cfg=ready, label="synthetic", **kw)


def fired(r):
    return {(f["rule"], f["scope"]) for f in r["findings"] if f["status"] == "fired"}


def test_steady_account_is_healthy():
    r = run(week(1) + week(0))
    assert fired(r) == set() and r["score"]["level"] == "healthy" and r["score"]["value"] == 100
    assert r["funnel"] == {"invited": 8, "activated": 8, "weekly_active": 8, "previous_active": 8, "retained": 8,
                           "retention": 1.0}


@pytest.mark.parametrize("rule, change", [
    ("usage_drop", dict(per_user=5)), ("feedback_drop", dict(up=0.6)), ("no_source_rise", dict(no_source=0.25)),
    ("high_no_source", None), ("low_feedback", None),
    ("error_rate", dict(errors=5)), ("slow_answers", dict(latency=9000)), ("cost_rise", dict(cost=0.0016)),
    ("spend_cap_hit", dict(caps=1)), ("low_retention", dict(users=STAFF[:2] + STAFF[4:6], per_user=16)),
])
def test_each_rule_fires_only_on_its_own_signal(rule, change):
    steady = {"high_no_source": dict(no_source=0.7), "low_feedback": dict(up=0.6)}.get(rule)   # poor in both weeks
    r = run(week(1, **(steady or {})) + week(0, **(steady or change)))
    assert {x for x, scope in fired(r) if scope == "all"} == {rule}
    hit = next(f for f in r["findings"] if f["rule"] == rule and f["status"] == "fired")
    assert hit["owner"] and hit["action"] and r["score"]["value"] < 100 and r["score"]["level"] != "healthy"


def test_problem_in_one_country_is_found_even_if_the_total_looks_fine():
    ie, de = STAFF[:4], STAFF[4:]
    r = run(week(1, users=ie, per_user=40) + week(1, users=de) + week(0, users=ie, per_user=40) +
            week(0, users=de, no_source=0.3))
    assert fired(r) == {("no_source_rise", "DE")} and r["score"]["value"] < 100


def test_total_collapse_fires_instead_of_going_unknown():
    assert ("usage_drop", "all") in fired(run(week(1) + week(0, per_user=1)))
    assert ("usage_drop", "all") in fired(run(week(1)))


def test_too_little_data_is_unknown_not_healthy():
    r = run(week(0, users=STAFF[:3], per_user=2))
    assert r["score"]["level"] == "unknown" and r["score"]["value"] is None
    assert run([])["score"]["level"] == "unknown"


def test_last_rating_counts_and_unknown_answers_are_ignored():
    ev = week(0, users=STAFF[:1], per_user=1)
    ev += [{**ev[1], "rating": "down"}, {**ev[1], "request_id": "not-ours", "rating": "up"}]
    m = metrics(ev)
    assert m["ratings"] == 1 and m["up_rate"] == 0


def test_report_never_identifies_a_user_and_withholds_small_groups():
    r = run(week(1) + week(0))
    small = run(week(1, users=STAFF[:4] + STAFF[4:5]) + week(0, users=STAFF[:4] + STAFF[4:5]))
    text = json.dumps(r) + to_markdown(r) + json.dumps(small) + to_markdown(small)
    assert not any(u["sub"] in text for u in STAFF)
    assert "withheld" in small["countries"]["DE"] and "now" in small["countries"]["IE"]


def test_readiness_needs_evidence_and_dates(tmp_path):
    real = readiness(READY, ASOF)
    assert all(not i["missing_evidence"] for i in real["items"]) and 0 < real["done"] < real["total"]
    assert readiness(READY, ASOF, root=tmp_path)["done"] == 0
    late = copy.deepcopy(READY)
    next(i for i in late["items"] if i["id"] == "dpia")["due"] = "2026-12-01"
    assert ("blocker_overdue", "all") in fired(run(week(1) + week(0), ready=late))
    assert ("blocker_overdue", "all") not in fired(run(week(1) + week(0)))


def test_reads_the_audit_log_the_app_really_writes(assistant, audit):
    a = assistant.ask(claims_for("u-ie-home"), "What is the storm definition?", as_of=date(2026, 12, 21))
    assistant.ask(claims_for("u-ie-home"), "Approve claim HC-1", as_of=date(2026, 12, 21))
    audit.append("feedback", request_id=a.request_id, sub="u-ie-home", rating="up", reason=None)
    m = metrics([json.loads(l) for l in audit.path.read_text().splitlines()])
    assert m["answers"] == 2 and m["ratings"] == 1 and m["up_rate"] == 1.0 and m["states"]["outside_authority"] == 1


def test_broken_audit_chain_is_shown(assistant, audit):
    assert "WARNING" in to_markdown(run(week(0), chain_ok=False))
    assert verify(audit.path)[0] if audit.path.exists() else True


def test_alert_stays_on_until_the_problem_is_fixed():
    bad = dict(no_source=0.3, up=0.6)
    unfixed = fired(run(week(2) + week(1, **bad) + week(0, **bad)))
    assert {("no_source_rise", "all"), ("feedback_drop", "all")} <= unfixed
    assert fired(run(week(2) + week(1, **bad) + week(0))) == set()


def test_country_that_is_poor_from_the_start_is_not_healthy():
    ie, de = STAFF[:4], STAFF[4:]
    r = run([e for b in range(4) for e in week(b, users=ie) + week(b, users=de, up=0.5, no_source=0.7)])
    assert {("low_feedback", "DE"), ("high_no_source", "DE")} <= fired(r)
    assert not any(scope == "IE" for _, scope in fired(r)) and r["score"]["level"] != "healthy"
    # just under the limit, but within chance: no alert
    assert not {x for x in fired(run(week(0, up=0.78))) if x[0] == "low_feedback"}
