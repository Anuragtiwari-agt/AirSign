"""Coordinates execution of ProtectionDecision across Overlay, Dim, Lock, and Window controllers."""

from __future__ import annotations

import logging
from typing import Protocol

from airsign.core.enums import ProtectionAction, ProtectionState, ThreatReason
from airsign.core.protection_types import ProtectionDecision
from airsign.protection.lock_controller import LockController
from airsign.protection.window_controller import WindowController

logger = logging.getLogger("airsign.protection.action_manager")


class OverlayPort(Protocol):
    def show(self, *, reason: ThreatReason = ..., message: str = ..., manual_latch: bool = ...) -> None: ...
    def hide(self) -> None: ...
    def dispose(self) -> None: ...


class ScreenDimPort(Protocol):
    def set_dim(self, opacity: float, *, click_through: bool = ...) -> None: ...
    def clear(self) -> None: ...
    def dispose(self) -> None: ...


class ActionManager:
    """Executes protection actions safely with fault isolation and guaranteed shutdown recovery."""

    def __init__(
        self,
        *,
        overlay: OverlayPort,
        screen: ScreenDimPort,
        lock: LockController,
        windows: WindowController,
        on_notify: callable | None = None,
    ) -> None:
        self._overlay = overlay
        self._screen = screen
        self._lock = lock
        self._windows = windows
        self._on_notify = on_notify
        self._last_action: ProtectionAction = ProtectionAction.NONE
        self._protection_notified: bool = False

    @property
    def last_action(self) -> ProtectionAction:
        return self._last_action

    def apply(self, decision: ProtectionDecision) -> None:
        """Apply a ProtectionDecision safely; never raises on UI/OS failures."""
        action = decision.action
        try:
            if action == ProtectionAction.LOCK_OS:
                is_manual = decision.manual_latch and decision.reason in (
                    ThreatReason.MANUAL_HOTKEY,
                    ThreatReason.MANUAL_BUTTON,
                )
                ok, lock_status = self._lock.lock_workstation(
                    manual=is_manual,
                    now_mono=decision.ts_mono,
                )
                if ok:
                    self._screen.clear()
                    self._overlay.hide()
                else:
                    # Safe fallback: keep fullscreen privacy overlay active if OS lock failed/blocked
                    logger.warning("OS lock skipped/failed (%s); keeping privacy overlay active", lock_status)
                    self._screen.clear()
                    self._overlay.show(
                        reason=decision.reason,
                        message=decision.warning_message or "Privacy Shield Active",
                        manual_latch=decision.manual_latch,
                    )

            elif action == ProtectionAction.OVERLAY:
                self._screen.clear()
                self._overlay.show(
                    reason=decision.reason,
                    message=decision.warning_message,
                    manual_latch=decision.manual_latch,
                )
                if not self._protection_notified:
                    self._windows.notify_protection_started(decision.reason)
                    self._protection_notified = True

            elif action == ProtectionAction.DIM:
                self._overlay.hide()
                opacity = decision.dim_opacity if decision.dim_opacity > 0 else 0.55
                self._screen.set_dim(opacity, click_through=decision.click_through)
                if decision.state == ProtectionState.PROTECTION_ACTIVE and not self._protection_notified:
                    self._windows.notify_protection_started(decision.reason)
                    self._protection_notified = True

            elif action == ProtectionAction.NOTIFY:
                self._overlay.hide()
                self._screen.clear()
                if self._on_notify is not None:
                    self._on_notify(decision.reason, decision.warning_message)

            else:  # NONE
                self._overlay.hide()
                self._screen.clear()
                if self._protection_notified:
                    self._windows.notify_protection_recovered()
                    self._protection_notified = False

            self._last_action = action
        except Exception as exc:
            logger.exception("ActionManager failed safely while applying %s: %s", action.value, exc)

    def clear_all_visuals(self) -> None:
        """Immediate visual recovery clearing overlay and dim screens."""
        try:
            self._overlay.hide()
        except Exception as exc:
            logger.debug("Error hiding overlay: %s", exc)
        try:
            self._screen.clear()
        except Exception as exc:
            logger.debug("Error clearing dim: %s", exc)
        if self._protection_notified:
            self._windows.notify_protection_recovered()
            self._protection_notified = False
        self._last_action = ProtectionAction.NONE

    def safe_shutdown(self) -> None:
        """Guaranteed cleanup ensuring no lingering overlay or dimmer can ever trap the user."""
        self.clear_all_visuals()
        try:
            self._overlay.dispose()
        except Exception as exc:
            logger.debug("Error disposing overlay: %s", exc)
        try:
            self._screen.dispose()
        except Exception as exc:
            logger.debug("Error disposing screen controller: %s", exc)
        logger.info("ActionManager safe_shutdown completed")
