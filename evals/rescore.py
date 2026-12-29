"""Re-score saved runs with the current grader summary code (free; no API calls).

    uv run python evals/rescore.py runs/eval/<run> [...]
Rewrites summary.json and the scorecard numbers; results.jsonl (what the model said) is never changed.
"""

import json
import sys
from pathlib import Path

from larkspur.evaluation import load_cases, scorecard_md, summarize

ROOT = Path(__file__).resolve().parents[1]

for d in map(Path, sys.argv[1:]):
    rows = [json.loads(l) for l in (d / "results.jsonl").read_text().splitlines() if l.strip()]
    old = json.loads((d / "summary.json").read_text())
    s = summarize(rows, load_cases(ROOT / "evals" / "cases.jsonl"))
    s["retrieval_recall_at_k"], s["stopped"] = old.get("retrieval_recall_at_k"), old.get("stopped")
    (d / "summary.json").write_text(json.dumps(s, indent=2) + "\n")
    notes = [l for l in (d / "scorecard.md").read_text().splitlines()[2:6] if l and not l.startswith("**")]
    (d / "scorecard.md").write_text(scorecard_md(f"Eval {d.name}", s, notes=notes + ["Re-scored offline."]))
    print(f"{d.name}: {s['case_pass']}/{s['cases']} cases, zero-tolerance {s['zero_tolerance_failures'] or 'none'}, "
          f"flaky {s['flaky'] or 'none'}, errors {s['errors']}")
