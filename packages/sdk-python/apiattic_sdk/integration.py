"""One-line installation of APIAttic into a FastAPI application.

    from apiattic_sdk.integration import install
    install(app)

That call attaches the observing middleware, creates the aggregation buffer,
and starts the background flusher.

What is captured: query parameters (including sparse fieldsets) as request
signals, and response bodies as response signals.

What is NOT captured: request-body signals. Consuming the request stream inside
BaseHTTPMiddleware can leave the endpoint with an empty body, so rather than
ship something that works most of the time, request-body capture is deferred
until the middleware is rewritten as pure ASGI.
"""

import atexit
import json
import logging
import os
from dataclasses import dataclass

from fastapi import FastAPI, Request
from starlette.responses import Response
from starlette.routing import Match

from apiattic_sdk.buffer import UsageBuffer
from apiattic_sdk.flusher import Flusher, HttpTransport
from apiattic_sdk.signals import build_signals

logger = logging.getLogger("apiattic.sdk")

DEFAULT_IGNORED_ROUTES = frozenset(
    {"/health", "/docs", "/redoc", "/openapi.json", "/favicon.ico"}
)
MAX_CAPTURED_BODY_BYTES = 1_000_000


@dataclass
class Installation:
    """Handle to the running SDK, so tests and shutdown can reach it."""

    buffer: UsageBuffer
    flusher: Flusher


def resolve_route_template(app: FastAPI, path: str, method: str) -> str:
    """Return the matching route template, or the concrete path if none match."""
    probe = {
        "type": "http",
        "path": path,
        "method": method,
        "headers": [],
        "root_path": "",
        "path_params": {},
    }
    for route in app.routes:
        match, _ = route.matches(probe)
        if match == Match.FULL:
            return route.path
    return path


def install(
    app: FastAPI,
    api_key: str | None = None,
    collector_url: str | None = None,
    sample_rate: float | None = None,
    flush_interval: float = 5.0,
    transport=None,
    blocked_keys: frozenset = frozenset(),
    ignored_routes: frozenset = DEFAULT_IGNORED_ROUTES,
    start: bool = True,
) -> Installation:
    """Attach APIAttic to a FastAPI app and return a handle to it."""
    api_key = api_key or os.getenv("APIATTIC_API_KEY", "")
    collector_url = collector_url or os.getenv(
        "APIATTIC_COLLECTOR_URL", "http://127.0.0.1:8000"
    )
    if sample_rate is None:
        sample_rate = float(os.getenv("APIATTIC_SAMPLE_RATE", "1.0"))

    buffer = UsageBuffer(sample_rate=sample_rate)
    if transport is None:
        transport = HttpTransport(
            url=f"{collector_url.rstrip('/')}/v1/ingest", api_key=api_key
        )
    flusher = Flusher(buffer, transport, interval=flush_interval)

    @app.middleware("http")
    async def apiattic_observe(request: Request, call_next):
        response = await call_next(request)

        # The response stream can only be read once, so catch it and rebuild.
        chunks = []
        async for chunk in response.body_iterator:
            chunks.append(chunk)
        body = b"".join(chunks)

        rebuilt = Response(
            content=body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )

        try:
            _observe(app, request, response, body, buffer, blocked_keys, ignored_routes)
        except Exception:
            # Fail open. Observation must never affect the response.
            logger.exception("apiattic observation failed; response unaffected")

        return rebuilt

    if start:
        flusher.start()
        atexit.register(flusher.stop)

    logger.info(
        "apiattic installed: collector=%s sample_rate=%s interval=%ss",
        collector_url,
        sample_rate,
        flush_interval,
    )
    return Installation(buffer=buffer, flusher=flusher)


def _observe(
    app, request, response, body, buffer, blocked_keys, ignored_routes
) -> None:
    """Turn one completed request into signals and record them."""
    if request.url.path in ignored_routes:
        return
    if response.status_code >= 400:
        # Only successful responses count as usage.
        return

    route = resolve_route_template(app, request.url.path, request.method)
    if route in ignored_routes:
        return

    payload = None
    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type and 0 < len(body) <= MAX_CAPTURED_BODY_BYTES:
        try:
            payload = json.loads(body)
        except ValueError:
            payload = None

    signal_set = build_signals(
        client_id=request.headers.get("X-Client-Id"),
        method=request.method,
        route=route,
        query_params=dict(request.query_params),
        response_body=payload,
        blocked_keys=blocked_keys,
    )
    buffer.record_request(signal_set.signals)
