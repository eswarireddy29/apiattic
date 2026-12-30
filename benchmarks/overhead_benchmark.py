"""Measure what the APIAttic middleware costs the request path.

Measured by pairing. An earlier version timed each configuration in its own
block and produced unusable results: the machine drifted more between blocks
than the middleware cost, so a configuration doing strictly less work appeared
slower. Here every round issues one request to each configuration in rotating
order, and each configuration is compared against the baseline request from
the same round. Drift that affects one round affects all arms of it equally.

The SDK is installed with a stub transport and start=False, so no flusher
thread exists and no network call happens. What is measured is the work done
inside the request: consuming the response body, extracting field paths and
recording them.

Requests run in-process, so absolute figures are not real-world latency. The
paired differences are the meaningful output.
"""

import json
import sys
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))

from apiattic_sdk.integration import install  # noqa: E402

ROUNDS = 800
WARMUP = 150
ITEM_COUNTS = [1, 50]
PATH = "/orders/ord_10001"
BASELINE = "no SDK"

CONFIGURATIONS = [
    (BASELINE, None),
    ("SDK, sample 1.0", 1.0),
    ("SDK, sample 0.1", 0.1),
    ("SDK, sample 0.0", 0.0),
]


class NullTransport:
    """Never called: start=False means the flusher never runs."""

    def send(self, *args, **kwargs):
        return None


def make_payload(items: int) -> dict:
    return {
        "id": "ord_10001",
        "status": "shipped",
        "total": 129.95,
        "currency": "GBP",
        "placed_at": "2026-12-30T10:00:00Z",
        "customer": {
            "id": "cus_42",
            "email": "buyer@example.com",
            "name": "A Buyer",
            "address": {
                "line1": "1 Example Road",
                "city": "Townsville",
                "postcode": "AB1 2CD",
                "country": "GB",
            },
        },
        "shipping": {"carrier": "DHL", "tracking": "X1Y2Z3", "eta": "2027-01-04"},
        "items": [
            {
                "sku": f"SKU-{index:04d}",
                "name": "A Thing",
                "quantity": 1,
                "price": 9.99,
                "discount": None,
                "category": "misc",
            }
            for index in range(items)
        ],
    }


def build_app(items: int, sample_rate) -> FastAPI:
    app = FastAPI()
    payload = make_payload(items)

    @app.get("/orders/{order_id}")
    def get_order(order_id: str) -> dict:
        return payload

    if sample_rate is not None:
        install(
            app,
            api_key="benchmark",
            collector_url="http://127.0.0.1:1",
            sample_rate=sample_rate,
            transport=NullTransport(),
            start=False,
        )

    return app


def percentile(values, fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def run_interleaved(items: int):
    clients = {
        label: TestClient(build_app(items, rate)) for label, rate in CONFIGURATIONS
    }
    labels = [label for label, _ in CONFIGURATIONS]

    for _ in range(WARMUP):
        for label in labels:
            clients[label].get(PATH)

    timings = {label: [] for label in labels}
    for round_index in range(ROUNDS):
        offset = round_index % len(labels)
        for label in labels[offset:] + labels[:offset]:
            started = time.perf_counter()
            clients[label].get(PATH)
            timings[label].append((time.perf_counter() - started) * 1000.0)

    return timings


def main() -> None:
    for items in ITEM_COUNTS:
        payload_bytes = len(json.dumps(make_payload(items)))
        print(f"\n=== {items} item(s), {payload_bytes} bytes ===")

        timings = run_interleaved(items)
        for label in timings:
            values = timings[label]
            print(
                f"{label:<18} "
                f"p50 {percentile(values, 0.50):.3f} ms  "
                f"p95 {percentile(values, 0.95):.3f}  "
                f"p99 {percentile(values, 0.99):.3f}"
            )

        print("  paired difference against the same round's baseline:")
        base = timings[BASELINE]
        for label in timings:
            if label == BASELINE:
                continue
            deltas = [after - before for after, before in zip(timings[label], base)]
            print(
                f"  {label:<18} "
                f"median {percentile(deltas, 0.50):+.3f} ms  "
                f"(quartiles {percentile(deltas, 0.25):+.3f} to "
                f"{percentile(deltas, 0.75):+.3f})"
            )

    print(
        f"\n{ROUNDS} rounds, {WARMUP} discarded as warmup, configurations interleaved."
    )
    print("In-process; absolute values are not real-world latency.")


if __name__ == "__main__":
    main()
