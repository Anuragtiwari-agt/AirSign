"""Phase 3 Demo 2 — Standalone Multi-Monitor Fullscreen Privacy Overlay.

Shows the borderless fullscreen topmost overlay across all displays.
Recover anytime via 'Recover Screen' button, ESC key, or automatic 10s safety exit.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from airsign.core.enums import ThreatReason
from airsign.core.protection_types import OverlayConfig
from airsign.protection.overlay_manager import OverlayManager


def main() -> int:
    app = QApplication(sys.argv)

    def recover() -> None:
        print("Recovery triggered — hiding overlay and exiting cleanly.")
        mgr.dispose()
        app.quit()

    mgr = OverlayManager(
        OverlayConfig(
            show_reason=True,
            allow_escape_recovery_when_unlatched=True,
            recovery_hint="Click Recover Screen or press ESC (auto-exits in 10s safety demo)",
        ),
        on_recover=recover,
        on_lock_now=lambda: print("Lock button clicked (demo mode — OS lock disabled here)."),
    )
    mgr.show(
        reason=ThreatReason.EXTRA_FACE,
        message="Standalone overlay test — additional viewer simulated.",
        manual_latch=False,
    )
    print(f"Overlay active across {mgr.window_count} display(s).")

    # Safety auto-exit so nobody is ever stuck during a demo run
    QTimer.singleShot(10_000, recover)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
