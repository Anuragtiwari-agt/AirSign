"""Canonical enumerations shared across all AirSign subsystems."""

from __future__ import annotations

from enum import StrEnum


class CameraState(StrEnum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    ACTIVE = "ACTIVE"
    RECONNECTING = "RECONNECTING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"


class FrameQuality(StrEnum):
    OK = "OK"
    DARK_OR_COVERED = "DARK_OR_COVERED"
    OVEREXPOSED = "OVEREXPOSED"
    FLAT_SIGNAL = "FLAT_SIGNAL"
    LOW_CONTRAST = "LOW_CONTRAST"
    FROZEN = "FROZEN"


class GazeDirection(StrEnum):
    """Screen-relative head/gaze classification states.

    Note: Standard consumer webcams cannot guarantee precise screen fixation.
    These states represent smoothed head orientation combined with optional
    normalized iris displacement relative to the user's calibrated baseline.
    """

    LOOKING_AT_SCREEN = "LOOKING_AT_SCREEN"
    LOOKING_LEFT = "LOOKING_LEFT"
    LOOKING_RIGHT = "LOOKING_RIGHT"
    LOOKING_UP = "LOOKING_UP"
    LOOKING_DOWN = "LOOKING_DOWN"
    FACE_NOT_VISIBLE = "FACE_NOT_VISIBLE"
    UNCERTAIN = "UNCERTAIN"


class GestureType(StrEnum):
    NONE = "NONE"
    OPEN_PALM = "OPEN_PALM"
    TWO_FINGERS = "TWO_FINGERS"
    THUMBS_UP = "THUMBS_UP"
    CLOSED_FIST = "CLOSED_FIST"
    HAND_WAVE = "HAND_WAVE"


class FaceEventKind(StrEnum):
    ENTER = "ENTER"
    EXIT = "EXIT"


class ObserverViewingLikelihood(StrEnum):
    """Coarse orientation-based estimate of potential screen viewing.

    Never represents proof that another person can read the monitor.
    """

    UNKNOWN = "UNKNOWN"
    LOW = "LOW"
    MODERATE = "MODERATE"
    ELEVATED = "ELEVATED"


class PowerProfile(StrEnum):
    ECO = "eco"
    BALANCED = "balanced"
    PERFORMANCE = "performance"


class GestureSensitivity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CalibrationStatus(StrEnum):
    NOT_STARTED = "NOT_STARTED"
    WAITING_FOR_SINGLE_FACE = "WAITING_FOR_SINGLE_FACE"
    SAMPLING = "SAMPLING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class LightingCondition(StrEnum):
    OPTIMAL = "OPTIMAL"
    DIM = "DIM"
    DARK = "DARK"
    BRIGHT = "BRIGHT"
    UNEVEN = "UNEVEN"


class PrimaryTrackState(StrEnum):
    UNCALIBRATED = "UNCALIBRATED"
    TRACKED = "TRACKED"
    GRACE = "GRACE"
    LOST = "LOST"


# --- Phase 3: Privacy Protection Engine Enums ---


class ProtectionState(StrEnum):
    """Canonical Phase 3 Privacy Protection Engine states."""

    IDLE = "IDLE"
    MONITORING = "MONITORING"
    SUSPICIOUS = "SUSPICIOUS"
    PROTECTION_ACTIVE = "PROTECTION_ACTIVE"
    RECOVERY_PENDING = "RECOVERY_PENDING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"


class ThreatReason(StrEnum):
    NONE = "NONE"
    EXTRA_FACE = "EXTRA_FACE"
    PRIMARY_MISSING = "PRIMARY_MISSING"
    LOOKING_AWAY = "LOOKING_AWAY"
    PALM_GESTURE = "PALM_GESTURE"
    MANUAL_HOTKEY = "MANUAL_HOTKEY"
    MANUAL_BUTTON = "MANUAL_BUTTON"
    CAMERA_DISCONNECTED = "CAMERA_DISCONNECTED"
    SYSTEM_ERROR = "SYSTEM_ERROR"
    EXCLUDED_APP = "EXCLUDED_APP"


class ProtectionAction(StrEnum):
    NONE = "NONE"
    NOTIFY = "NOTIFY"
    DIM = "DIM"
    OVERLAY = "OVERLAY"
    LOCK_OS = "LOCK_OS"


class AppPolicyMode(StrEnum):
    ALWAYS = "always"
    ONLY_PROTECTED_APPS = "only_protected_apps"
    PAUSE_ON_EXCLUDED_APPS = "pause_on_excluded_apps"


class AppPolicyDecision(StrEnum):
    NORMAL = "NORMAL"
    PROTECTED_STRICT = "PROTECTED_STRICT"
    EXCLUDED = "EXCLUDED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class OverlayStyle(StrEnum):
    FROSTED_NAVY = "frosted_navy"
    MINIMAL_SHIELD = "minimal_shield"
    OPAQUE_BLACK = "opaque_black"


# --- AirSign 2.0: Risk Engine, Protection Levels & Automation Enums ---


class RiskTier(StrEnum):
    """Configurable heuristic risk index bands (NOT calibrated probabilities)."""

    LOW = "LOW"            # default 0-24
    ELEVATED = "ELEVATED"  # default 25-49
    HIGH = "HIGH"          # default 50-74
    CRITICAL = "CRITICAL"  # default 75-100


class ProtectionLevel(StrEnum):
    """AirSign 2.0 tiered protection escalation levels (0-4)."""

    LEVEL_0_MONITORING = "LEVEL_0_MONITORING"
    LEVEL_1_WARNING = "LEVEL_1_WARNING"
    LEVEL_2_DIMMING = "LEVEL_2_DIMMING"
    LEVEL_3_PRIVACY_SHIELD = "LEVEL_3_PRIVACY_SHIELD"
    LEVEL_4_EMERGENCY = "LEVEL_4_EMERGENCY"

    @property
    def numeric(self) -> int:
        return int(self.value.split("_")[1])


class EmergencyAction(StrEnum):
    """Configurable action executed at LEVEL 4 (OS lock requires explicit opt-in)."""

    PRIVACY_SHIELD = "PRIVACY_SHIELD"
    LOCK_WORKSTATION = "LOCK_WORKSTATION"


class AutomationMode(StrEnum):
    """Smart automation privacy modes."""

    WORK = "WORK"
    STRICT = "STRICT"
    MEETING = "MEETING"
    PRESENTATION = "PRESENTATION"
    MAXIMUM_PRIVACY = "MAXIMUM_PRIVACY"
    CUSTOM = "CUSTOM"

