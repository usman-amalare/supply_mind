"""JSON logs. Query strings are not logged. Responses never include tracebacks."""

from __future__ import annotations

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
job_id_var: ContextVar[str] = ContextVar("job_id", default="-")


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
            "job_id": job_id_var.get(),
        }
        duration_ms = getattr(record, "duration_ms", None)
        if isinstance(duration_ms, int):
            payload["duration_ms"] = max(0, duration_ms)
        http_status = getattr(record, "http_status", None)
        if isinstance(http_status, int):
            payload["http_status"] = http_status
        http_method = getattr(record, "http_method", None)
        if isinstance(http_method, str) and http_method:
            payload["http_method"] = http_method
        http_path = getattr(record, "http_path", None)
        if isinstance(http_path, str) and http_path:
            payload["http_path"] = http_path
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str) -> None:
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root.handlers = [handler]
