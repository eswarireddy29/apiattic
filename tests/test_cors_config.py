"""CORS origins must be configurable, or a deployed dashboard is blocked."""

from collector.main import _cors_origins


def test_local_origins_are_the_default(monkeypatch):
    monkeypatch.delenv("APIATTIC_CORS_ORIGINS", raising=False)
    assert _cors_origins() == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_configured_origins_replace_the_default(monkeypatch):
    monkeypatch.setenv(
        "APIATTIC_CORS_ORIGINS", "https://a.example.com, https://b.example.com"
    )
    assert _cors_origins() == ["https://a.example.com", "https://b.example.com"]
