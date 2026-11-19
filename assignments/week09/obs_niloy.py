"""Observability layer for the MuPix documentation assistant pipeline.

This module provides structured JSON logging for every tool call in the
project pipeline (Assignment 10). It has two public pieces:

``configure_logging(log_path)``
    Installs a JSON formatter on the root logger so that every record is
    emitted as one JSON object per line, both to a log file and to stderr.

``@logged_tool``
    A decorator applied to each pipeline tool call. It records the call's
    name, its sanitized input arguments, a summary of its output, how long
    it took in milliseconds, and whether it succeeded or raised.

Each emitted log line carries the fields required by the assignment:

    timestamp        ISO-8601 UTC time at which the call completed
    tool             the decorated function's name
    arguments        input arguments, with any secret-looking value redacted
    output_summary   first 200 characters, or a small structured dict
    elapsed_ms       wall-clock duration of the call, in milliseconds
    status           "success" or "failure"

Usage
-----
    from obs_niloy import configure_logging, logged_tool

    configure_logging(Path("../week10/logs/pipeline_run.jsonl"))

    @logged_tool
    def fetch_arxiv_raw(...):
        ...

Author: Nafis Niloy — PHYS 7440, Assignment 10
"""

from __future__ import annotations

import functools
import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------

# Argument names whose values must never reach the log file. The pipeline
# itself needs no credentials (the arXiv API is open), but the pipeline will
# grow an LLM client in Week 11, so the sanitizer is in place from the start.
SECRET_KEY_PATTERN = re.compile(
    r"(api[_-]?key|secret|token|password|authorization|bearer)",
    re.IGNORECASE,
)

# Values that look like credentials regardless of the argument name.
SECRET_VALUE_PATTERN = re.compile(
    r"\b(sk-[A-Za-z0-9_\-]{8,}|ghp_[A-Za-z0-9]{8,}|Bearer\s+\S+)",
)

REDACTED = "<redacted>"

MAX_SUMMARY_CHARS = 200


def _redact(name: str, value: Any) -> Any:
    """Return ``value`` with anything credential-like replaced.

    Redaction happens on two grounds: the argument's *name* looks like a
    secret (``api_key``, ``token``), or the argument's *value* matches a
    known credential shape (an ``sk-`` prefixed key, a bearer token).

    Parameters
    ----------
    name : str
        The argument name, used for the name-based check.
    value : Any
        The argument value.

    Returns
    -------
    Any
        Either ``"<redacted>"`` or a JSON-safe rendering of the value.
    """
    if SECRET_KEY_PATTERN.search(name):
        return REDACTED
    if isinstance(value, str) and SECRET_VALUE_PATTERN.search(value):
        return SECRET_VALUE_PATTERN.sub(REDACTED, value)
    return _jsonable(value)


def _jsonable(value: Any) -> Any:
    """Render ``value`` in a form the JSON encoder can handle.

    Large or unserializable objects are reduced to a short descriptor rather
    than dumped in full, so that a log line stays readable.
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        if isinstance(value, str) and len(value) > MAX_SUMMARY_CHARS:
            return value[:MAX_SUMMARY_CHARS] + f"... [{len(value)} chars]"
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (list, tuple)):
        return {"type": type(value).__name__, "length": len(value)}
    if isinstance(value, dict):
        return {"type": "dict", "keys": sorted(value)[:10], "length": len(value)}
    return {"type": type(value).__name__, "repr": repr(value)[:80]}


def _summarize_output(value: Any) -> Any:
    """Build the ``output_summary`` field for a successful call.

    Strings are truncated to the first 200 characters. Collections are
    summarized structurally — their length, and for lists of records the
    keys of the first element — because dumping 430 chunks into a log line
    would defeat the purpose of the log.
    """
    if isinstance(value, str):
        return (
            value[:MAX_SUMMARY_CHARS] + f"... [{len(value)} chars total]"
            if len(value) > MAX_SUMMARY_CHARS
            else value
        )
    if isinstance(value, (list, tuple)):
        summary: dict[str, Any] = {
            "type": type(value).__name__,
            "length": len(value),
        }
        if value and isinstance(value[0], dict):
            summary["record_keys"] = sorted(value[0])
        return summary
    if isinstance(value, dict):
        return {"type": "dict", "length": len(value), "keys": sorted(value)[:10]}
    return _jsonable(value)


# --------------------------------------------------------------------------
# JSON formatter
# --------------------------------------------------------------------------


class JSONFormatter(logging.Formatter):
    """Format every log record as a single line of JSON.

    Records emitted by :func:`logged_tool` already carry the structured
    tool-call fields in ``record.tool_call``; those fields are merged into
    the top level of the JSON object. Ordinary log records (``log.info``
    calls elsewhere in the pipeline) are emitted with the same envelope so
    that one log file can be parsed uniformly.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        tool_call = getattr(record, "tool_call", None)
        if tool_call:
            payload.update(tool_call)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(
    log_path: Path | str,
    level: int = logging.INFO,
    echo_to_console: bool = True,
) -> Path:
    """Install the JSON formatter on the root logger.

    Parameters
    ----------
    log_path : Path or str
        File to append JSON log lines to. Parent directories are created.
    level : int, optional
        Logging level for the root logger.
    echo_to_console : bool, optional
        Also write the same JSON lines to stderr, so a run is visible while
        it happens.

    Returns
    -------
    Path
        The resolved path of the log file, so a caller can record it in a
        provenance document.
    """
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(level)

    # Remove handlers installed by an earlier call or by basicConfig, so
    # re-running in the same interpreter does not duplicate every line.
    for handler in list(root.handlers):
        root.removeHandler(handler)

    formatter = JSONFormatter()

    file_handler = logging.FileHandler(log_path, mode="a", encoding="utf-8")
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    if echo_to_console:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        root.addHandler(stream_handler)

    return log_path.resolve()


# --------------------------------------------------------------------------
# The decorator
# --------------------------------------------------------------------------


def logged_tool(func):
    """Wrap a pipeline tool call so that it emits a structured log entry.

    The wrapped function behaves exactly as before — the same return value,
    and any exception is re-raised after being logged. The only effect is
    that one JSON line is written per call, recording the tool name, its
    sanitized arguments, an output summary, the elapsed time in
    milliseconds, and whether the call succeeded.

    Failures are logged at ERROR with ``status="failure"`` and the exception
    type and message, then re-raised so that the pipeline's existing retry
    and error handling are unaffected.
    """
    log = logging.getLogger(func.__module__)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        bound: dict[str, Any] = {}
        arg_names = func.__code__.co_varnames[: func.__code__.co_argcount]
        for name, value in zip(arg_names, args):
            bound[name] = _redact(name, value)
        for name, value in kwargs.items():
            bound[name] = _redact(name, value)

        start = time.perf_counter()
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            log.error(
                "tool call failed: %s",
                func.__name__,
                extra={
                    "tool_call": {
                        "tool": func.__name__,
                        "arguments": bound,
                        "output_summary": {
                            "error_type": type(exc).__name__,
                            "error": str(exc)[:MAX_SUMMARY_CHARS],
                        },
                        "elapsed_ms": elapsed_ms,
                        "status": "failure",
                    }
                },
            )
            raise

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        log.info(
            "tool call: %s",
            func.__name__,
            extra={
                "tool_call": {
                    "tool": func.__name__,
                    "arguments": bound,
                    "output_summary": _summarize_output(result),
                    "elapsed_ms": elapsed_ms,
                    "status": "success",
                }
            },
        )
        return result

    return wrapper
