"""Adoption, account health and production readiness, computed from the audit log.

    python -m larkspur.health --audit var/audit.jsonl --label synthetic [--asof 2026-12-21] [--out DIR]

Compares the last window (7 days ending on --asof) with the one before it, overall and per country. Quality is
compared with the earlier weeks that were normal, so an alert stays on until the problem is really fixed. Two more
rules judge the level itself, so a country that was poor from the start is not reported as healthy.
  * Too little data gives "unknown", never "ok": the score only counts what was measured, and says how much that is.
  * Aggregates only. No user ids, questions or answers leave this module, and small groups are not broken out:
    usage data about named employees would need its own legal basis (and a works council agreement in Germany).
  * Thresholds live in account/health_rules.json, each with an owner and a first action.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .acl import READING_ROLES
from .audit import verify
from .corpus import load_users

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "account" / "health_rules.json"
READINESS = ROOT / "account" / "readiness.json"


# ---------------------------------------------------------------- metrics
def _day(e: dict) -> date:
    return datetime.fromisoformat(e["ts"]).astimezone(timezone.utc).date()


def _p95(values: list[int]) -> int | None:
    v = sorted(values)
    return v[max(0, -(-len(v) * 95 // 100) - 1)] if v else None


def window(events: list[dict], asof: date, days: int, back: int = 0) -> list[dict]:
    """Events in the `days`-day window ending on asof (back=1: the window before that)."""
    end = asof - timedelta(days=days * back)
    return [e for e in events if end - timedelta(days=days) < _day(e) <= end]


def metrics(events: list[dict], all_events: list[dict] | None = None) -> dict:
    """Numbers for one window. Ratings join to answers through request_id, which may be in an older window."""
    answers = [e for e in events if e["type"] == "answer"]
    known = {e["request_id"] for e in (all_events or events) if e["type"] == "answer"}
    latest: dict[str, str] = {}                    # one rating per answer: the last one counts
    for e in events:
        if e["type"] == "feedback" and e["request_id"] in known:
            latest[e["request_id"]] = e["rating"]
    errors = sum(e["type"] == "error" for e in events)
    called = [e for e in answers if e["usage"]["input_tokens"]]
    n = len(answers)
    states: dict[str, int] = {}
    for e in answers:
        states[e["state"]] = states.get(e["state"], 0) + 1
    return {
        "answers": n, "users": len({e["sub"] for e in answers}), "states": dict(sorted(states.items())),
        "no_source": states.get("no_source", 0), "no_source_rate": states.get("no_source", 0) / n if n else None,
        "ratings": len(latest), "downs": sum(r == "down" for r in latest.values()),
        "up_rate": sum(r == "up" for r in latest.values()) / len(latest) if latest else None,
        "attempts": n + errors, "error_rate": errors / (n + errors) if n + errors else None,
        "model_calls": len(called), "p95_ms": _p95([e["latency_ms"] for e in called]),
        "cost_per_answer_eur": sum(e["usage"]["cost_eur"] for e in answers) / n if n else None,
        "spend_cap_hits": sum(e["type"] == "breaker" for e in events),
    }


def funnel(events: list[dict], invited: set[str], asof: date, days: int) -> dict:
    """invited -> activated (ever) -> active this week -> retained (active last week and this week)."""
    def users(evs):
        return {e["sub"] for e in evs if e["type"] == "answer"} & invited
    ever = users([e for e in events if _day(e) <= asof])
    now, before = users(window(events, asof, days)), users(window(events, asof, days, 1))
    return {"invited": len(invited), "activated": len(ever), "weekly_active": len(now),
            "previous_active": len(before), "retained": len(now & before),
            "retention": len(now & before) / len(before) if before else None}


# ---------------------------------------------------------------- rules
@dataclass
class Finding:
    rule: str
    scope: str               # "all" or a country code
    status: str              # fired | ok | unknown
    detail: str
    area: str = ""
    owner: str = ""
    action: str = ""


def _beyond_chance(bad_then: int, n_then: int, bad_now: int, n_now: int, z: float) -> bool:
    """One-sided two-proportion z-test: did the bad share really rise, or could this be a small-sample wobble?"""
    pooled = (bad_then + bad_now) / (n_then + n_now)
    se = (pooled * (1 - pooled) * (1 / n_then + 1 / n_now)) ** 0.5
    return se > 0 and (bad_now / n_now - bad_then / n_then) / se >= z


def _rise(weeks: list[tuple[int, int]], *, need: int, threshold: float, z: float) -> tuple[bool | None, int, int]:
    """weeks: (bad, total) per week, oldest first, the last one being judged. Returns (fired, bad, total of the reference).

    The reference pools the earlier weeks that did not fire themselves. Comparing with last week only would clear
    the alert after one week with the problem still there; comparing with the best week would reward a lucky week.
    None = not enough data."""
    ref_bad = ref_n = 0
    fired: bool | None = None
    for i, (bad, n) in enumerate(weeks):
        fired = None
        if n >= need and ref_n >= need:
            fired = bad / n - ref_bad / ref_n >= threshold - 1e-9 and _beyond_chance(ref_bad, ref_n, bad, n, z)
        if i < len(weeks) - 1 and not fired:
            ref_bad, ref_n = ref_bad + bad, ref_n + n
    return fired, ref_bad, ref_n


def _worse_than(bad: int, n: int, limit: float, z: float) -> bool:
    """One-sided test against a fixed limit: is the bad share above it by more than chance?"""
    return bad / n - limit > 1e-9 and (bad / n - limit) / (limit * (1 - limit) / n) ** 0.5 >= z


def _cmp(rules: dict, scope: str, now: dict, past: list[dict], retention: float | None, prev_users: int) -> list[Finding]:
    """past: earlier windows, latest first. Usage and cost compare with last week; quality as described in _rise."""
    prev = past[0]
    R, need, rate = rules["rules"], rules["min_answers"], rules["min_ratings"]
    out: list[Finding] = []

    def add(rule: str, enough: bool, fired, detail: str):
        out.append(Finding(rule, scope, "unknown" if not enough else "fired" if fired() else "ok",
                           detail if enough else f"not enough data ({detail})"))

    def pct(x):
        return "n/a" if x is None else f"{x:.0%}"

    eps = 1e-9
    both = now["answers"] >= need and prev["answers"] >= need
    # A collapse to a handful of answers must fire, so usage only needs a solid previous week.
    add("usage_drop", prev["answers"] >= need,
        lambda: 1 - now["answers"] / prev["answers"] >= R["usage_drop"]["threshold"] - eps,
        f"{prev['answers']} -> {now['answers']} answers")
    weeks = [*reversed(past), now]
    for rule, key, minimum in (("feedback_drop", "downs", rate), ("no_source_rise", "no_source", need)):
        total = "ratings" if rule == "feedback_drop" else "answers"
        hit, bad, n = _rise([(m[key], m[total]) for m in weeks], need=minimum, threshold=R[rule]["threshold"], z=rules["min_z"])
        what = "thumbs-down" if rule == "feedback_drop" else "no_source"
        add(rule, hit is not None, lambda hit=hit: hit,
            f"{what} {pct(bad / n if n else None)} of {n} in earlier normal weeks -> "
            f"{pct(now[key] / now[total] if now[total] else None)} of {now[total]}")
    recent = [now, *past[:rules["level_weeks"] - 1]]
    for rule, key, total, minimum in (("low_feedback", "downs", "ratings", rules["level_min_ratings"]),
                                      ("high_no_source", "no_source", "answers", need)):
        bad, n = sum(m[key] for m in recent), sum(m[total] for m in recent)
        limit = R[rule]["threshold"]
        limit = 1 - limit if rule == "low_feedback" else limit
        add(rule, n >= minimum, lambda bad=bad, n=n, limit=limit: _worse_than(bad, n, limit, rules["min_z"]),
            f"{'thumbs-down' if rule == 'low_feedback' else 'no_source'} {pct(bad / n if n else None)} of {n} "
            f"over {rules['level_weeks']} weeks, limit {limit:.0%}")
    if scope != "all":
        return out
    add("low_retention", prev_users >= rules["min_users"], lambda: retention < R["low_retention"]["threshold"] - eps,
        f"{pct(retention)} of {prev_users} users came back")
    add("error_rate", now["attempts"] >= need, lambda: now["error_rate"] > R["error_rate"]["threshold"],
        f"{pct(now['error_rate'])} of {now['attempts']} attempts")
    add("slow_answers", now["model_calls"] >= need, lambda: now["p95_ms"] > R["slow_answers"]["threshold"],
        f"p95 {now['p95_ms']} ms over {now['model_calls']} model answers")
    # An offline mock costs nothing; no previous cost means there is nothing to compare with.
    paid = both and bool(prev["cost_per_answer_eur"])
    add("cost_rise", paid,
        lambda: now["cost_per_answer_eur"] / prev["cost_per_answer_eur"] - 1 >= R["cost_rise"]["threshold"] - eps,
        f"EUR {prev['cost_per_answer_eur'] or 0:.5f} -> {now['cost_per_answer_eur'] or 0:.5f} per answer")
    add("spend_cap_hit", now["attempts"] + now["spend_cap_hits"] > 0,
        lambda: now["spend_cap_hits"] > R["spend_cap_hit"]["threshold"], f"{now['spend_cap_hits']} refused requests")
    return out


def readiness(cfg: dict, asof: date, root: Path = ROOT) -> dict:
    """'done' counts only if every evidence file exists; overdue is any unfinished item past its date."""
    items = []
    for i in cfg["items"]:
        missing = [p for p in i["evidence"] if not (root / p).exists()]
        done = i["status"] == "done" and bool(i["evidence"]) and not missing
        status = "done" if done else "unproven" if i["status"] == "done" else i["status"]
        items.append({**i, "status": status, "missing_evidence": missing,
                      "overdue": bool(not done and i["due"] and date.fromisoformat(i["due"]) < asof)})
    return {"items": items, "done": sum(i["status"] == "done" for i in items), "total": len(items),
            "overdue": [i["id"] for i in items if i["overdue"]]}


def score(findings: list[Finding], rules: dict) -> dict:
    """100 minus the weight share of fired rules, among rules that could be measured. A rule counts once."""
    w = {k: r["weight"] for k, r in rules["rules"].items()}
    state = {}
    for k in w:
        got = {f.status for f in findings if f.rule == k}
        state[k] = "fired" if "fired" in got else "ok" if "ok" in got else "unknown"
    known = sum(w[k] for k in w if state[k] != "unknown")
    lost = sum(w[k] for k in w if state[k] == "fired")
    coverage = known / sum(w.values())
    value = round(100 * (1 - lost / known)) if known else None
    # Under half measured is not a health statement, whatever the measured half says.
    level = "unknown" if value is None or coverage < 0.5 else "healthy" if value >= 80 else "at risk" if value >= 60 else "critical"
    if level == "healthy" and lost:                # an open alert is never plain "healthy", however small its weight
        level = "watch"
    return {"value": value if level != "unknown" else None, "level": level, "coverage": round(coverage, 2), "rules": state}


def report(events: list[dict], *, users: list[dict], asof: date, rules: dict, ready_cfg: dict, label: str,
           chain_ok: bool = True) -> dict:
    days = rules["window_days"]
    readers = {u["sub"]: u for u in users if set(u["roles"]) & READING_ROLES}
    now_e = window(events, asof, days)
    past_e = [window(events, asof, days, b) for b in range(1, rules["lookback_weeks"] + 1)]
    now, past = metrics(now_e, events), [metrics(e, events) for e in past_e]
    prev = past[0]
    fun = funnel(events, set(readers), asof, days)
    findings = _cmp(rules, "all", now, past, fun["retention"], fun["previous_active"])

    # Countries: single-country users only, so one person's work is never counted in two places.
    countries = {}
    home = {s: u["countries"][0] for s, u in readers.items() if len(u["countries"]) == 1}
    for c in sorted(set(home.values())):
        n, *ps = (metrics([e for e in evs if home.get(e.get("sub")) == c], events) for evs in (now_e, *past_e))
        p = ps[0]
        if max(n["users"], p["users"]) < rules["min_users"]:
            countries[c] = {"withheld": f"fewer than {rules['min_users']} active users"}
            continue
        countries[c] = {"now": n, "previous": p}
        findings += _cmp(rules, c, n, ps, None, 0)

    ready = readiness(ready_cfg, asof)
    late = len(ready["overdue"])
    dated = sum(bool(i["due"]) for i in ready["items"] if i["status"] != "done")
    findings.append(Finding("blocker_overdue", "all", "unknown" if not dated else "fired" if
                            late > rules["rules"]["blocker_overdue"]["threshold"] else "ok",
                            f"{late} of {dated} dated open items overdue" if dated else "no open item has a due date"))
    for f in findings:
        r = rules["rules"][f.rule]
        f.area, f.owner, f.action = r["area"], r["owner"], r["action"]
    return {"label": label, "asof": asof.isoformat(), "window_days": days, "audit_chain_ok": chain_ok,
            "score": score(findings, rules), "funnel": fun, "now": now, "previous": prev, "countries": countries,
            "findings": [asdict(f) for f in findings], "readiness": ready}


# ---------------------------------------------------------------- output
def _f(x, kind="n"):
    if x is None:
        return "-"
    return {"n": f"{x}", "p": f"{x:.0%}" if kind == "p" else "", "e": f"{x:.5f}" if kind == "e" else ""}[kind]


def to_markdown(r: dict) -> str:
    s, f = r["score"], r["funnel"]
    L = [f"# Account health, week ending {r['asof']}", "", f"**Data: {r['label']}.** Fictional customer.", "",
         f"**Health: {s['level']}**" + (f", {s['value']}/100" if s["value"] is not None else "") +
         f" ({s['coverage']:.0%} of the rule weight could be measured)", ""]
    if not r["audit_chain_ok"]:
        L += ["**WARNING: the audit log failed its integrity check. Do not rely on these numbers.**", ""]
    fired = [x for x in r["findings"] if x["status"] == "fired"]
    L += ["## Act on", ""]
    L += [f"- **{x['rule']}** ({x['scope']}): {x['detail']}. Owner: {x['owner']}. {x['action']}" for x in fired] or ["Nothing fired."]
    unknown = [f"{x['rule']} ({x['scope']}): {x['detail']}" for x in r["findings"] if x["status"] == "unknown"]
    L += ["", "## Could not be measured", ""] + ([f"- {u}" for u in unknown] or ["Nothing."])
    L += ["", "## Adoption", "", "| Invited | Activated | Active this week | Active last week | Came back |", "|---|---|---|---|---|",
          f"| {f['invited']} | {f['activated']} | {f['weekly_active']} | {f['previous_active']} | {_f(f['retention'], 'p')} |",
          "", "## Week on week", "", "| | Answers | Thumbs-up (ratings) | no_source | Errors | p95 ms | EUR per answer |", "|---|---|---|---|---|---|---|"]

    def row(name, m):
        return (f"| {name} | {m['answers']} | {_f(m['up_rate'], 'p')} ({m['ratings']}) | {_f(m['no_source_rate'], 'p')} | "
                f"{_f(m['error_rate'], 'p')} | {_f(m['p95_ms'])} | {_f(m['cost_per_answer_eur'], 'e')} |")
    L += [row("All, last week", r["previous"]), row("All, this week", r["now"])]
    for c, m in r["countries"].items():
        L += [f"| {c} | withheld: {m['withheld']} | | | | | |"] if "withheld" in m else \
             [row(f"{c}, last week", m["previous"]), row(f"{c}, this week", m["now"])]
    q = r["readiness"]
    L += ["", f"## Production readiness: {q['done']} of {q['total']} proven", "", "| Item | Status | Owner | Evidence or note |", "|---|---|---|---|"]
    for i in q["items"]:
        note = ("missing: " + ", ".join(i["missing_evidence"])) if i["missing_evidence"] else ", ".join(i["evidence"]) or i.get("note", "")
        L.append(f"| {i['title']} | {i['status']}{' (overdue)' if i['overdue'] else ''} | {i['owner']} | {note} |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description="Account health from the audit log")
    ap.add_argument("--audit", required=True, type=Path)
    ap.add_argument("--label", required=True, help='where the data comes from, printed on the report, e.g. "synthetic"')
    ap.add_argument("--asof", type=date.fromisoformat, default=None, help="last day of the week (default: last event)")
    ap.add_argument("--out", type=Path, default=None, help="write health.json and health.md here")
    a = ap.parse_args()
    events = [json.loads(l) for l in a.audit.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not events:
        sys.exit("the audit log is empty")
    r = report(events, users=load_users(), asof=a.asof or max(map(_day, events)), rules=json.loads(RULES.read_text()),
               ready_cfg=json.loads(READINESS.read_text()), label=a.label, chain_ok=verify(a.audit)[0])
    md = to_markdown(r)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "health.json").write_text(json.dumps(r, indent=2) + "\n")
        (a.out / "health.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
