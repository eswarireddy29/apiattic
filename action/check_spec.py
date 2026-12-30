"""The APIAttic deprecation gate.

Compares the OpenAPI specification on a pull request against the base branch,
asks the collector whether the removed fields are safe to remove, and fails the
build if they are not.

Fails closed. If the collector cannot be reached, the gate fails rather than
passing silently: a safety check that waves changes through when it cannot run
is worse than no check, because it manufactures confidence nobody earned.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "collector"))

from collector.openapi import flatten_spec  # noqa: E402

EXIT_OK = 0
EXIT_BLOCKED = 1


def removed_fields(old_spec_text: str, new_spec_text: str) -> list[dict]:
    """Fields present in the old specification and absent from the new one."""
    old = {(f.method, f.route, f.path) for f in flatten_spec(old_spec_text)}
    new = {(f.method, f.route, f.path) for f in flatten_spec(new_spec_text)}
    return [
        {"method": method, "route": route, "path": path}
        for method, route, path in sorted(old - new)
    ]


def render_report(removed: list[dict], result: dict | None, error: str = "") -> str:
    """Markdown for the pull request and the run summary."""
    if error:
        return (
            "## APIAttic deprecation gate\n\n"
            f"**Could not reach the collector:** {error}\n\n"
            "The gate fails closed: without evidence, a removal cannot be "
            "cleared. Check the collector URL and the API key secret.\n"
        )

    if not removed:
        return (
            "## APIAttic deprecation gate\n\n"
            "No API fields were removed by this change. Nothing to check.\n"
        )

    lines = ["## APIAttic deprecation gate", ""]
    blocking = result.get("blocking", [])
    allowed = result.get("allowed", [])

    if blocking:
        lines += [
            f"**Blocked.** {len(blocking)} of {result.get('checked', 0)} removed "
            "field(s) are still in use or cannot be cleared.",
            "",
            "| field | verdict | confidence | why |",
            "|---|---|---|---|",
        ]
        for item in blocking:
            lines.append(
                f"| `{item['method']} {item['route']}` → `{item['path']}` "
                f"| {item['verdict']} | {item['confidence']:.2f} "
                f"| {item['recommendation']} |"
            )
        lines.append("")
    else:
        lines += ["**Passed.** Every removed field is safe to remove.", ""]

    if allowed:
        lines += ["<details><summary>Cleared for removal</summary>", ""]
        for item in allowed:
            lines.append(
                f"- `{item['method']} {item['route']}` → `{item['path']}` "
                f"({item['verdict']}, confidence {item['confidence']:.2f})"
            )
        lines += ["", "</details>", ""]

    return "\n".join(lines)


def run(old_spec_text: str, new_spec_text: str, post, window_days: int = 14) -> tuple:
    """Return (exit_code, report). `post` takes a payload and returns the result."""
    removed = removed_fields(old_spec_text, new_spec_text)
    if not removed:
        return EXIT_OK, render_report(removed, None)

    try:
        result = post({"removed": removed, "window_days": window_days})
    except Exception as exc:  # fail closed on any transport or server problem
        return EXIT_BLOCKED, render_report(removed, None, error=str(exc))

    code = EXIT_BLOCKED if result.get("blocked") else EXIT_OK
    return code, render_report(removed, result)


def _http_post(url: str, api_key: str, timeout: float):
    def send(payload: dict) -> dict:
        import httpx

        response = httpx.post(
            url,
            json=payload,
            headers={"X-API-Key": api_key},
            timeout=timeout,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"collector returned {response.status_code}")
        return response.json()

    return send


def wait_for_collector(base_url: str, budget: float = 150.0) -> bool:
    """Wake a collector that free hosting has spun down.

    Render stops a free instance after 15 idle minutes and takes about a
    minute to start again. Without this, the first check after a quiet period
    would time out and fail closed on a service that is merely asleep — and a
    gate that cries wolf is a gate someone disables.
    """
    import httpx

    deadline = time.monotonic() + budget
    while time.monotonic() < deadline:
        try:
            if (
                httpx.get(base_url.rstrip("/") + "/health", timeout=20.0).status_code
                == 200
            ):
                return True
        except Exception:
            pass
        time.sleep(5)
    return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="APIAttic deprecation gate.")
    parser.add_argument("--old", required=True, help="base-branch specification file")
    parser.add_argument("--new", required=True, help="pull-request specification file")
    parser.add_argument(
        "--collector-url", default=os.getenv("APIATTIC_COLLECTOR_URL", "")
    )
    parser.add_argument("--api-key", default=os.getenv("APIATTIC_API_KEY", ""))
    parser.add_argument("--window-days", type=int, default=14)
    parser.add_argument("--mode", choices=["fail", "warn"], default="fail")
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args(argv)

    old_text = Path(args.old).read_text(encoding="utf-8")
    new_text = Path(args.new).read_text(encoding="utf-8")

    endpoint = args.collector_url.rstrip("/") + "/v1/check"
    if not wait_for_collector(args.collector_url):
        print(
            "::warning::collector did not answer /health; attempting the check anyway"
        )

    code, report = run(
        old_text,
        new_text,
        _http_post(endpoint, args.api_key, args.timeout),
        window_days=args.window_days,
    )

    print(report)

    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(report + "\n")

    if code != EXIT_OK and args.mode == "warn":
        print("mode=warn: reporting the problem without failing the build.")
        return EXIT_OK
    return code


if __name__ == "__main__":
    raise SystemExit(main())
