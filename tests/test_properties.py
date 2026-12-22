"""Property-based tests.

Example-based tests check inputs we thought of. These state rules that must
hold for every input, and let Hypothesis try to find a counter-example.
"""

import string
import sys
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))
sys.path.insert(0, str(ROOT / "services" / "collector"))

from apiattic_sdk.paths import extract_paths  # noqa: E402
from collector.verdict import detection_power  # noqa: E402

SAFE = settings(
    max_examples=50,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)

keys = st.text(alphabet=string.ascii_lowercase + "_", min_size=1, max_size=8)

leaves = (
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=12)
)

json_values = st.recursive(
    leaves,
    lambda children: (
        st.lists(children, max_size=4) | st.dictionaries(keys, children, max_size=4)
    ),
    max_leaves=12,
)

bodies = st.dictionaries(keys, json_values, max_size=5)


@SAFE
@given(bodies)
def test_extraction_never_raises(body):
    """Any JSON-shaped body must be survivable. A crash here stops collection."""
    extract_paths(body)


@SAFE
@given(bodies)
def test_every_path_is_a_non_empty_string(body):
    for path in extract_paths(body).paths:
        assert isinstance(path, str)
        assert path != ""
        assert not path.startswith(".")
        assert not path.endswith(".")


@SAFE
@given(bodies)
def test_extraction_is_deterministic(body):
    """Same body twice must give the same paths, or counts are meaningless."""
    assert extract_paths(body).paths == extract_paths(body).paths


@SAFE
@given(bodies)
def test_complete_implies_no_truncation(body):
    result = extract_paths(body)
    if result.complete:
        assert not result.depth_truncated
        assert not result.count_truncated


@SAFE
@given(st.dictionaries(keys, leaves, min_size=1, max_size=6))
def test_flat_body_yields_exactly_its_keys(body):
    """No nesting means no invented paths and none dropped."""
    assert set(extract_paths(body).paths) == set(body.keys())


@SAFE
@given(
    st.dictionaries(keys, leaves, min_size=1, max_size=3),
    st.integers(min_value=1, max_value=20),
)
def test_array_length_does_not_change_the_path_set(element, length):
    """Ten orders and one order describe the same fields.

    This is the invariant the whole collapsing design rests on: if array
    length leaked into the path set, every response shape would look new.
    """
    one = extract_paths({"items": [element]})
    many = extract_paths({"items": [element] * length})
    assert one.paths == many.paths


@SAFE
@given(st.floats(min_value=0.001, max_value=1.0), st.integers(1, 10_000))
def test_detection_power_stays_a_probability(rate, observations):
    assert 0.0 <= detection_power(rate, observations) <= 1.0


@SAFE
@given(st.floats(min_value=0.001, max_value=0.999), st.integers(1, 5_000))
def test_detection_power_rises_with_more_observations(rate, observations):
    """Seeing more traffic can never make us less confident we'd have caught it."""
    assert detection_power(rate, observations) <= detection_power(
        rate, observations + 1
    )


def test_detection_power_is_zero_without_observations():
    assert detection_power(0.5, 0) == 0.0


def test_full_sampling_is_certain():
    assert detection_power(1.0, 1) == 1.0
