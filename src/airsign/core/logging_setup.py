"""Rotating file + console logging setup with user-path redaction."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from airsign.core.paths import get_logs_dir, redact_user_path


class _RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact_user_path(super().format(record))


def configure_logging(
    level: str = "INFO",
    *,
    log_to_file: bool = True,
    log_dir: Path | None = None,
) -> logging.Logger:
    """Configure root 'airsign' logger idempotently."""
    logger = logging.getLogger("airsign")
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)

    if logger.handlers:
        for handler in logger.handlers:
            handler.setLevel(numeric_level)
        return logger

    fmt = _RedactingFormatter(
        fmt="%(asctime)s | %(levelname)-7s | %(threadName)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setLevel(numeric_level)
    console.setFormatter(fmt)
    logger.addHandler(console)

    if log_to_file:
        target_dir = log_dir if log_dir is not None else get_logs_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            target_dir / "airsign.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=4,
            encoding="utf-8",
        )
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger
