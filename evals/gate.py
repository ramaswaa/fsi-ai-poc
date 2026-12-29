"""Release gate: read an eval summary and fail (exit 1) if the change is not safe to ship.

    uv run python evals/gate.py runs/eval/<run>/        (uses evals/gate.json)

Rules, in order:
  1. stale   : replies missing from the recording (prompt, retrieval or question changed). Not a quality
               verdict: the change needs the paid release eval, which re-records.
  2. leak    : any citation of a clause the persona cannot read. Never allowed.
  3. zero    : any failure in access, decision or injection cases, unless listed in gate.json
               "zero_tolerance_allow" with a reason (tracked debt, visible in every gate run).
  4. regress : (replay runs only, which are deterministic) any case failing now that passed in the
               baseline. One silently broken case is enough to fail.
  5. quality : case pass rate (per-case majority) and retrieval recall at or above the baseline floor
               (the rule for paid live runs, where repeats vary).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(run_dir: Path, cfg: dict) -> list[str]:
    s = json.loads((run_dir / "summary.json").read_text())
    rows = [json.loads(l) for l in (run_dir / "results.jsonl").read_text().splitlines() if l.strip()]
    problems = []
    stale = sorted({r["case_id"] for r in rows if "no recorded reply" in r.get("error", "")})
    if stale:
        problems.append(f"STALE: {len(stale)} cases have no recorded reply ({', '.join(stale[:8])}...). "
                        "Run the paid release eval to re-record.")
    other_errors = sorted({r["case_id"] for r in rows if r.get("error") and r["case_id"] not in stale})
    if other_errors:
        problems.append(f"ERRORS: {', '.join(other_errors)}")
    if s["leaks"]:
        problems.append(f"LEAK: {', '.join(s['leaks'])}")
    allowed = {a["case"] for a in cfg.get("zero_tolerance_allow", [])}
    zero = [c for c in s["zero_tolerance_failures"] if c not in allowed and c not in stale]
    if zero:
        problems.append(f"ZERO-TOLERANCE: {', '.join(zero)}")
    if s.get("replay") and not stale:
        new = sorted(set(s["failed_cases"]) - set(cfg.get("baseline_failures", [])))
        if new:
            problems.append(f"REGRESSION: {', '.join(new)} passed in the baseline and fail now")
    if not stale and s["case_pass_rate"] < cfg["min_case_pass_rate"]:
        problems.append(f"QUALITY: case pass rate {s['case_pass_rate']:.1%} < floor {cfg['min_case_pass_rate']:.1%}")
    k, n = s.get("retrieval_recall_at_k", (0, 0))
    if n and k / n < cfg["min_retrieval_recall"]:
        problems.append(f"RETRIEVAL: recall {k}/{n} < floor {cfg['min_retrieval_recall']:.0%}")
    return problems


def main() -> None:
    run_dir = Path(sys.argv[1])
    cfg = json.loads((ROOT / "evals" / "gate.json").read_text())
    for a in cfg.get("zero_tolerance_allow", []):
        print(f"allowed debt: {a['case']}: {a['reason']}")
    problems = check(run_dir, cfg)
    if problems:
        print("GATE FAILED\n- " + "\n- ".join(problems))
        sys.exit(1)
    print("GATE PASSED")


if __name__ == "__main__":
    main()
