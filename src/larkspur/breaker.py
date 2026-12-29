"""Spend circuit breakers: per-user daily cap and per-run cap, in EUR. The real stop; provider budgets are backup."""

from __future__ import annotations

import threading
from collections import defaultdict
from datetime import date


class BreakerTripped(Exception):
    def __init__(self, scope: str, spent: float, cap: float):
        super().__init__(f"{scope} spend cap reached: {spent:.4f} of {cap:.2f} EUR")
        self.scope, self.spent, self.cap = scope, spent, cap


class SpendBreaker:
    def __init__(self, *, run_cap_eur: float, user_daily_cap_eur: float):
        self.run_cap, self.user_cap = run_cap_eur, user_daily_cap_eur
        self.run_spent = 0.0
        self._user: dict[tuple[str, date], float] = defaultdict(float)
        self._lock = threading.Lock()
        self.trips: list[str] = []

    def check(self, sub: str, today: date | None = None) -> None:
        today = today or date.today()
        with self._lock:
            if self.run_spent >= self.run_cap:
                self.trips.append("run")
                raise BreakerTripped("run", self.run_spent, self.run_cap)
            spent = self._user[(sub, today)]
            if spent >= self.user_cap:
                self.trips.append(f"user:{sub}")
                raise BreakerTripped("user", spent, self.user_cap)

    def record(self, sub: str, eur: float, today: date | None = None) -> None:
        with self._lock:
            self.run_spent += eur
            self._user[(sub, today or date.today())] += eur
