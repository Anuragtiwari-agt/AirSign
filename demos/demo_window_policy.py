"""Phase 3 Demo 5 — Foreground Window Policy Inspection (least-privilege exe basename only)."""

from __future__ import annotations

import time

from airsign.core.enums import AppPolicyMode
from airsign.core.protection_types import WindowPolicyConfig
from airsign.protection.window_controller import WindowController


def main() -> int:
    wc = WindowController(WindowPolicyConfig(mode=AppPolicyMode.PAUSE_ON_EXCLUDED_APPS))
    print("Monitoring active foreground window for 8 seconds (switch apps to see policy decisions)...")
    for i in range(8):
        decision, app = wc.evaluate_policy()
        proc = app.process_name if app else "<none>"
        print(f"[{i + 1}/8] process={proc:<26} policy={decision.value}")
        time.sleep(1.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
