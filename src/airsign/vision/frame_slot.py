"""Thread-safe size-1 latest-frame mailboxes avoiding unbounded queues and extra copies."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class FramePacket:
    seq: int
    ts_mono: float
    frame: Any  # numpy BGR uint8 ndarray (referenced, not copied)


class LatestFrameSlot:
    """Single-slot mailbox: producer overwrites stale frame, consumer always gets newest."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._packet: FramePacket | None = None
        self._total_published: int = 0
        self._total_overwritten: int = 0

    def publish(self, seq: int, ts_mono: float, frame: Any) -> None:
        with self._lock:
            if self._packet is not None:
                self._total_overwritten += 1
            self._packet = FramePacket(seq=seq, ts_mono=ts_mono, frame=frame)
            self._total_published += 1
            self._event.set()

    def get_latest(self, last_seq: int, timeout: float = 0.2) -> FramePacket | None:
        """Wait for a frame strictly newer than last_seq; returns None on timeout."""
        if not self._event.wait(timeout=timeout):
            return None
        with self._lock:
            pkt = self._packet
            if pkt is None or pkt.seq <= last_seq:
                self._event.clear()
                return None
            self._event.clear()
            return pkt

    def peek(self) -> FramePacket | None:
        with self._lock:
            return self._packet

    def wake(self) -> None:
        self._event.set()

    def clear(self) -> None:
        with self._lock:
            self._packet = None
            self._event.clear()

    @property
    def stats(self) -> tuple[int, int]:
        with self._lock:
            return self._total_published, self._total_overwritten


class PreviewFrameSlot(LatestFrameSlot):
    """Gated preview slot — zero frame references retained unless preview is active."""

    def __init__(self, initially_enabled: bool = False) -> None:
        super().__init__()
        self._enabled = threading.Event()
        if initially_enabled:
            self._enabled.set()

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self._enabled.set()
        else:
            self._enabled.clear()
            self.clear()

    @property
    def enabled(self) -> bool:
        return self._enabled.is_set()

    def publish_if_enabled(self, seq: int, ts_mono: float, frame: Any) -> bool:
        if not self._enabled.is_set():
            return False
        self.publish(seq, ts_mono, frame)
        return True
