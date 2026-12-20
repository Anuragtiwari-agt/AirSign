# AirSign 2.0 — Release Plan & Distribution Strategy

**Document ID:** AS2-REL-001  
**Version:** 2.0.0-draft

---

## 1. Release Train

| Channel | Tag | Target Audience | Entry Criteria |
| --- | --- | --- | --- |
| **Alpha (MVP)** | `v2.0.0-alpha.1` | Internal dev / dogfooding | `M1–M5` complete; automated tests 100% green |
| **Beta** | `v2.0.0-beta.1` | Trusted early testers | `M1–M6` complete; all 13 pages live; `v1→v2` migration verified |
| **Release Candidate** | `v2.0.0-rc.1` | Pre-release QA | `M7` complete; `MH-01`–`MH-06` passed; 0 critical/high open bugs |
| **General Availability** | `v2.0.0` | Public Windows x64 users | Signed/verified installer + SHA-256 checksums + updated docs |

---

## 2. Packaging & Installer Upgrades for `v2.0`
1. **PyInstaller `--onedir`:** Keep `collect_all("mediapipe")`, `assets/models/`, `assets/brand/` (`Shutter Frame` `airsign.ico`), and `packaging/version_info.txt` (`2.0.0.0`).
2. **Inno Setup 6 (`AirSign-Setup-2.0.0.exe`):**
   - Upgrades in-place over `v1.0.0` (keep identical `AppId` `{8D6E4A21-7C39-4E55-B1A8-94F2D3E7C102}`!).
   - Closes running `AirSign.exe` cleanly (`CloseApplications=yes`).
   - Preserves `%LOCALAPPDATA%\AirSign\` and triggers automatic `v1 → v2` migration on first launch.
   - Keeps Privacy & Permissions summary, optional Desktop shortcut, opt-in startup task, and uninstall keep-data prompt.
3. **Artifact Checksums:** Publish `SHA256SUMS.txt` alongside `AirSign-Setup-2.0.0.exe`.
4. **Authenticode Code Signing (Recommended for Public GA):** Sign both `AirSign.exe` and `AirSign-Setup-2.0.0.exe` with an OV/EV certificate via `signtool.exe` to eliminate Windows SmartScreen warnings.

---

## 3. Rollback Plan
1. Keep the prior `AirSign-Setup-1.0.0.exe` archived cleanly.
2. Before `v2.0` migrates `config.json` or `airsign.db`, it automatically saves `config.v1.bak.json` and `airsign.v1.bak.db`.
3. If a critical regression is discovered post-upgrade, users can uninstall `v2.0`, restore the `.v1.bak` files, and reinstall `v1.0.0` with zero data loss.

---

## 4. Release Go/No-Go Checklist
- [ ] All automated unit, integration, scenario, UI & import-boundary tests pass (`100%`).
- [ ] `ruff check` and `pip-audit` report zero blocking issues.
- [ ] `qa_benchmark.py` meets CPU/latency/RSS budgets (`Balanced ≤ 8%` avg CPU, GUI `≤ 420 MB` RSS).
- [ ] Privacy Self-Audit reports `PASS` (`0` network sockets, `0` saved frames, all models `VERIFIED`).
- [ ] `AirSign.exe --self-test` exits `0` with `version: "2.0.0"`.
- [ ] Clean-VM install, upgrade from `v1.0.0`, and uninstall (both preserve & delete modes) verified.
- [ ] Manual checks `MH-01`–`MH-06` signed off.
- [ ] `README.md`, `USER_GUIDE.md`, `PRIVACY_POLICY.md`, `CHANGELOG.md`, `RELEASE_NOTES.md` updated to `2.0.0`.
