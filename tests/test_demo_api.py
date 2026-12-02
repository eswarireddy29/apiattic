"""Tests for the demo API. Uses FastAPI's TestClient — no running server needed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "apps" / "demo-api"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_orders_returns_items():
    response = client.get("/orders")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 3
    assert len(body["items"]) <= body["limit"]


def test_list_orders_respects_limit():
    response = client.get("/orders", params={"limit": 2})
    assert response.status_code == 200
    assert len(response.json()["items"]) == 2


def test_list_orders_sparse_fields_trims_payload():
    response = client.get("/orders", params={"limit": 1, "fields": "id,total"})
    assert response.status_code == 200
    first = response.json()["items"][0]
    assert sorted(first.keys()) == ["id", "total"]


def test_list_orders_rejects_bad_limit():
    response = client.get("/orders", params={"limit": 999})
    assert response.status_code == 422


def test_get_order_returns_nested_structure():
    response = client.get("/orders/5001")
    assert response.status_code == 200
    order = response.json()
    assert order["customer"]["address"]["city"] == "Pune"
    assert order["items"][0]["sku"] == "TSHIRT-M"
    assert "legacy_discount_code" in order


def test_get_unknown_order_returns_404():
    response = client.get("/orders/999999")
    assert response.status_code == 404


def test_create_order_returns_201_and_persists():
    payload = {
        "customer_id": 1001,
        "items": [{"sku": "PEN-BLU", "qty": 3, "unit_price": 20.0}],
    }
    response = client.post("/orders", json=payload)
    assert response.status_code == 201
    created = response.json()
    assert created["total"] == 60.0
    assert client.get(f"/orders/{created['id']}").status_code == 200


def test_create_order_with_invalid_quantity_returns_422():
    payload = {
        "customer_id": 1001,
        "items": [{"sku": "PEN-BLU", "qty": 0, "unit_price": 20.0}],
    }
    assert client.post("/orders", json=payload).status_code == 422


def test_create_order_for_unknown_customer_returns_404():
    payload = {
        "customer_id": 9999,
        "items": [{"sku": "PEN-BLU", "qty": 1, "unit_price": 20.0}],
    }
    assert client.post("/orders", json=payload).status_code == 404


def test_get_customer_returns_address():
    response = client.get("/customers/1002")
    assert response.status_code == 200
    assert response.json()["address"]["city"] == "Bengaluru"
