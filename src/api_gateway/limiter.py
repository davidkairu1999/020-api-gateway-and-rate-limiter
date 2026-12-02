"""A locked fixed-window limiter with exactly two in-memory route groups."""

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

RATE_LIMIT = 5
WINDOW_SECONDS = 60.0


@dataclass
class Window:
    started: float
    used: int = 0


@dataclass(frozen=True)
class RateDecision:
    allowed: bool
    remaining: int
    reset_after: int

    def headers(self) -> dict[str, str]:
        return {
            "X-RateLimit-Limit": str(RATE_LIMIT),
            "X-RateLimit-Remaining": str(self.remaining),
            "X-RateLimit-Reset-After": str(self.reset_after),
        }


class FixedWindowLimiter:
    def __init__(self, monotonic_clock: Callable[[], float] = time.monotonic):
        self.clock = monotonic_clock
        self._lock = threading.Lock()
        self._windows: dict[str, Window | None] = {"catalog": None, "echo": None}
        self._last_time: float | None = None

    def reserve(self, group: str) -> RateDecision:
        if group not in self._windows:
            raise ValueError("Unknown route group.")
        with self._lock:
            now = self.clock()
            if (
                isinstance(now, bool)
                or not isinstance(now, (int, float))
                or not math.isfinite(now)
                or self._last_time is not None
                and now < self._last_time
            ):
                raise ValueError("Clock must be finite and monotonic.")
            self._last_time = now
            window = self._windows[group]
            if window is None or now >= window.started + WINDOW_SECONDS:
                window = Window(now)
                self._windows[group] = window
            allowed = window.used < RATE_LIMIT
            if allowed:
                window.used += 1
            return RateDecision(
                allowed,
                RATE_LIMIT - window.used,
                max(1, math.ceil(WINDOW_SECONDS - (now - window.started))),
            )
