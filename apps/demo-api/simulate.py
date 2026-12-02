"""Traffic simulator for the demo API.

Pretends to be three different consumer applications calling the API with
different habits, so later tasks have realistic usage data to work with.

Key design point: no simulated client ever asks for the legacy fields, but
clients that do not use the `fields` parameter still receive them. That gap
between "exposed" and "requested" is exactly what APIAttic exists to measure.

Usage:
    python simulate.py --requests 200
"""

import argparse
import random
import sys
import time
from collections import Counter

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8001"

ORDER_IDS = [5001, 5002, 5003]
CUSTOMER_IDS = [1001, 1002]
SKUS = ["TSHIRT-M", "CAP-ONE", "SHOES-9", "MUG-STD", "PEN-BLU"]

# Each entry: which client, what it calls, and how often relative to the rest.
TRAFFIC_MIX = [
    {
        "client": "mobile-ios",
        "method": "GET",
        "template": "/orders",
        "params": {"limit": 10, "fields": "id,total,status"},
        "weight": 40,
    },
    {
        "client": "mobile-ios",
        "method": "GET",
        "template": "/orders/{order_id}",
        "params": None,
        "weight": 25,
    },
    {
        "client": "partner-acme",
        "method": "GET",
        "template": "/orders",
        "params": {"limit": 50},
        "weight": 15,
    },
    {
        "client": "partner-acme",
        "method": "POST",
        "template": "/orders",
        "params": None,
        "weight": 5,
    },
    {
        "client": "admin-dashboard",
        "method": "GET",
        "template": "/customers/{customer_id}",
        "params": None,
        "weight": 10,
    },
    {
        "client": "admin-dashboard",
        "method": "GET",
        "template": "/orders/{order_id}",
        "params": None,
        "weight": 5,
    },
]


def build_plan(count: int, seed: int = 42) -> list[dict]:
    """Build a repeatable list of requests to send.

    The plan is pure data — nothing is sent here. That makes it testable
    without a running server, and reproducible for a given seed.
    """
    rng = random.Random(seed)
    weights = [entry["weight"] for entry in TRAFFIC_MIX]
    plan: list[dict] = []

    for _ in range(count):
        entry = rng.choices(TRAFFIC_MIX, weights=weights, k=1)[0]
        path = entry["template"].format(
            order_id=rng.choice(ORDER_IDS),
            customer_id=rng.choice(CUSTOMER_IDS),
        )

        body = None
        if entry["method"] == "POST":
            body = {
                "customer_id": rng.choice(CUSTOMER_IDS),
                "items": [
                    {
                        "sku": rng.choice(SKUS),
                        "qty": rng.randint(1, 3),
                        "unit_price": round(rng.uniform(50, 500), 2),
                    }
                ],
            }

        plan.append(
            {
                "client": entry["client"],
                "method": entry["method"],
                "template": entry["template"],
                "path": path,
                "params": entry["params"],
                "body": body,
            }
        )

    return plan


def run_plan(plan: list[dict], base_url: str, delay: float) -> Counter:
    """Send every request in the plan and count the outcomes."""
    outcomes: Counter = Counter()

    with httpx.Client(base_url=base_url, timeout=5.0) as client:
        for step in plan:
            headers = {"X-Client-Id": step["client"]}
            try:
                response = client.request(
                    step["method"],
                    step["path"],
                    params=step["params"],
                    json=step["body"],
                    headers=headers,
                )
            except httpx.ConnectError:
                print(
                    f"\nCannot reach {base_url}. Start the demo API first:\n"
                    "  uvicorn app.main:app --reload --port 8001 "
                    "--app-dir apps/demo-api\n"
                )
                sys.exit(1)

            outcomes[
                (step["client"], step["method"], step["template"], response.status_code)
            ] += 1

            if delay:
                time.sleep(delay)

    return outcomes


def print_summary(outcomes: Counter) -> None:
    """Print what was sent, grouped by client and route template."""
    total = sum(outcomes.values())
    print(f"\nSent {total} requests\n")
    print(f"{'client':<18}{'method':<8}{'route':<28}{'status':<8}{'count'}")
    print("-" * 70)
    for (client, method, template, status), count in sorted(outcomes.items()):
        print(f"{client:<18}{method:<8}{template:<28}{status:<8}{count}")

    errors = sum(c for (_, _, _, status), c in outcomes.items() if status >= 400)
    print(f"\nResponses with status 400 or above: {errors}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Send simulated traffic to the demo API."
    )
    parser.add_argument(
        "--requests", type=int, default=200, help="how many requests to send"
    )
    parser.add_argument(
        "--seed", type=int, default=42, help="random seed, for repeatable runs"
    )
    parser.add_argument(
        "--base-url", default=DEFAULT_BASE_URL, help="where the demo API is running"
    )
    parser.add_argument(
        "--delay", type=float, default=0.0, help="seconds to wait between requests"
    )
    args = parser.parse_args()

    plan = build_plan(args.requests, args.seed)
    outcomes = run_plan(plan, args.base_url, args.delay)
    print_summary(outcomes)


if __name__ == "__main__":
    main()
