"""Tests for consumer identity and signal construction."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))
sys.path.insert(0, str(ROOT / "apps" / "demo-api"))

from apiattic_sdk.signals import (  # noqa: E402
    REQUEST,
    RESPONSE,
    UNKNOWN_CLIENT,
    build_signals,
    normalise_client_id,
    parse_fields_parameter,
)


def paths_of(signal_set, signal_type):
    return sorted(s.path for s in signal_set.signals if s.signal_type == signal_type)


def test_missing_client_id_becomes_unknown():
    assert normalise_client_id(None) == UNKNOWN_CLIENT
    assert normalise_client_id("   ") == UNKNOWN_CLIENT


def test_client_id_is_trimmed_and_lowercased():
    assert normalise_client_id("  Mobile-IOS  ") == "mobile-ios"


def test_client_id_with_unsafe_characters_is_rejected():
    assert normalise_client_id("mobile ios") == UNKNOWN_CLIENT
    assert normalise_client_id("bad\nvalue") == UNKNOWN_CLIENT
    assert normalise_client_id("-leading-hyphen") == UNKNOWN_CLIENT


def test_overlong_client_id_is_rejected():
    assert normalise_client_id("a" * 65) == UNKNOWN_CLIENT
    assert normalise_client_id("a" * 64) == "a" * 64


def test_parse_fields_parameter_cleans_and_deduplicates():
    assert parse_fields_parameter("id, total ,id,") == ["id", "total"]
    assert parse_fields_parameter("") == []
    assert parse_fields_parameter(None) == []


def test_query_parameters_become_prefixed_request_signals():
    result = build_signals(
        client_id="mobile-ios",
        method="get",
        route="/orders",
        query_params={"limit": 10},
    )
    assert paths_of(result, REQUEST) == ["query.limit"]


def test_fields_parameter_expands_to_unprefixed_request_signals():
    result = build_signals(
        client_id="mobile-ios",
        method="GET",
        route="/orders",
        query_params={"fields": "id,total"},
    )
    assert paths_of(result, REQUEST) == ["id", "query.fields", "total"]


def test_request_body_signals_are_prefixed():
    result = build_signals(
        client_id="partner-acme",
        method="POST",
        route="/orders",
        request_body={"customer_id": 1001, "items": [{"sku": "A"}]},
    )
    assert paths_of(result, REQUEST) == ["body.customer_id", "body.items[*].sku"]


def test_response_body_signals_are_unprefixed():
    result = build_signals(
        client_id="partner-acme",
        method="GET",
        route="/orders/{order_id}",
        response_body={"id": 1, "customer": {"name": "A"}},
    )
    assert paths_of(result, RESPONSE) == ["customer.name", "id"]


def test_method_is_uppercased_and_client_recorded():
    result = build_signals(client_id="Admin-Dashboard", method="get", route="/health")
    assert result.signals == []
    assert normalise_client_id("Admin-Dashboard") == "admin-dashboard"


def test_legacy_field_is_exposed_but_never_requested():
    from app.data import ORDERS

    result = build_signals(
        client_id="partner-acme",
        method="GET",
        route="/orders/{order_id}",
        response_body=ORDERS[5001],
    )
    requested = paths_of(result, REQUEST)
    exposed = paths_of(result, RESPONSE)
    assert "legacy_discount_code" in exposed
    assert "legacy_discount_code" not in requested
    assert "customer.fax" in exposed
    assert "customer.fax" not in requested


def test_requested_field_also_appears_as_exposed():
    result = build_signals(
        client_id="mobile-ios",
        method="GET",
        route="/orders",
        query_params={"fields": "id,total"},
        response_body={"id": 1, "total": 2.5},
    )
    assert "id" in paths_of(result, REQUEST)
    assert "id" in paths_of(result, RESPONSE)


def test_blocked_keys_are_honoured():
    result = build_signals(
        client_id="mobile-ios",
        method="GET",
        route="/orders",
        response_body={"id": 1, "secret": {"token": "x"}},
        blocked_keys=frozenset({"secret"}),
    )
    assert paths_of(result, RESPONSE) == ["id"]


def test_truncated_extraction_marks_the_set_incomplete():
    deep = {"a": {"b": {"c": {"d": {"e": {"f": {"g": {"h": {"i": {"j": 1}}}}}}}}}}
    result = build_signals(
        client_id="mobile-ios",
        method="GET",
        route="/orders",
        response_body=deep,
    )
    assert result.complete is False
