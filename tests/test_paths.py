"""Tests for the field-path extraction engine."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))
sys.path.insert(0, str(ROOT / "apps" / "demo-api"))

from apiattic_sdk.paths import extract_paths  # noqa: E402


def test_flat_dict():
    assert extract_paths({"id": 1, "total": 2.5}).paths == ["id", "total"]


def test_nested_dict_uses_dots():
    payload = {"customer": {"address": {"city": "Pune"}}}
    assert extract_paths(payload).paths == ["customer.address.city"]


def test_array_collapses_and_deduplicates():
    payload = {"items": [{"sku": "A"}, {"sku": "B"}, {"sku": "C"}]}
    assert extract_paths(payload).paths == ["items[*].sku"]


def test_array_of_scalars():
    assert extract_paths({"tags": ["a", "b"]}).paths == ["tags[*]"]


def test_empty_containers_are_leaves():
    assert extract_paths({"meta": {}}).paths == ["meta"]
    assert extract_paths({"tags": []}).paths == ["tags"]


def test_null_is_a_leaf():
    assert extract_paths({"coupon": None}).paths == ["coupon"]


def test_root_level_list():
    assert extract_paths([{"id": 1}, {"id": 2}]).paths == ["[*].id"]


def test_depth_limit_stops_and_flags():
    deep = {"a": {"b": {"c": {"d": {"e": "x"}}}}}
    result = extract_paths(deep, max_depth=3)
    assert result.depth_truncated is True
    assert result.paths == ["a.b.c.d"]
    assert result.complete is False


def test_path_limit_caps_and_flags():
    payload = {f"field_{n}": n for n in range(50)}
    result = extract_paths(payload, max_paths=10)
    assert len(result.paths) == 10
    assert result.count_truncated is True


def test_blocked_keys_are_skipped_and_counted():
    payload = {"id": 1, "secret": {"token": "abc", "inner": {"more": 1}}}
    result = extract_paths(payload, blocked_keys=frozenset({"secret"}))
    assert result.paths == ["id"]
    assert result.blocked_count == 1


def test_long_array_is_sampled_and_flagged():
    payload = {"items": [{"sku": f"S{n}"} for n in range(50)]}
    result = extract_paths(payload, max_array_items=5)
    assert result.paths == ["items[*].sku"]
    assert result.array_sampled is True


def test_short_array_is_not_flagged_as_sampled():
    payload = {"items": [{"sku": "A"}, {"sku": "B"}]}
    assert extract_paths(payload, max_array_items=5).array_sampled is False


def test_extraction_is_deterministic():
    payload = {"b": 1, "a": {"z": 1, "y": 2}}
    assert extract_paths(payload).paths == extract_paths(payload).paths


def test_real_demo_api_order_payload():
    from app.data import ORDERS

    result = extract_paths(ORDERS[5001])

    assert result.complete is True
    assert "customer.address.city" in result.paths
    assert "items[*].sku" in result.paths
    assert "legacy_discount_code" in result.paths
    assert "customer.fax" in result.paths
    assert "shipping.courier_code_old" in result.paths
    # No concrete array indices anywhere.
    assert not any("[0]" in path for path in result.paths)
    assert len(result.paths) == 26
