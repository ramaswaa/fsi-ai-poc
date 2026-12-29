"""The rates quoted in account/memos/ must match the committed recordings, and account links must resolve."""

import json
import re
from pathlib import Path

import pytest

from larkspur.assistant import _norm
from larkspur.corpus import DATA, load_chunks

ROOT = Path(__file__).resolve().parents[1]
MEMOS = ROOT / "account" / "memos"
BODY = {c.chunk_id: _norm(c.body) for c in load_chunks() + load_chunks(DATA / "docs_later.jsonl")}


def quotes(model: str) -> tuple[int, int]:
    total = bad = 0
    for line in (ROOT / "evals" / "recorded" / f"{model}.jsonl").read_text(encoding="utf-8").splitlines():
        for c in json.loads(line)["data"].get("citations") or []:
            q = _norm(c["quote"])
            total += 1
            bad += len(q) < 8 or q not in BODY.get(c["chunk_id"], "")
    return total, bad


@pytest.mark.parametrize("model", ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra"])
def test_quote_rates_in_memo_2(model):
    row = re.search(rf"\| {re.escape(model)} \| (\d+) \| \**(\d+)", (MEMOS / "02-unchecked-quotes.md").read_text())
    assert (int(row[1]), int(row[2])) == quotes(model)


@pytest.mark.parametrize("case,prompt,runs,passed", [("d37", "v2", 9, 2), ("d37", "v3", 10, 10)])
def test_state_rates_in_memo_1(case, prompt, runs, passed, tmp_path):
    import subprocess
    import sys
    subprocess.run([sys.executable, "evals/run.py", "--model", "gpt-6.1-terra", "--replay", "--split", "all", "--ids", case,
                    "--prompt", f"prompts/answer_{prompt}.md", "--repeats", str(runs), "--out", str(tmp_path)],
                   cwd=ROOT, check=True, capture_output=True)
    rows = [json.loads(x) for x in (tmp_path / "results.jsonl").read_text().splitlines()]
    assert (len(rows), sum(r["pass"] for r in rows)) == (runs, passed)
    assert f"{passed} of {runs}" in (MEMOS / "01-answered-without-an-answer.md").read_text()


def test_links_in_docs_resolve():
    for f in [*(ROOT / "account").rglob("*.md"), *(ROOT / "docs").glob("*.md"), ROOT / "README.md"]:
        for link in re.findall(r"\]\(([^)#\s]+)", f.read_text(encoding="utf-8")):
            assert link.startswith("https://") or (f.parent / link).exists(), (f.name, link)
