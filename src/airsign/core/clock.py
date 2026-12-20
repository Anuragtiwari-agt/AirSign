"""Injectable monotonic clock abstractions for deterministic unit testing."""

from __future__ import annotations

import time
from typing import Protocol


class Clock(Protocol):
    def monotonic(self) -> float: ...
    def wall_ms(self) -> int: ...


class SystemClock:
    """Default production clock backed by Python's monotonic and wall clocks."""

    def monotonic(self) -> float:
        return time.monotonic()

    def wall_ms(self) -> int:
        return int(time.time() * 1000)


class FakeClock:
    """Deterministic controllable clock for unit and integration tests."""

    def __init__(self, start_mono: float = 0.0, start_wall_ms: int = 1_700_000_000_000) -> None:
        self._mono = start_mono
        self._wall_ms = start_wall_ms

    def monotonic(self) -> float:
        return self._mono

    def wall_ms(self) -> int:
        return self._wall_ms

    def advance(self, seconds: float) -> float:
        if seconds < 0:
            raise ValueError("FakeClock cannot advance backwards")
        self._mono += seconds
        self._wall_ms += int(round(seconds * 1000))
        return self._mono
