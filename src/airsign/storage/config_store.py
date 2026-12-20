"""Unified atomic JSON configuration store combining Vision, Privacy, Protection, Hotkey, and UI settings."""

from __future__ import annotations

import json
import logging
import os
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from airsign.core.config import VisionConfig
from airsign.core.enums import (
    AppPolicyMode,
    OverlayStyle,
    ProtectionAction,
)
from airsign.core.paths import get_config_path
from airsign.core.protection_types import (
    DimConfig,
    HotkeyConfig,
    OverlayConfig,
    PrivacyEngineConfig,
    WindowPolicyConfig,
)

logger = logging.getLogger("airsign.storage.config_store")


@dataclass(frozen=True, slots=True)
class GeneralConfig:
    auto_arm_on_startup: bool = True
    minimize_to_tray_on_close: bool = True
    notifications_enabled: bool = True
    launch_at_startup: bool = False
    hide_preview_by_default: bool = False
    overlay_enabled: bool = True
    dimming_enabled: bool = True
    retention_days: int = 30
    privacy_lock_action: str = "overlay"  # "overlay" | "dim"


@dataclass(frozen=True, slots=True)
class AppConfig:
    schema_version: int = 1
    vision: VisionConfig = field(default_factory=VisionConfig)
    privacy: PrivacyEngineConfig = field(default_factory=PrivacyEngineConfig)
    overlay: OverlayConfig = field(default_factory=OverlayConfig)
    dim: DimConfig = field(default_factory=DimConfig)
    window_policy: WindowPolicyConfig = field(default_factory=WindowPolicyConfig)
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)
    general: GeneralConfig = field(default_factory=GeneralConfig)

    def to_dict(self) -> dict[str, Any]:
        priv = asdict(self.privacy)
        for key in (
            "action_suspicious",
            "action_extra_face",
            "action_primary_missing",
            "action_looking_away",
            "action_palm_gesture",
            "action_manual_protect",
        ):
            priv[key] = getattr(self.privacy, key).value

        ov = asdict(self.overlay)
        ov["style"] = self.overlay.style.value

        wp = asdict(self.window_policy)
        wp["mode"] = self.window_policy.mode.value
        wp["protected_apps"] = list(self.window_policy.protected_apps)
        wp["excluded_apps"] = list(self.window_policy.excluded_apps)

        return {
            "schema_version": self.schema_version,
            "vision": self.vision.to_dict(),
            "privacy": priv,
            "overlay": ov,
            "dim": asdict(self.dim),
            "window_policy": wp,
            "hotkeys": asdict(self.hotkeys),
            "general": asdict(self.general),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        def _pick(section: dict[str, Any], dc_cls: type[Any]) -> dict[str, Any]:
            allowed = dc_cls.__dataclass_fields__.keys()
            return {k: v for k, v in section.items() if k in allowed}

        # Support loading Phase 2 standalone VisionConfig files seamlessly
        if "vision" in data:
            vision = VisionConfig.from_dict(data.get("vision", {}))
        elif "camera" in data or "calibration" in data:
            vision = VisionConfig.from_dict(data)
        else:
            vision = VisionConfig()

        priv_d = _pick(data.get("privacy", {}), PrivacyEngineConfig)
        for key in (
            "action_suspicious",
            "action_extra_face",
            "action_primary_missing",
            "action_looking_away",
            "action_palm_gesture",
            "action_manual_protect",
        ):
            if key in priv_d:
                priv_d[key] = ProtectionAction(priv_d[key])

        ov_d = _pick(data.get("overlay", {}), OverlayConfig)
        if "style" in ov_d:
            ov_d["style"] = OverlayStyle(ov_d["style"])

        dim_d = _pick(data.get("dim", {}), DimConfig)

        wp_d = _pick(data.get("window_policy", {}), WindowPolicyConfig)
        if "mode" in wp_d:
            wp_d["mode"] = AppPolicyMode(wp_d["mode"])
        if "protected_apps" in wp_d:
            wp_d["protected_apps"] = tuple(str(x).lower().strip() for x in wp_d["protected_apps"] if str(x).strip())
        if "excluded_apps" in wp_d:
            wp_d["excluded_apps"] = tuple(str(x).lower().strip() for x in wp_d["excluded_apps"] if str(x).strip())

        hk_d = _pick(data.get("hotkeys", {}), HotkeyConfig)
        gen_d = _pick(data.get("general", {}), GeneralConfig)

        # Security / integrity bounds clamping against tampered or corrupted config files
        def _clamp(val: float, lo: float, hi: float) -> float:
            return max(lo, min(hi, float(val)))

        if "suspicious_threshold" in priv_d:
            priv_d["suspicious_threshold"] = _clamp(priv_d["suspicious_threshold"], 5.0, 95.0)
        if "protect_threshold" in priv_d:
            priv_d["protect_threshold"] = _clamp(priv_d["protect_threshold"], 10.0, 100.0)
        if "recovery_score_threshold" in priv_d:
            priv_d["recovery_score_threshold"] = _clamp(priv_d["recovery_score_threshold"], 0.0, 80.0)
        if "extra_face_persist_s" in priv_d:
            priv_d["extra_face_persist_s"] = _clamp(priv_d["extra_face_persist_s"], 0.0, 10.0)
        if "recovery_hold_s" in priv_d:
            priv_d["recovery_hold_s"] = _clamp(priv_d["recovery_hold_s"], 0.1, 30.0)
        if "auto_lock_after_s" in priv_d:
            priv_d["auto_lock_after_s"] = _clamp(priv_d["auto_lock_after_s"], 5.0, 600.0)
        if "active_opacity" in dim_d:
            dim_d["active_opacity"] = _clamp(dim_d["active_opacity"], 0.15, 0.95)
        if "suspicious_opacity" in dim_d:
            dim_d["suspicious_opacity"] = _clamp(dim_d["suspicious_opacity"], 0.15, 0.95)
        if "retention_days" in gen_d:
            gen_d["retention_days"] = max(0, min(3650, int(gen_d["retention_days"])))

        return cls(
            schema_version=int(data.get("schema_version", 1)),
            vision=vision,
            privacy=PrivacyEngineConfig(**priv_d),
            overlay=OverlayConfig(**ov_d),
            dim=DimConfig(**dim_d),
            window_policy=WindowPolicyConfig(**wp_d),
            hotkeys=HotkeyConfig(**hk_d),
            general=GeneralConfig(**gen_d),
        )


class ConfigStore:
    """Atomic read/write/backup store for AppConfig."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path if path is not None else get_config_path()
        self._bak_path = self._path.with_suffix(self._path.suffix + ".bak")

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> AppConfig:
        for candidate in (self._path, self._bak_path):
            if not candidate.exists():
                continue
            try:
                raw = json.loads(candidate.read_text(encoding="utf-8"))
                cfg = AppConfig.from_dict(raw)
                if candidate == self._bak_path:
                    logger.warning("Recovered configuration from backup %s", self._bak_path.name)
                return cfg
            except Exception as exc:
                logger.warning("Failed to load config from %s: %s", candidate.name, exc)
        return AppConfig()

    def save(self, cfg: AppConfig) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".json.tmp")
        payload = json.dumps(cfg.to_dict(), indent=2)
        with tmp.open("w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        if self._path.exists():
            try:
                shutil.copy2(self._path, self._bak_path)
            except Exception as exc:
                logger.debug("Backup copy skipped: %s", exc)
        tmp.replace(self._path)
