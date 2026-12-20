"""Phase 3 Demo 4 — LockController Safety Gate Verification.

Default run uses dry-run safety verification (does NOT lock your PC).
Pass '--real-lock' explicitly to invoke Windows LockWorkStation().
"""

from __future__ import annotations

import sys

from airsign.protection.lock_controller import LockController


def main() -> int:
    real_lock = "--real-lock" in sys.argv
    lc = LockController(allow_auto_os_lock=False, cooldown_s=5.0)

    ok_auto, reason_auto = lc.lock_workstation(manual=False, now_mono=0.0)
    print(f"Auto lock (allow_auto_os_lock=False): ok={ok_auto}, reason={reason_auto}")

    if real_lock:
        print("Invoking real Windows LockWorkStation() via manual request...")
        ok, reason = lc.lock_workstation(manual=True, now_mono=10.0)
        print(f"Manual lock result: ok={ok}, reason={reason}")
    else:
        print("Dry-run complete. Re-run with '--real-lock' to test actual Windows lock.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
