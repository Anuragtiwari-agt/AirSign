"""Standalone launcher for AirSign 2.0 Desktop UI (keeps shipped v1.0.0 EXE untouched)."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.logging_setup import configure_logging
from airsign.ui.v2.main_window_v2 import AirSignV2MainWindow


def main() -> int:
    configure_logging("INFO", log_to_file=True)
    app = QApplication(sys.argv)
    app.setApplicationName("AirSign 2.0")
    app.setOrganizationName("AirSign")
    app.setQuitOnLastWindowClosed(False)

    controller = AirSignV2Controller(enable_vision=True, enable_hotkeys=True)
    window = AirSignV2MainWindow(controller)
    window.show()
    if controller.auto_arm:
        controller.set_monitoring(True)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
