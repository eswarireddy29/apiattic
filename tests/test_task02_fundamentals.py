"""Tests for Task 2 fundamentals. Do not edit — make the implementations pass."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "learning"))

from task02_fundamentals import (  # noqa: E402
    classify_status,
    count_fields,
    describe_type,
    flatten_keys,
    get_nested,
    parse_query_string,
)

SAMPLE = {
    "id": 1,
    "total": 499.5,
    "paid": True,
    "coupon": None,
    "customer": {"name": "A", "address": {"city": "Pune", "pin": "411001"}},
}


def test_count_fields_counts_top_level_only():
    assert count_fields(SAMPLE) == 5


def test_count_fields_empty():
    assert count_fields({}) == 0


def test_get_nested_returns_value():
    assert get_nested(SAMPLE, ["customer", "address", "city"]) == "Pune"


def test_get_nested_missing_key_returns_none():
    assert get_nested(SAMPLE, ["customer", "phone"]) is None


def test_get_nested_stops_at_non_dict():
    assert get_nested(SAMPLE, ["total", "amount"]) is None


def test_describe_type_all_json_types():
    assert describe_type({}) == "object"
    assert describe_type([]) == "array"
    assert describe_type("abc") == "string"
    assert describe_type(42) == "number"
    assert describe_type(3.5) == "number"
    assert describe_type(None) == "null"


def test_describe_type_checks_bool_before_number():
    assert describe_type(True) == "boolean"
    assert describe_type(False) == "boolean"


def test_flatten_keys_flat_dict():
    assert sorted(flatten_keys({"a": 1, "b": 2})) == ["a", "b"]


def test_flatten_keys_nested_dict():
    assert sorted(flatten_keys(SAMPLE)) == [
        "coupon",
        "customer.address.city",
        "customer.address.pin",
        "customer.name",
        "id",
        "paid",
        "total",
    ]


def test_flatten_keys_empty_dict_is_a_leaf():
    assert flatten_keys({"a": {}}) == ["a"]


def test_parse_query_string_basic():
    assert parse_query_string("fields=id,total&page=2") == {
        "fields": "id,total",
        "page": "2",
    }


def test_parse_query_string_empty():
    assert parse_query_string("") == {}


def test_parse_query_string_splits_on_first_equals():
    assert parse_query_string("filter=a=b") == {"filter": "a=b"}


def test_parse_query_string_ignores_pairs_without_equals():
    assert parse_query_string("page=2&broken") == {"page": "2"}


def test_classify_status_families():
    assert classify_status(100) == "informational"
    assert classify_status(200) == "success"
    assert classify_status(301) == "redirect"
    assert classify_status(404) == "client_error"
    assert classify_status(500) == "server_error"


def test_classify_status_out_of_range():
    assert classify_status(99) == "unknown"
    assert classify_status(600) == "unknown"
