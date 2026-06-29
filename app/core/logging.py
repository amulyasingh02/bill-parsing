from __future__ import annotations

import logging
import sys
from typing import Any

try:
    from pythonjsonlogger.json import JsonFormatter
except ImportError:  # pragma: no cover - compatibility with older releases
    from pythonjsonlogger.jsonlogger import JsonFormatter


DEFAULT_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configure_logging(
    *,
    level: str = "INFO",
    json_logs: bool = True,
) -> None:
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(normalize_log_level(level))

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(normalize_log_level(level))

    if json_logs:
        formatter: logging.Formatter = JsonFormatter(
            DEFAULT_LOG_FORMAT,
            rename_fields={
                "asctime": "timestamp",
                "levelname": "level",
            },
        )
    else:
        formatter = logging.Formatter(DEFAULT_LOG_FORMAT)

    handler.setFormatter(formatter)
    root_logger.addHandler(handler)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(logger_name)
        logger.handlers.clear()
        logger.propagate = True


def normalize_log_level(level: str | int) -> int:
    if isinstance(level, int):
        return level

    normalized = level.strip().upper()
    parsed_level = logging.getLevelName(normalized)

    if isinstance(parsed_level, int):
        return parsed_level

    return logging.INFO


def bind_request_log_extra(
    *,
    request_id: str,
    method: str,
    path: str,
    status_code: int,
    duration_seconds: float,
) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "method": method,
        "path": path,
        "status_code": status_code,
        "duration_seconds": duration_seconds,
    }
