"""AirSign 2.0 PrivacyOrchestratorV2 — reliable coordinator for Risk, Protection, AppGuard & Automation.

Connects:
  - RiskEngineV2 (0-100 heuristic score, Levels 0-4, hysteresis)
  - AppGuard (foreground process policy, zero termination/blurring)
  - AutomationController (5 built-in modes, custom profiles, scheduling, idle, permissions)
  - OverlayManagerV2, ScreenController, LockController, WindowsNotifier, ShutdownCoordinator

Guarantees:
  - Explicit user permission required for automatic LEVEL 4 OS locking.
  - Camera failure / obstruction emits warning cleanly without trapping the user.
  - emergency_exit() always clears all visuals and runs LIFO shutdown hooks.
  - Restart recovery never re-latches a stale locked shield.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

from airsign.automation.scheduler import AutomationController
from airsign.core.enums import AutomationMode, EmergencyAction, ProtectionLevel, RiskTier
from airsign.protection.app_guard import AppGuard
from airsign.protection.lock_controller import LockController
from airsign.risk.risk_engine import RiskAssessmentV2, RiskEngineV2, RiskSignalInputV2
from airsign.windows.system_integration import ShutdownCoordinator, WindowsNotifier

logger = logging.getLogger("airsign.automation.orchestrator")


class OverlayV2Port(Protocol):
    def show(
        self,
        *,
        message: str = ...,
        badge: str = ...,
        manual_latch: bool = ...,
        tier: RiskTier = ...,
        recovery_countdown_s: float = ...,
        recovery_total_s: float = ...,
    ) -> None: ...
    def hide(self) -> None: ...
    def emergency_dismiss(self) -> None: ...
    def dispose(self) -> None: ...


class ScreenDimV2Port(Protocol):
    def set_dim(self, opacity: float, *, click_through: bool = ...) -> None: ...
    def clear(self) -> None: ...
    def dispose(self) -> None: ...


class PrivacyOrchestratorV2:
    """Fault-isolated coordinator enforcing permissions, recovery, and safe shutdown."""

    def __init__(
        self,
        *,
        risk_engine: RiskEngineV2 | None = None,
        app_guard: AppGuard | None = None,
        automation: AutomationController | None = None,
        overlay: OverlayV2Port,
        screen: ScreenDimV2Port,
        lock: LockController,
        notifier: WindowsNotifier | None = None,
        shutdown: ShutdownCoordinator | None = None,
    ) -> None:
        self.automation = automation if automation is not None else AutomationController()
        self.risk_engine = risk_engine if risk_engine is not None else RiskEngineV2(self.automation.effective_risk_config())
        self.app_guard = app_guard if app_guard is not None else AppGuard()
        self.overlay = overlay
        self.screen = screen
        self.lock = lock
        self.notifier = notifier if notifier is not None else WindowsNotifier()
        self.shutdown = shutdown if shutdown is not None else ShutdownCoordinator()

        self._last_assessment: RiskAssessmentV2 | None = None
        self._camera_error_notified = False
        self.shutdown.register("overlay_dispose", self.overlay.dispose)
        self.shutdown.register("screen_dispose", self.screen.dispose)

    @property
    def last_assessment(self) -> RiskAssessmentV2 | None:
        return self._last_assessment

    def apply_mode(self, mode: AutomationMode, *, custom_name: str | None = None) -> None:
        self.automation.set_mode(mode, custom_name=custom_name)
        self.risk_engine.update_config(self.automation.effective_risk_config())

    def sync_schedule(self, now: datetime | None = None) -> AutomationMode | None:
        target = self.automation.evaluate_schedule(now)
        if target is not None and target != self.automation.mode:
            self.apply_mode(target)
            self.notifier.notify("AirSign Schedule", f"Switched to {target.value} mode", severity="info")
            return target
        return None

    def step(self, sig: RiskSignalInputV2, *, now: datetime | None = None) -> RiskAssessmentV2:
        # 1. Optional scheduled mode switch
        self.sync_schedule(now)
        profile = self.automation.active_profile()
        perms = self.automation.permissions

        # 2. App Guard foreground evaluation
        ag = self.app_guard.evaluate()

        # 3. Idle protection (only when explicitly permitted)
        idle_hit = sig.idle_triggered or self.automation.is_idle_triggered()

        # 4. Sync risk engine permissions & compose effective signal
        self.risk_engine.update_config(self.automation.effective_risk_config())
        eff_mult = profile.policy_multiplier * ag.sensitivity_multiplier
        enriched = replace(
            sig,
            idle_triggered=idle_hit,
            policy_multiplier=eff_mult,
            app_excluded=sig.app_excluded or ag.app_excluded,
            level_override=ag.min_level_override or sig.level_override,
            emergency_permission_granted=(
                sig.emergency_permission_granted and perms.allow_auto_emergency_lock
            ) if not sig.manual_lock else True,
        )

        assessment = self.risk_engine.evaluate(enriched)
        self._last_assessment = assessment
        self.app_guard.record_event(
            ts_mono=sig.ts_mono,
            evaluation=ag,
            protection_level=assessment.protection_level,
            risk_score=assessment.risk_score,
        )

        # 5. Camera failure handling (degraded warning without trapping user)
        if assessment.is_degraded_camera and not self._camera_error_notified:
            self.notifier.notify_error(
                f"Camera health degraded ({sig.frame_quality.value}). Visual threats paused safely.",
                ts_mono=sig.ts_mono,
            )
            self._camera_error_notified = True
        elif not assessment.is_degraded_camera:
            self._camera_error_notified = False

        # 6. Execute tiered protection action respecting explicit permissions
        self._apply_protection(assessment, profile.dim_opacity, perms)
        return assessment

    def _apply_protection(self, a: RiskAssessmentV2, dim_opacity: float, perms) -> None:
        lvl = a.protection_level
        try:
            if lvl == ProtectionLevel.LEVEL_4_EMERGENCY:
                if a.emergency_action == EmergencyAction.LOCK_WORKSTATION:
                    is_manual = a.manual_latch
                    ok, status = self.lock.lock_workstation(manual=is_manual, now_mono=a.ts_mono)
                    if ok:
                        self.screen.clear()
                        self.overlay.hide()
                        return
                    logger.warning("LEVEL 4 OS lock skipped/failed (%s); keeping shield active", status)
                self.screen.clear()
                self.overlay.show(
                    message=a.summary or "Emergency Privacy Shield Active",
                    badge="LEVEL 4 • EMERGENCY SHIELD",
                    manual_latch=a.manual_latch,
                    tier=a.tier,
                    recovery_countdown_s=a.recovery_countdown_s,
                    recovery_total_s=self.risk_engine.config.recovery_countdown_s,
                )
            elif lvl == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD and (perms.allow_auto_shield or a.manual_latch):
                self.screen.clear()
                self.overlay.show(
                    message=a.summary or "Privacy Shield Active",
                    badge="LEVEL 3 • MANUAL SHIELD" if a.manual_latch else "LEVEL 3 • PRIVACY SHIELD",
                    manual_latch=a.manual_latch,
                    tier=a.tier,
                    recovery_countdown_s=a.recovery_countdown_s,
                    recovery_total_s=self.risk_engine.config.recovery_countdown_s,
                )
            elif lvl == ProtectionLevel.LEVEL_2_DIMMING and perms.allow_auto_dimming:
                self.overlay.hide()
                self.screen.set_dim(dim_opacity, click_through=True)
            elif lvl == ProtectionLevel.LEVEL_1_WARNING:
                self.overlay.hide()
                self.screen.clear()
                if perms.allow_auto_warning and perms.allow_notifications and a.level_changed:
                    self.notifier.notify("AirSign Privacy Warning", a.summary, severity="warning", ts_mono=a.ts_mono)
            else:
                self.overlay.hide()
                self.screen.clear()
        except Exception as exc:
            logger.exception("PrivacyOrchestratorV2 action execution failed safely: %s", exc)
            self.notifier.notify_error(f"Protection action failed: {exc}", ts_mono=a.ts_mono)

    def save_state(self, state_path: Path) -> None:
        self.automation.save_state(state_path)

    def load_state(self, state_path: Path) -> bool:
        ok = self.automation.load_state(state_path)
        if ok:
            self.risk_engine.update_config(self.automation.effective_risk_config())
            # Guarantee clean unlocked startup after restart
            self.risk_engine.reset()
        return ok

    def emergency_exit(self) -> list[str]:
        """Guaranteed instant recovery + full LIFO resource cleanup."""
        try:
            self.overlay.emergency_dismiss()
        except Exception as exc:
            logger.debug("emergency_dismiss error: %s", exc)
        try:
            self.screen.clear()
        except Exception as exc:
            logger.debug("screen clear error: %s", exc)
        self.risk_engine.reset()
        return self.shutdown.run_all()
