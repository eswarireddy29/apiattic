"""Demo REST API that APIAttic will observe.

Five endpoints with nested JSON, a sparse-fieldset query parameter, and legacy
fields kept alive on purpose so the deprecation engine has real candidates.
"""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "sdk-python"))
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

from apiattic_sdk.integration import install  # noqa: E402

from app.data import CUSTOMERS, ORDERS, next_order_id  # noqa: E402
from app.models import OrderCreate, OrderOut  # noqa: E402
from app.observability import add_request_logging  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")

app = FastAPI(title="APIAttic demo API", version="0.1.0")
add_request_logging(app)

if os.getenv("APIATTIC_ENABLED", "1") == "1":
    install(app, flush_interval=3.0)


@app.get("/health")
def health() -> dict:
    """Liveness check. Returns how many orders are currently in memory."""
    return {"status": "ok", "orders": len(ORDERS)}


@app.get("/orders")
def list_orders(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    fields: str | None = Query(default=None),
) -> dict:
    """List orders with paging and an optional sparse fieldset.

    `fields=id,total` trims each order to those top-level keys only. This is a
    request-side signal: the consumer is stating exactly what it wants.
    """
    all_orders = list(ORDERS.values())
    start = (page - 1) * limit
    page_items = all_orders[start : start + limit]

    if fields:
        wanted = [name.strip() for name in fields.split(",") if name.strip()]
        page_items = [
            {key: value for key, value in order.items() if key in wanted}
            for order in page_items
        ]

    return {
        "page": page,
        "limit": limit,
        "total": len(all_orders),
        "items": page_items,
    }


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int) -> dict:
    """Return one order with its customer, items and shipping nested inside."""
    order = ORDERS.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    return order


@app.post("/orders", status_code=201, response_model=OrderOut)
def create_order(payload: OrderCreate) -> dict:
    """Create an order. Body is validated by Pydantic before this code runs."""
    customer = CUSTOMERS.get(payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="customer not found")

    order_id = next_order_id()
    total = sum(item.qty * item.unit_price for item in payload.items)

    order = {
        "id": order_id,
        "status": "processing",
        "total": round(total, 2),
        "currency": "INR",
        "paid": False,
        "coupon": None,
        "legacy_discount_code": None,
        "customer": customer,
        "items": [
            {
                "sku": item.sku,
                "qty": item.qty,
                "unit_price": item.unit_price,
                "legacy_catalog_id": None,
            }
            for item in payload.items
        ],
        "shipping": {"courier": None, "tracking": None, "courier_code_old": None},
        "created_at": "2026-12-02T00:00:00Z",
    }
    ORDERS[order_id] = order
    return order


@app.get("/customers/{customer_id}")
def get_customer(customer_id: int) -> dict:
    """Return one customer with their address nested inside."""
    customer = CUSTOMERS.get(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="customer not found")
    return customer
