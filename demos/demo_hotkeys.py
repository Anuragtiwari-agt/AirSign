"""Phase 3 Demo 6 — Global Hotkeys & Recovery Hotkey Verification (Win32 RegisterHotKey).

Press configured hotkeys anywhere in Windows; press Ctrl+C in terminal to exit cleanly.
"""

from __future__ import annotations

import time

from airsign.core.protection_types import HotkeyConfig
from airsign.windows.hotkeys import GlobalHotkeyManager


def main() -> int:
    cfg = HotkeyConfig()

    def on_hk(action_id: str) -> None:
        print(f"[HOTKEY FIRED] action={action_id}")

    mgr = GlobalHotkeyManager(on_hotkey=on_hk)
    mgr.bind("panic_protect", cfg.panic_protect)
    mgr.bind("recover_dismiss", cfg.recover_dismiss)
    mgr.bind("manual_lock", cfg.manual_lock)
    mgr.bind("toggle_pause", cfg.toggle_pause)

    statuses = mgr.start()
    print("Hotkey registration status:")
    for action, ok in statuses.items():
        combo = getattr(cfg, action)
        print(f"  {action:<18} {combo:<20} {'ACTIVE' if ok else 'CONFLICT'}")

    print("\nListening for 20s (or Ctrl+C to quit)...")
    try:
        time.sleep(20.0)
    except KeyboardInterrupt:
        pass
    finally:
        mgr.stop()
        print("All hotkeys unregistered cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
