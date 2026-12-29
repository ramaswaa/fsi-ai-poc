"""The demo runs offline, and the saved transcript is what it really prints."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_transcript_matches_the_demo():
    out = subprocess.run([sys.executable, "scripts/demo.py", "--auto"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    assert out == (ROOT / "docs/demo-transcript.txt").read_text(encoding="utf-8")
    assert "GATE PASSED" in out and "ZERO-TOLERANCE: t35" in out and "Intact: False" in out
