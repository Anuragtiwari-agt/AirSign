"""AirSign desktop application entry point (`python -m airsign [--minimized]`)."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from airsign import APP_NAME
from airsign.app.controller import AirSignController
from airsign.core.logging_setup import configure_logging
from airsign.ui.main_window import MainWindow


def _run_self_test() -> int:
    """Headless startup check for packaged EXE (verifies imports, models & version)."""
    import json

    from airsign import __version__
    from airsign.core.config import VisionConfig
    from airsign.core.paths import get_logs_dir
    from airsign.vision.model_loader import list_model_status
    from airsign.vision.pipeline import VisionPipeline

    statuses = list_model_status()
    pipe = VisionPipeline(VisionConfig(), verify_checksums=True)
    pipe.close()
    result = {
        "app": APP_NAME,
        "version": __version__,
        "models": statuses,
        "self_test": "OK",
    }
    payload = json.dumps(result, indent=2)
    (get_logs_dir() / "self_test.json").write_text(payload, encoding="utf-8")
    if sys.stdout is not None:
        print(payload)
    return 0 if all(v == "VERIFIED" for v in statuses.values()) else 1


def main() -> int:
    configure_logging("INFO", log_to_file=True)
    if "--self-test" in sys.argv:
        return _run_self_test()

    import traceback

    from airsign.core.paths import get_logs_dir, get_user_data_dir
    from airsign.windows.single_instance import SingleInstanceGuard

    # Ensure writable first-run data directory exists cleanly
    get_user_data_dir()

    guard = SingleInstanceGuard()
    if not guard.acquire():
        return 0

    minimized = "--minimized" in sys.argv
    controller = None
    try:
        app = QApplication(sys.argv)
        app.setApplicationName(APP_NAME)
        app.setQuitOnLastWindowClosed(False)

        controller = AirSignController(enable_hardware=True, enable_hotkeys=True)
        window = MainWindow(controller)
        controller.start()

        if minimized:
            window.hide()
        else:
            window.show()

        return app.exec()
    except Exception:
        crash_file = get_logs_dir() / "crash.log"
        crash_file.write_text(traceback.format_exc(), encoding="utf-8")
        raise
    finally:
        if controller is not None:
            controller.shutdown()
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())
