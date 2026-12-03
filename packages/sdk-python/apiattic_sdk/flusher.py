"""Drain the usage buffer in the background and deliver it to a collector.

Three guarantees, in priority order:

1. The host API is never slowed down or broken by monitoring. Delivery happens
   on a background daemon thread, and nothing here raises into the request path.
2. Memory stays bounded. If delivery fails, batches are dropped rather than
   accumulated for ever.
3. Loss is counted, never silent. Dropped rows are tallied and logged.

Retries re-send the same batch id, so the collector can recognise and ignore a
duplicate. Delivery is at-least-once; idempotency lives on the receiving side.
"""

import logging
import threading
import uuid
from dataclasses import dataclass, field

logger = logging.getLogger("apiattic.sdk.flusher")

DEFAULT_INTERVAL_SECONDS = 5.0
DEFAULT_MAX_BATCH_ROWS = 500
DEFAULT_MAX_ATTEMPTS = 2


class TransportError(Exception):
    """Raised by a transport when a batch could not be delivered."""


@dataclass
class FlushResult:
    """What one flush achieved."""

    batches: int = 0
    rows_sent: int = 0
    rows_dropped: int = 0
    attempts: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


class Flusher:
    """Periodically drains a UsageBuffer and hands batches to a transport."""

    def __init__(
        self,
        buffer,
        transport,
        interval: float = DEFAULT_INTERVAL_SECONDS,
        max_batch_rows: int = DEFAULT_MAX_BATCH_ROWS,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> None:
        self._buffer = buffer
        self._transport = transport
        self._interval = interval
        self._max_batch_rows = max_batch_rows
        self._max_attempts = max_attempts

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self.total_rows_sent = 0
        self.total_rows_dropped = 0
        self.total_batches = 0

    def flush_once(self) -> FlushResult:
        """Drain the buffer and deliver it. Never raises."""
        result = FlushResult()

        try:
            rows = self._buffer.drain()
        except Exception as exc:  # a broken buffer must not break the host
            logger.exception("could not drain usage buffer")
            result.errors.append(str(exc))
            return result

        if not rows:
            return result

        for start in range(0, len(rows), self._max_batch_rows):
            chunk = rows[start : start + self._max_batch_rows]
            batch = {"batch_id": uuid.uuid4().hex, "rows": chunk}
            result.batches += 1
            self.total_batches += 1

            delivered = False
            last_error = "unknown error"

            for attempt in range(1, self._max_attempts + 1):
                result.attempts += 1
                try:
                    self._transport(batch)
                    delivered = True
                    break
                except Exception as exc:
                    last_error = str(exc)
                    logger.warning(
                        "flush attempt %s/%s failed for batch %s: %s",
                        attempt,
                        self._max_attempts,
                        batch["batch_id"],
                        exc,
                    )

            if delivered:
                result.rows_sent += len(chunk)
                self.total_rows_sent += len(chunk)
            else:
                result.rows_dropped += len(chunk)
                self.total_rows_dropped += len(chunk)
                result.errors.append(last_error)
                logger.error(
                    "dropping batch %s with %s rows after %s attempts",
                    batch["batch_id"],
                    len(chunk),
                    self._max_attempts,
                )

        return result

    def start(self) -> None:
        """Begin flushing in the background."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="apiattic-flusher", daemon=True
        )
        self._thread.start()

    def _run(self) -> None:
        # Event.wait returns True when stop() is called, False on timeout.
        # Using it instead of sleep() makes shutdown immediate.
        while not self._stop_event.wait(self._interval):
            self.flush_once()

    def stop(self, timeout: float = 5.0) -> FlushResult:
        """Stop the background thread and flush whatever is left."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None
        return self.flush_once()


class HttpTransport:
    """Deliver batches to the collector over HTTP.

    Not yet exercised against a real collector — the collector does not exist
    until Task 12. Task 13 is where this is verified end to end. Until then it
    is written but unproven, and the record says so.
    """

    def __init__(
        self, url: str, api_key: str, timeout: float = 2.0, client=None
    ) -> None:
        self._url = url
        self._api_key = api_key
        self._timeout = timeout
        self._client = client

    def __call__(self, batch: dict) -> None:
        import httpx

        client = self._client or httpx.Client(timeout=self._timeout)
        response = client.post(
            self._url,
            json=batch,
            headers={"X-API-Key": self._api_key},
            timeout=self._timeout,
        )
        if response.status_code >= 400:
            raise TransportError(
                f"collector returned {response.status_code} for batch {batch['batch_id']}"
            )
