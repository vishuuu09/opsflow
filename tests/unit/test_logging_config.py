"""Unit tests for structured logging configuration."""

import json
import logging

import pytest

from app.core.logging_config import JsonFormatter, configure_logging


def test_json_formatter_includes_standard_and_structured_fields():
    record = logging.LogRecord(
        name="opsflow.api",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="HTTP request completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    record.status_code = 200
    record.duration_ms = 12.5

    payload = json.loads(JsonFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "opsflow.api"
    assert payload["message"] == "HTTP request completed"
    assert payload["request_id"] == "req-123"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 12.5
    assert payload["timestamp"].endswith("+00:00")


def test_json_formatter_serializes_non_json_extra_values():
    record = logging.LogRecord(
        name="opsflow.api",
        level=logging.WARNING,
        pathname=__file__,
        lineno=20,
        msg="Warning event",
        args=(),
        exc_info=None,
    )
    record.context = object()

    payload = json.loads(JsonFormatter().format(record))

    assert isinstance(payload["context"], str)


@pytest.mark.parametrize("level", ["TRACE", "VERBOSE", ""])
def test_configure_logging_rejects_unsupported_level(level):
    with pytest.raises(ValueError, match="Unsupported log level"):
        configure_logging(level, "json")


def test_configure_logging_rejects_unsupported_format():
    with pytest.raises(ValueError, match="Unsupported log format"):
        configure_logging("INFO", "xml")
