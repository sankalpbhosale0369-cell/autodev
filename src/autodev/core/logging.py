"""Structured logging configuration.

Provides a single ``setup_logging`` entry-point that should be called once
during application startup.  Uses stdlib ``logging`` so every third-party
library that logs through the standard hierarchy is captured.
"""

from __future__ import annotations

import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    """Configure the root logger with a human-readable console format.

    Parameters
    ----------
    level:
        Minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    """
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d — %(message)s"
    logging.basicConfig(
        level=level.upper(),
        format=log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
    # Silence excessively chatty libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
