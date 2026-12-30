"""Tests for the CI gate. No network, no database."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "action"))
sys.path.insert(0, str(ROOT / "services" / "collector"))

from check_spec import EXIT_BLOCKED, EXIT_OK, removed_fields, render_report, run  # noqa: E402

JSON_CT = "application/json"


def spec(paths: dict) -> str:
    return json.dumps({"openapi": "3.1.0", "paths": paths})


def orders(parameters=None, properties=None):
    operation = {
        "responses": {
            "200": {
                "content": {
                    JSON_CT: {
                        "schema": {
                            "type": "object",
                            "properties": properties or {"id": {}, "total": {}},
                        }
                    }
                }
            }
        }
    }
    if parameters is not None:
        operation["parameters"] = parameters
    return {"/orders": {"get": operation}}


def blocking_post(payload):
    return {
        "blocked": True,
        "checked": len(payload["removed"]),
        "blocking": [
            {
                **payload["removed"][0],
                "verdict": "in-use",
                "confidence": 1.0,
                "safe_to_remove": False,
                "recommendation": "Keep: explicitly requested by 2 consumer(s).",
                "evidence": {},
            }
        ],
        "allowed": [],
    }


def allowing_post(payload):
    return {
        "blocked": False,
        "checked": len(payload["removed"]),
        "blocking": [],
        "allowed": [
            {
                **payload["removed"][0],
                "verdict": "dead",
                "confidence": 1.0,
                "safe_to_remove": True,
                "recommendation": "Removal candidate: no observations.",
                "evidence": {},
            }
        ],
    }


def exploding_post(payload):
    raise RuntimeError("connection refused")


def test_no_removals_detected_when_nothing_changed():
    document = spec(orders())
    assert removed_fields(document, document) == []


def test_removed_field_is_detected():
    old = spec(orders(properties={"id": {}, "legacy": {}}))
    new = spec(orders(properties={"id": {}}))
    assert removed_fields(old, new) == [
        {"method": "GET", "route": "/orders", "path": "legacy"}
    ]


def test_added_fields_are_not_removals():
    old = spec(orders(properties={"id": {}}))
    new = spec(orders(properties={"id": {}, "shiny": {}}))
    assert removed_fields(old, new) == []


def test_same_path_on_another_route_is_a_different_field():
    old = spec({**orders(), **{"/other": orders()["/orders"]}})
    new = spec(orders())
    removed = removed_fields(old, new)
    assert all(item["route"] == "/other" for item in removed)


def test_no_removals_passes_without_calling_the_collector():
    document = spec(orders())
    calls = []

    def recording_post(payload):
        calls.append(payload)
        return {}

    code, report = run(document, document, recording_post)
    assert code == EXIT_OK
    assert calls == []
    assert "No API fields were removed" in report


def test_blocked_removal_fails_the_build():
    old = spec(orders(properties={"id": {}, "legacy": {}}))
    new = spec(orders(properties={"id": {}}))
    code, report = run(old, new, blocking_post)
    assert code == EXIT_BLOCKED
    assert "Blocked." in report
    assert "legacy" in report


def test_cleared_removal_passes():
    old = spec(orders(properties={"id": {}, "legacy": {}}))
    new = spec(orders(properties={"id": {}}))
    code, report = run(old, new, allowing_post)
    assert code == EXIT_OK
    assert "Passed." in report


def test_unreachable_collector_fails_closed():
    old = spec(orders(properties={"id": {}, "legacy": {}}))
    new = spec(orders(properties={"id": {}}))
    code, report = run(old, new, exploding_post)
    assert code == EXIT_BLOCKED
    assert "Could not reach the collector" in report
    assert "fails closed" in report


def test_report_includes_the_recommendation():
    old = spec(orders(properties={"id": {}, "legacy": {}}))
    new = spec(orders(properties={"id": {}}))
    _, report = run(old, new, blocking_post)
    assert "explicitly requested" in report


def test_window_days_is_passed_through():
    old = spec(orders(properties={"id": {}, "legacy": {}}))
    new = spec(orders(properties={"id": {}}))
    seen = {}

    def capturing_post(payload):
        seen.update(payload)
        return allowing_post(payload)

    run(old, new, capturing_post, window_days=90)
    assert seen["window_days"] == 90


import check_spec  # noqa: E402


def write_specs(tmp_path, old_properties, new_properties):
    old_file = tmp_path / "old.json"
    new_file = tmp_path / "new.json"
    old_file.write_text(spec(orders(properties=old_properties)), encoding="utf-8")
    new_file.write_text(spec(orders(properties=new_properties)), encoding="utf-8")
    return str(old_file), str(new_file)


def test_main_fails_the_build_when_a_removal_is_blocked(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(
        check_spec, "_http_post", lambda url, key, timeout: blocking_post
    )
    old, new = write_specs(tmp_path, {"id": {}, "legacy": {}}, {"id": {}})

    code = check_spec.main(
        ["--old", old, "--new", new, "--collector-url", "http://x", "--api-key", "k"]
    )

    assert code == EXIT_BLOCKED
    assert "Blocked." in capsys.readouterr().out


def test_main_warn_mode_reports_without_failing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(
        check_spec, "_http_post", lambda url, key, timeout: blocking_post
    )
    old, new = write_specs(tmp_path, {"id": {}, "legacy": {}}, {"id": {}})

    code = check_spec.main(
        [
            "--old",
            old,
            "--new",
            new,
            "--collector-url",
            "http://x",
            "--api-key",
            "k",
            "--mode",
            "warn",
        ]
    )

    output = capsys.readouterr().out
    assert code == EXIT_OK
    assert "Blocked." in output
    assert "mode=warn" in output


def test_main_writes_the_github_step_summary(tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(
        check_spec, "_http_post", lambda url, key, timeout: allowing_post
    )
    old, new = write_specs(tmp_path, {"id": {}, "legacy": {}}, {"id": {}})

    check_spec.main(
        ["--old", old, "--new", new, "--collector-url", "http://x", "--api-key", "k"]
    )

    assert "Passed." in summary.read_text(encoding="utf-8")


def test_main_takes_the_collector_url_and_key_from_the_environment(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setenv("APIATTIC_COLLECTOR_URL", "http://env-collector")
    monkeypatch.setenv("APIATTIC_API_KEY", "env-key")
    seen = {}

    def recording_http_post(url, api_key, timeout):
        seen["url"] = url
        seen["api_key"] = api_key
        return allowing_post

    monkeypatch.setattr(check_spec, "_http_post", recording_http_post)
    old, new = write_specs(tmp_path, {"id": {}, "legacy": {}}, {"id": {}})

    check_spec.main(["--old", old, "--new", new])

    assert seen["url"] == "http://env-collector/v1/check"
    assert seen["api_key"] == "env-key"


REAL_WAIT = check_spec.wait_for_collector


@pytest.fixture(autouse=True)
def never_really_wait(monkeypatch):
    """main() polls /health before checking. Tests must not dial real hosts."""
    monkeypatch.setattr(
        check_spec, "wait_for_collector", lambda url, budget=150.0: True
    )


def test_wait_for_collector_gives_up_when_the_budget_is_spent():
    assert REAL_WAIT("http://127.0.0.1:1", budget=0.0) is False
