"""Phase 3 Demo 3 — Standalone Multi-Monitor Screen Dimming Controller.

Smoothly steps through 35% -> 60% -> 80% opacity across all displays, then clears automatically.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from airsign.protection.screen_controller import ScreenController


def main() -> int:
    app = QApplication(sys.argv)
    sc = ScreenController()

    steps = [(0, 0.35), (1500, 0.60), (3000, 0.80)]
    for delay_ms, opacity in steps:
        QTimer.singleShot(
            delay_ms,
            lambda op=opacity: (
                print(f"Dimming to {int(op * 100)}% (click-through=True)"),
                sc.set_dim(op, click_through=True),
            ),
        )

    def finish() -> None:
        print("Clearing screen dim and exiting.")
        sc.dispose()
        app.quit()

    QTimer.singleShot(4800, finish)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
