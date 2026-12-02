"""Request-observing middleware for the demo API.

This is a miniature of what the APIAttic SDK will do in Task 8: watch every
request without any endpoint knowing it is being watched.

Safety rule: observation must never break the request. Everything that could
fail is wrapped, and a failure is logged rather than raised.
"""

import logging
import time

from fastapi import FastAPI, Request
from starlette.routing import Match

logger = logging.getLogger("apiattic.demo.access")


def resolve_route_template(app: FastAPI, path: str, method: str) -> str:
    """Return the route template that matches `path`, e.g. /orders/{order_id}.

    Falls back to the concrete path if no route matches, so an unknown URL can
    never raise.
    """
    probe_scope = {
        "type": "http",
        "path": path,
        "method": method,
        "headers": [],
        "root_path": "",
        "path_params": {},
    }
    for route in app.routes:
        match, _ = route.matches(probe_scope)
        if match == Match.FULL:
            return route.path
    return path


def add_request_logging(app: FastAPI) -> None:
    """Attach the observing middleware to `app`."""

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()

        response = await call_next(request)

        duration_ms = (time.perf_counter() - started) * 1000

        try:
            template = resolve_route_template(app, request.url.path, request.method)
            client_id = request.headers.get("X-Client-Id", "unknown")
            logger.info(
                "%s %s status=%s client=%s duration_ms=%.2f",
                request.method,
                template,
                response.status_code,
                client_id,
                duration_ms,
            )
            response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"
        except Exception:
            # Fail open: the request has already succeeded, and a broken
            # observer must never change that.
            logger.exception("request observation failed; response unaffected")

        return response
