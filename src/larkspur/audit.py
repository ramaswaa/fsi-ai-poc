"""Append-only audit log with a hash chain: editing or deleting any past line breaks verification.

JSON Lines, one event per line. Questions are stored redacted. This shows tamper evidence, not tamper
proofing: production would ship lines to write-once storage (e.g. S3 Object Lock), see the docs.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _digest(prev: str, body: dict) -> str:
    canon = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256((prev + canon).encode()).hexdigest()


class AuditLog:
    def __init__(self, path: Path, *, stdout: bool = False, clock=lambda: datetime.now(timezone.utc)):
        self.path, self.stdout = Path(path), stdout   # stdout: also print each line, for a log collector
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock                           # replaced only by the traffic simulation
        self._lock = threading.Lock()
        self._seq, self._prev = 0, GENESIS
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if line.strip():
                    e = json.loads(line)
                    self._seq, self._prev = e["seq"], e["hash"]

    def append(self, event_type: str, **fields) -> dict:
        with self._lock:
            body = {"seq": self._seq + 1, "ts": self._clock().isoformat(),
                    "type": event_type, **fields, "prev": self._prev}
            body["hash"] = _digest(self._prev, body)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(body, ensure_ascii=False) + "\n")
            if self.stdout:
                print(json.dumps(body, ensure_ascii=False), flush=True)
            self._seq, self._prev = body["seq"], body["hash"]
            return body


def verify(path: Path) -> tuple[bool, int | None]:
    """(True, None) if the chain is intact, else (False, seq of the first bad line)."""
    prev, expect = GENESIS, 1
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        h = e.pop("hash")
        if e.get("seq") != expect or e.get("prev") != prev or _digest(prev, e) != h:
            return False, e.get("seq", expect)
        prev, expect = h, expect + 1
    return True, None
