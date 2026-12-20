"""AirSign 2.0 packaged Windows desktop entry point (`AirSign.exe`)."""

from __future__ import annotations

import json
import sys
import traceback

from PySide6.QtWidgets import QApplication

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.config import VisionConfig
from airsign.core.logging_setup import configure_logging
from airsign.core.paths import get_logs_dir, get_user_data_dir
from airsign.ui.v2.first_run_wizard import FirstRunWizardV2, is_first_run_completed
from airsign.ui.v2.main_window_v2 import AirSignV2MainWindow
from airsign.vision.model_loader import list_model_status
from airsign.vision.pipeline import VisionPipeline
from airsign.windows.single_instance import SingleInstanceGuard

APP_VERSION_V2 = "2.0.0"


def _run_self_test() -> int:
    """Headless startup check verifying imports, v2 subsystems, CPU pipeline & model SHA-256."""
    import airsign.analysis.attention_analyzer  # noqa: F401
    import airsign.analysis.gesture_recognizer_v2  # noqa: F401
    import airsign.automation.orchestrator  # noqa: F401
    import airsign.protection.app_guard  # noqa: F401
    import airsign.risk.risk_engine  # noqa: F401
    import airsign.tracking.face_tracker_v2  # noqa: F401

    statuses = list_model_status()
    pipe = VisionPipeline(VisionConfig(), verify_checksums=True)
    pipe.close()
    result = {
        "app": "AirSign",
        "version": APP_VERSION_V2,
        "models": statuses,
        "cpu_only": True,
        "self_test": "OK",
    }
    payload = json.dumps(result, indent=2)
    (get_logs_dir() / "self_test_v2.json").write_text(payload, encoding="utf-8")
    if sys.stdout is not None:
        print(payload)
    return 0 if all(v == "VERIFIED" for v in statuses.values()) else 1


def main() -> int:
    configure_logging("INFO", log_to_file=True)
    if "--self-test" in sys.argv:
        return _run_self_test()

    data_dir = get_user_data_dir()
    guard = SingleInstanceGuard()
    if not guard.acquire():
        return 0

    minimized = "--minimized" in sys.argv
    force_wizard = "--wizard" in sys.argv
    controller: AirSignV2Controller | None = None
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("AirSign")
        app.setOrganizationName("AirSign")
        app.setQuitOnLastWindowClosed(False)

        controller = AirSignV2Controller(data_dir=data_dir, enable_vision=True, enable_hotkeys=True)

        if force_wizard or (not minimized and not is_first_run_completed(data_dir)):
            wiz = FirstRunWizardV2(controller)
            wiz.exec()

        window = AirSignV2MainWindow(controller)
        if minimized:
            window.hide()
        else:
            window.show()
        if controller.auto_arm:
            controller.set_monitoring(True)
        return app.exec()
    except Exception:
        (get_logs_dir() / "crash_v2.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
    finally:
        if controller is not None:
            controller.shutdown()
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())
