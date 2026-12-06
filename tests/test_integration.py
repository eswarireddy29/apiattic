"""End-to-end tests: SDK installed in a FastAPI app, no network, no database."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from apiattic_sdk.integration import install  # noqa: E402


class CaptureTransport:
    """Collects batches instead of sending them."""

    def __init__(self, fail: bool = False):
        self.batches = []
        self.fail = fail

    def __call__(self, batch):
        if self.fail:
            raise RuntimeError("collector down")
        self.batches.append(batch)

    def rows(self):
        return [row for batch in self.batches for row in batch["rows"]]


def build_app(transport, **kwargs):
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/widgets/{widget_id}")
    def widget(widget_id: int):
        return {
            "id": widget_id,
            "name": "bolt",
            "legacy_code": "OLD-1",
            "maker": {"name": "Acme", "fax": None},
            "parts": [{"sku": "A1"}, {"sku": "B2"}],
        }

    @app.get("/plain")
    def plain():
        from starlette.responses import PlainTextResponse

        return PlainTextResponse("not json")

    @app.get("/missing")
    def missing():
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="nope")

    installation = install(
        app, transport=transport, sample_rate=1.0, start=False, **kwargs
    )
    return app, installation


def test_response_body_is_unchanged_by_the_middleware():
    app, _ = build_app(CaptureTransport())
    response = TestClient(app).get("/widgets/7")
    assert response.status_code == 200
    assert response.json()["maker"]["name"] == "Acme"
    assert response.json()["parts"][1]["sku"] == "B2"


def test_signals_reach_the_buffer():
    app, installation = build_app(CaptureTransport())
    TestClient(app).get("/widgets/7", headers={"X-Client-Id": "mobile-ios"})
    paths = {row["path"] for row in installation.buffer.snapshot()}
    assert "maker.fax" in paths
    assert "parts[*].sku" in paths
    assert "legacy_code" in paths


def test_route_template_is_recorded_not_the_concrete_path():
    app, installation = build_app(CaptureTransport())
    TestClient(app).get("/widgets/7")
    routes = {row["route"] for row in installation.buffer.snapshot()}
    assert routes == {"/widgets/{widget_id}"}


def test_client_id_is_attributed():
    app, installation = build_app(CaptureTransport())
    TestClient(app).get("/widgets/7", headers={"X-Client-Id": "partner-acme"})
    clients = {row["client_id"] for row in installation.buffer.snapshot()}
    assert clients == {"partner-acme"}


def test_query_parameters_become_request_signals():
    app, installation = build_app(CaptureTransport())
    TestClient(app).get("/widgets/7?fields=id,name")
    rows = installation.buffer.snapshot()
    requested = {r["path"] for r in rows if r["signal_type"] == "request"}
    assert {"id", "name", "query.fields"} <= requested


def test_health_is_ignored():
    app, installation = build_app(CaptureTransport())
    TestClient(app).get("/health")
    assert installation.buffer.snapshot() == []


def test_error_responses_are_not_counted_as_usage():
    app, installation = build_app(CaptureTransport())
    TestClient(app).get("/missing")
    assert installation.buffer.snapshot() == []


def test_non_json_responses_do_not_break_anything():
    app, installation = build_app(CaptureTransport())
    response = TestClient(app).get("/plain")
    assert response.status_code == 200
    assert response.text == "not json"
    assert installation.buffer.snapshot() == []


def test_flush_delivers_buffered_rows_to_the_transport():
    transport = CaptureTransport()
    app, installation = build_app(transport)
    TestClient(app).get("/widgets/7", headers={"X-Client-Id": "mobile-ios"})
    installation.flusher.flush_once()
    paths = {row["path"] for row in transport.rows()}
    assert "legacy_code" in paths
    assert installation.buffer.snapshot() == []


def test_api_still_works_when_the_collector_is_down():
    transport = CaptureTransport(fail=True)
    app, installation = build_app(transport)
    client = TestClient(app)
    assert client.get("/widgets/7").status_code == 200
    result = installation.flusher.flush_once()
    assert result.rows_dropped > 0
    assert client.get("/widgets/7").status_code == 200


def test_blocked_keys_are_not_recorded():
    app, installation = build_app(CaptureTransport(), blocked_keys=frozenset({"maker"}))
    TestClient(app).get("/widgets/7")
    paths = {row["path"] for row in installation.buffer.snapshot()}
    assert not any(path.startswith("maker") for path in paths)
    assert "legacy_code" in paths
