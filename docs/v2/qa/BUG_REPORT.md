# AirSign 2.0 — Bug Report & Resolution Log

**Date:** 2026-12-20  
**Open Critical/High Defects:** **0**

| ID | Severity | Area | Root Cause | Fix & Regression Verification | Status |
| --- | --- | --- | --- | --- | --- |
| `V2-BUG-001` | Medium | `tracking/face_tracker_v2.py` | Lone uncalibrated user face was incremented into `total_unique_secondary_visitors` (`visitors=1` on live 1-face webcam test). | Only increment `_unique_visitors` when calibrated or `len(_secondary_tracks) >= 2`. Verified by `test_uncalibrated_never_promotes_primary_but_detects_0_and_2_plus` and live webcam re-test (`visitors=0`). | **FIXED** |
| `V2-BUG-002` | High | `ui/v2/main_window_v2.py` | Imported nonexistent `apply_fluent_dark_frame` instead of `apply_windows_styling` from `airsign.windows.dwm`. | Updated import & call site to `apply_windows_styling`. Verified by `test_v2_ui.py`. | **FIXED** |
| `V2-BUG-003` | High | `ui/v2/pages/about_page.py` | Sliced `checksums.json` dict values directly (`v[:20]`) raising `KeyError`. | Parsed `sha256` & `size_bytes` fields safely from dict entries. Verified by `test_v2_ui.py`. | **FIXED** |
| `V2-BUG-004` | High | `app/v2_controller.py` | PySide6 `Signal(dict)` coerced `StrEnum` entries to plain `str`, raising `AttributeError: 'str' object has no attribute 'value'` in UI slots. | Switched `telemetry_updated` and `camera_list_updated` to `Signal(object)` preserving exact enum/dataclass instances. Verified by `test_v2_ui.py` calling `ctrl._on_tick()` + offscreen render QA. | **FIXED** |
| `V2-BUG-005` | Medium | `ui/v2/pages/privacy_center_page.py` | Passed hex `str` instead of `QColor` to `QTableWidgetItem.setForeground()`. | Wrapped with `QColor(...)`. Verified by `test_v2_ui.py`. | **FIXED** |
| `V2-BUG-006` | Medium | `ui/v2/theme_v2.py`, scrollable pages | Default light `QScrollArea` viewport backgrounds & horizontal sidebar scrollbar appeared in offscreen renders. | Added `#v2NavHost` / `#v2PageScrollHost` dark backgrounds, disabled horizontal scrollbar, widened sidebar to `246 px`. Re-rendered PNG QA verified clean dark glass surfaces. | **FIXED** |
| `V2-BUG-007` | Low | `tests/` synthetic fixtures | Pixel-level white noise averaged out under `64×48` `INTER_AREA` downsampling and freeze timer timestamps lacked a 3rd sample. | Updated test fixtures to structured spatial patterns and 3-frame freeze sequences. Verified by `pytest` (`91 passed`). | **FIXED** |
