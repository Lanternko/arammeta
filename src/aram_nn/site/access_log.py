"""Keep route-level Uvicorn diagnostics without persisting client identifiers."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI


@contextmanager
def private_access_log(app: FastAPI) -> Iterator[None]:
    """Replace addresses and raw request targets before Uvicorn formats them."""
    routes = tuple(
        (route.path_regex, route.path) for route in app.routes if hasattr(route, "path_regex")
    )

    def redact(record: logging.LogRecord) -> bool:
        # An unfamiliar record shape could contain a raw URL.
        args = record.args
        if not isinstance(args, tuple) or len(args) != 5 or record.exc_info or record.stack_info:
            return False
        _, method, target, version, status = args
        if not isinstance(target, str) or not isinstance(status, int):
            return False
        path = target.partition("?")[0]
        template = next((name for pattern, name in routes if pattern.fullmatch(path)), "/unmatched")
        if method not in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            method = "OTHER"
        if version not in ("1.0", "1.1", "2", "3"):
            version = "-"
        stamp = datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds")
        # AccessFormatter expects (client_addr, method, full_path, http_version, status_code).
        record.msg = '%s - "%s %s HTTP/%s" %d'
        record.args = (stamp, method, template, version, status)
        return True

    def skip_websocket_access(record: logging.LogRecord) -> bool:
        # These HTTP-only APIs have no WebSocket routes. Uvicorn logs rejected
        # upgrades, including the raw address and query, on its error logger.
        return not (isinstance(record.msg, str) and record.msg.startswith('%s - "WebSocket '))

    logger = logging.getLogger("uvicorn.access")
    errors = logging.getLogger("uvicorn.error")
    logger.addFilter(redact)
    errors.addFilter(skip_websocket_access)
    try:
        yield
    finally:
        errors.removeFilter(skip_websocket_access)
        logger.removeFilter(redact)
