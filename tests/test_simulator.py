"""Tests for the traffic simulator's request planning."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "apps" / "demo-api"))

from simulate import TRAFFIC_MIX, build_plan  # noqa: E402

LEGACY_FIELDS = [
    "legacy_discount_code",
    "legacy_catalog_id",
    "courier_code_old",
    "fax",
]


def test_plan_has_requested_length():
    assert len(build_plan(50)) == 50


def test_same_seed_produces_identical_plan():
    assert build_plan(100, seed=7) == build_plan(100, seed=7)


def test_different_seed_produces_different_plan():
    assert build_plan(100, seed=7) != build_plan(100, seed=8)


def test_all_three_clients_appear():
    clients = {step["client"] for step in build_plan(300)}
    assert clients == {"mobile-ios", "partner-acme", "admin-dashboard"}


def test_no_unfilled_placeholders_in_paths():
    for step in build_plan(200):
        assert "{" not in step["path"]
        assert "}" not in step["path"]


def test_post_steps_carry_a_valid_body():
    posts = [step for step in build_plan(400) if step["method"] == "POST"]
    assert posts, "no POST requests were planned"
    for step in posts:
        assert step["body"]["items"], "POST body must contain at least one item"
        assert step["body"]["items"][0]["qty"] >= 1


def test_get_steps_have_no_body():
    for step in build_plan(200):
        if step["method"] == "GET":
            assert step["body"] is None


def test_no_client_ever_requests_a_legacy_field():
    for entry in TRAFFIC_MIX:
        requested = (entry["params"] or {}).get("fields", "")
        for legacy in LEGACY_FIELDS:
            assert legacy not in requested


def test_weights_are_positive():
    assert all(entry["weight"] > 0 for entry in TRAFFIC_MIX)
