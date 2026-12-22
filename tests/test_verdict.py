"""Verdict engine. The judgement logic is pure, so most tests need no database."""

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

from collector.verdict import (  # noqa: E402
    DEAD,
    EXPOSED_ONLY,
    IN_USE,
    INSUFFICIENT,
    UNOBSERVABLE,
    FieldEvidence,
    detection_power,
    evaluate,
    min_detectable_uses,
)

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


def ev(**kwargs):
    base = {
        "method": "GET",
        "route": "/orders",
        "path": "legacy_discount_code",
        "sample_rate": 1.0,
        "route_observations": 500,
        "naming_consumers": 2,
        "route_consumers": 2,
    }
    base.update(kwargs)
    return FieldEvidence(**base)


def test_detection_power_is_certain_at_full_sampling():
    assert detection_power(1.0, 10) == 1.0


def test_detection_power_rises_with_traffic():
    assert detection_power(0.1, 10) < detection_power(0.1, 100) < 1.0


def test_detection_power_is_zero_without_traffic():
    assert detection_power(0.5, 0) == 0.0


def test_min_detectable_uses_matches_the_arithmetic():
    assert min_detectable_uses(1.0) == 1
    assert min_detectable_uses(0.1) == 44


def test_requested_field_is_in_use():
    verdict = evaluate(ev(request_count=12, response_count=90, consumers=2))
    assert verdict.verdict == IN_USE
    assert verdict.safe_to_remove is False
    assert verdict.confidence == 1.0


def test_single_consumer_is_called_out_in_the_recommendation():
    verdict = evaluate(ev(request_count=5, consumers=1))
    assert "one consumer" in verdict.recommendation


def test_exposed_but_never_requested_is_a_removal_candidate():
    verdict = evaluate(ev(request_count=0, response_count=107, consumers=3))
    assert verdict.verdict == EXPOSED_ONLY
    assert verdict.safe_to_remove is True


def test_nothing_observed_at_all_is_dead():
    verdict = evaluate(ev(request_count=0, response_count=0, declared=True))
    assert verdict.verdict == DEAD
    assert verdict.safe_to_remove is True


def test_low_traffic_route_gives_insufficient_evidence():
    verdict = evaluate(ev(response_count=2, route_observations=5))
    assert verdict.verdict == INSUFFICIENT
    assert verdict.safe_to_remove is False


def test_low_sampling_on_modest_traffic_gives_insufficient_evidence():
    verdict = evaluate(ev(response_count=1, sample_rate=0.01, route_observations=60))
    assert verdict.verdict == INSUFFICIENT
    assert verdict.confidence < 0.99


def test_request_body_fields_are_unobservable():
    verdict = evaluate(ev(path="body.customer_id", response_count=0))
    assert verdict.verdict == UNOBSERVABLE
    assert verdict.safe_to_remove is False
    assert verdict.confidence == 0.0


def test_in_use_beats_everything_else():
    verdict = evaluate(ev(request_count=1, route_observations=3))
    assert verdict.verdict == IN_USE


def test_evidence_is_attached_to_every_verdict():
    verdict = evaluate(ev(response_count=50, last_seen=NOW))
    for key in (
        "request_count",
        "response_count",
        "consumers",
        "sample_rate",
        "route_observations",
        "detection_power",
        "min_detectable_uses",
        "window_days",
    ):
        assert key in verdict.evidence


def test_route_observation_proxy_is_documented_in_the_evidence():
    verdict = evaluate(ev(response_count=50))
    assert "approximated" in verdict.evidence["route_observations_note"]


def test_window_length_appears_in_the_recommendation():
    verdict = evaluate(ev(response_count=50), window_days=30)
    assert "30 days" in verdict.recommendation


from collector.verdict import detect_envelope, resolve_request_target  # noqa: E402
from collector.verdict import _promote_fieldset_requests  # noqa: E402


def test_promotion_is_scoped_to_method_and_route():
    """A POST response sharing a bare name must not block GET promotion."""

    def cell(request=0, response=0, consumers=1):
        return {
            "request": request,
            "response": response,
            "consumers": consumers,
            "last_seen": None,
            "rate": 1.0,
        }

    merged = {
        ("GET", "/orders", "id"): cell(request=10),
        ("GET", "/orders", "items[*].id"): cell(response=50, consumers=2),
        ("GET", "/orders", "items[*].total"): cell(response=50, consumers=2),
        ("POST", "/orders", "id"): cell(response=13),
    }

    _promote_fieldset_requests(merged)

    assert merged[("GET", "/orders", "items[*].id")]["request"] == 10
    assert merged[("POST", "/orders", "id")]["request"] == 0


def test_detect_envelope_finds_a_collection_wrapper():
    paths = {"page", "limit", "items[*].id", "items[*].total", "items[*].sku"}
    assert detect_envelope(paths) == "items[*]."


def test_detect_envelope_ignores_a_minor_nested_array():
    paths = {"id", "total", "customer.name", "customer.city", "items[*].sku"}
    assert detect_envelope(paths) == ""


def test_detect_envelope_on_empty_input():
    assert detect_envelope(set()) == ""


def test_requested_name_resolves_into_the_envelope():
    paths = {"items[*].id", "page"}
    assert resolve_request_target("id", paths, "items[*].") == "items[*].id"


def test_requested_name_prefers_a_direct_match():
    paths = {"id", "items[*].id"}
    assert resolve_request_target("id", paths, "items[*].") == "id"


def test_unknown_requested_name_resolves_to_nothing():
    assert resolve_request_target("nope", {"items[*].id"}, "items[*].") is None


def test_full_sampling_recommendation_does_not_claim_fewer_than_one_use():
    verdict = evaluate(ev(response_count=40, sample_rate=1.0))
    assert "fewer than 1" not in verdict.recommendation
    assert "Every request" in verdict.recommendation


def test_route_with_no_field_naming_consumers_cannot_be_judged():
    verdict = evaluate(ev(response_count=90, naming_consumers=0, route_consumers=3))
    assert verdict.verdict == INSUFFICIENT
    assert verdict.safe_to_remove is False


def test_partial_observability_lowers_confidence_and_blocks_removal():
    verdict = evaluate(ev(response_count=90, naming_consumers=1, route_consumers=3))
    assert verdict.verdict == EXPOSED_ONLY
    assert verdict.confidence < 0.4
    assert verdict.safe_to_remove is False
    assert "2 of 3 consumers never name fields" in verdict.recommendation


def test_full_observability_allows_removal():
    verdict = evaluate(ev(response_count=90, naming_consumers=3, route_consumers=3))
    assert verdict.safe_to_remove is True
    assert "never name fields" not in verdict.recommendation
