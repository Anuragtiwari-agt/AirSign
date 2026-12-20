"""Foreground window policy evaluator & extensible application-specific protection architecture.

Honest architectural design:
  AirSign does NOT claim a universal API to pause, hide, or blur arbitrary
  third-party Windows applications (Electron apps, games, UWP, PDF viewers).
  Default safe protection uses the global fullscreen privacy overlay.
  Optional app-specific adapters may be registered cleanly for apps that expose
  safe, documented automation hooks.
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from ctypes import wintypes
from typing import Protocol

from airsign.core.enums import AppPolicyDecision, AppPolicyMode, ThreatReason
from airsign.core.protection_types import ActiveAppInfo, WindowPolicyConfig

logger = logging.getLogger("airsign.protection.window_controller")

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class ForegroundWindowProbe(Protocol):
    def get_active_app(self) -> ActiveAppInfo | None: ...


class AppProtectionAdapter(Protocol):
    """Optional safe extension point for application-specific privacy actions."""

    @property
    def target_processes(self) -> frozenset[str]: ...

    def on_protect(self, app: ActiveAppInfo, reason: ThreatReason) -> bool: ...

    def on_recover(self, app: ActiveAppInfo) -> None: ...


class GlobalOverlayAppAdapter:
    """Safe default adapter: delegates protection to AirSign's global fullscreen overlay."""

    @property
    def target_processes(self) -> frozenset[str]:
        return frozenset({"*"})

    def on_protect(self, app: ActiveAppInfo, reason: ThreatReason) -> bool:
        logger.debug("Using safe global overlay protection for active app '%s' (reason=%s)", app.process_name, reason.value)
        return True

    def on_recover(self, app: ActiveAppInfo) -> None:
        logger.debug("Recovered from global overlay protection for '%s'", app.process_name)


class WindowsForegroundProbe:
    """Queries foreground executable basename using least-privilege Win32 APIs (no Admin required)."""

    def get_active_app(self) -> ActiveAppInfo | None:
        if sys.platform != "win32":
            return None
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        try:
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return None

            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return None

            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            process_name = "unknown.exe"
            if handle:
                try:
                    buf_len = wintypes.DWORD(512)
                    buf = ctypes.create_unicode_buffer(buf_len.value)
                    if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(buf_len)):
                        process_name = os.path.basename(buf.value).lower()
                finally:
                    kernel32.CloseHandle(handle)

            return ActiveAppInfo(
                process_name=process_name,
                pid=int(pid.value),
                hwnd=int(hwnd),
                window_title="",  # intentionally omitted by default for privacy
            )
        except Exception as exc:
            logger.debug("Foreground window query failed: %s", exc)
            return None


class WindowController:
    """Evaluates active foreground app policy and dispatches optional safe app adapters."""

    def __init__(
        self,
        config: WindowPolicyConfig | None = None,
        *,
        probe: ForegroundWindowProbe | None = None,
    ) -> None:
        self._cfg = config if config is not None else WindowPolicyConfig()
        self._probe: ForegroundWindowProbe = probe if probe is not None else WindowsForegroundProbe()
        self._adapters: list[AppProtectionAdapter] = []
        self._default_adapter = GlobalOverlayAppAdapter()
        self._protected_set: set[str] = {p.lower() for p in self._cfg.protected_apps}
        self._excluded_set: set[str] = {p.lower() for p in self._cfg.excluded_apps}

    def update_config(self, config: WindowPolicyConfig) -> None:
        self._cfg = config
        self._protected_set = {p.lower() for p in config.protected_apps}
        self._excluded_set = {p.lower() for p in config.excluded_apps}

    def register_adapter(self, adapter: AppProtectionAdapter) -> None:
        """Register an optional app-specific protection adapter (no process killing/injection)."""
        self._adapters.append(adapter)

    def get_active_app(self) -> ActiveAppInfo | None:
        return self._probe.get_active_app()

    def evaluate_policy(self, app: ActiveAppInfo | None = None) -> tuple[AppPolicyDecision, ActiveAppInfo | None]:
        active = app if app is not None else self.get_active_app()
        if active is None:
            return AppPolicyDecision.NORMAL, None

        proc = active.process_name.lower()
        if proc in self._excluded_set:
            return AppPolicyDecision.EXCLUDED, active

        if self._cfg.mode == AppPolicyMode.PAUSE_ON_EXCLUDED_APPS:
            if proc in self._protected_set:
                return AppPolicyDecision.PROTECTED_STRICT, active
            return AppPolicyDecision.NORMAL, active

        if self._cfg.mode == AppPolicyMode.ONLY_PROTECTED_APPS:
            if proc in self._protected_set:
                return AppPolicyDecision.PROTECTED_STRICT, active
            return AppPolicyDecision.OUT_OF_SCOPE, active

        # AppPolicyMode.ALWAYS
        if proc in self._protected_set:
            return AppPolicyDecision.PROTECTED_STRICT, active
        return AppPolicyDecision.NORMAL, active

    def notify_protection_started(self, reason: ThreatReason) -> list[str]:
        """Run matching safe app-specific adapters (always falls back cleanly to global overlay)."""
        active = self.get_active_app()
        if active is None:
            return []
        handled_by: list[str] = []
        proc = active.process_name.lower()
        for adapter in self._adapters:
            if proc in adapter.target_processes:
                try:
                    if adapter.on_protect(active, reason):
                        handled_by.append(type(adapter).__name__)
                except Exception as exc:
                    logger.warning("App adapter %s failed safely: %s", type(adapter).__name__, exc)
        if not handled_by:
            self._default_adapter.on_protect(active, reason)
            handled_by.append(type(self._default_adapter).__name__)
        return handled_by

    def notify_protection_recovered(self) -> None:
        active = self.get_active_app()
        if active is None:
            return
        proc = active.process_name.lower()
        for adapter in self._adapters:
            if proc in adapter.target_processes:
                try:
                    adapter.on_recover(active)
                except Exception as exc:
                    logger.debug("App adapter %s recovery error: %s", type(adapter).__name__, exc)
        self._default_adapter.on_recover(active)
