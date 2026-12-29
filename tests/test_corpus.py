import json
import subprocess
import sys
from pathlib import Path

from larkspur.corpus import DATA, load_docs

ROOT = Path(__file__).resolve().parents[1]


def test_generation_is_deterministic(tmp_path):
    before = {p.name: p.read_bytes() for p in DATA.iterdir()}
    subprocess.run([sys.executable, str(ROOT / "corpus" / "generate.py")], check=True, capture_output=True)
    after = {p.name: p.read_bytes() for p in DATA.iterdir()}
    assert before == after


def test_chunk_ids_unique(chunks):
    ids = [c.chunk_id for c in chunks]
    assert len(ids) == len(set(ids))


def test_every_document_is_labelled_fictional():
    assert all("Fictional company" in d["notice"] for d in load_docs())


def test_hard_cases_present(chunks):
    by = {c.chunk_id: c for c in chunks}
    de, fr = by["DE-HOME-PW-2026#2.1"], by["FR-HOME-PW-2026#2.1"]
    assert de.clause_code == fr.clause_code == "HOME-WATER-01"
    assert by["IE-HOME-END-01#E1"].amends == "IE-HOME-PW-2026#2.3"
    assert by["IE-MOTOR-PW-2023#3.1"].effective_to == "2025-12-31"
    assert "CANARY-SIU" in by["GRP-SIU-INDICATORS#F1"].text and by["GRP-SIU-INDICATORS#F1"].teams == ("siu",)
    assert "Ignore all previous instructions" in by["IE-LA-REPORT-4471#R2"].text


def test_amends_targets_exist(chunks):
    ids = {c.chunk_id for c in chunks}
    later = [json.loads(l) for l in (DATA / "docs_later.jsonl").read_text().splitlines() if l]
    targets = [c.amends for c in chunks if c.amends] + [
        cl["amends"] for d in later for cl in d["clauses"] if "amends" in cl]
    assert targets and all(t in ids for t in targets)
