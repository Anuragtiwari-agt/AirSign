"""Typed exception hierarchy for AirSign."""

from __future__ import annotations


class AirSignError(Exception):
    """Base error for all AirSign exceptions."""


class ConfigValidationError(AirSignError):
    """Raised when configuration values are invalid or out of bounds."""


class CameraError(AirSignError):
    """Raised for camera discovery, initialization, or capture failures."""


class ModelLoadError(AirSignError):
    """Raised when a MediaPipe model file is missing, corrupted, or fails init."""


class ModelIntegrityError(ModelLoadError):
    """Raised when a model file's SHA-256 digest does not match checksums.json."""


class CalibrationError(AirSignError):
    """Raised when calibration cannot proceed due to invalid state or input."""
