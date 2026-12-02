"""Tests for the request-observing middleware."""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "apps" / "demo-api"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import observability  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_response_carries_timing_header():
    response = client.get("/health")
    assert "X-Response-Time-Ms" in response.headers


def test_timing_header_is_a_non_negative_number():
    response = client.get("/health")
    assert float(response.headers["X-Response-Time-Ms"]) >= 0


def test_log_uses_route_template_not_concrete_path(caplog):
    with caplog.at_level(logging.INFO, logger="apiattic.demo.access"):
        client.get("/orders/5001")
    messages = [record.getMessage() for record in caplog.records]
    assert any("/orders/{order_id}" in message for message in messages)
    assert not any("/orders/5001" in message for message in messages)


def test_log_records_the_client_id_header(caplog):
    with caplog.at_level(logging.INFO, logger="apiattic.demo.access"):
        client.get("/health", headers={"X-Client-Id": "mobile-ios"})
    assert any("client=mobile-ios" in r.getMessage() for r in caplog.records)


def test_log_records_unknown_when_header_absent(caplog):
    with caplog.at_level(logging.INFO, logger="apiattic.demo.access"):
        client.get("/health")
    assert any("client=unknown" in r.getMessage() for r in caplog.records)


def test_request_still_succeeds_when_the_observer_breaks(monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("observer bug")

    monkeypatch.setattr(observability, "resolve_route_template", explode)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_resolve_route_template_falls_back_to_path_when_unmatched():
    assert observability.resolve_route_template(app, "/nope/123", "GET") == "/nope/123"
