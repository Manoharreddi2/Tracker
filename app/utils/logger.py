"""Structured logging configuration."""

import logging
import sys
import os
from datetime import datetime

from app.config import get_settings

settings = get_settings()


def setup_logger(name: str = "jobtracker") -> logging.Logger:
    """Create and configure a logger with file + console handlers."""

    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

    # ── Console handler ─────────────────────────────────────
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console_fmt = logging.Formatter(
        "\033[36m%(asctime)s\033[0m │ %(levelname)-8s │ %(name)-18s │ %(message)s",
        datefmt="%H:%M:%S",
    )
    console.setFormatter(console_fmt)
    logger.addHandler(console)

    # ── File handler ────────────────────────────────────────
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "..", "logs")
    os.makedirs(log_dir, exist_ok=True)

    today = datetime.now().strftime("%Y-%m-%d")
    file_handler = logging.FileHandler(
        os.path.join(log_dir, f"tracker_{today}.log"), encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)-18s | %(funcName)s:%(lineno)d | %(message)s"
    )
    file_handler.setFormatter(file_fmt)
    logger.addHandler(file_handler)

    return logger


# Module-level logger
logger = setup_logger()
