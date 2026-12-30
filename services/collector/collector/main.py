"""The collector service: receive batches, verify, store. Nothing else."""

import logging

from fastapi import Depends, FastAPI, Header, HTTPException
from sqlalchemy import select
from collections import Counter
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from collector.database import SessionLocal
from collector.ingest import record_batch
from collector.models import ApiKey
from collector.schemas import (
    CheckRequest,
    CheckResult,
    FieldSummary,
    IngestBatchIn,
    IngestResult,
    VerdictOut,
)
from collector.verdict import evaluate_project
from collector.security import hash_api_key

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
logger = logging.getLogger("apiattic.collector")

app = FastAPI(title="APIAttic collector", version="0.1.0")


# The dashboard runs on a different port, so the browser treats it as a
# different origin and will discard responses unless the server allows it.
# Local development origins by default; a deployment sets APIATTIC_CORS_ORIGINS
# to a comma-separated list.
def _cors_origins() -> list[str]:
    import os

    configured = os.getenv("APIATTIC_CORS_ORIGINS", "")
    if configured.strip():
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return ["http://localhost:5173", "http://127.0.0.1:5173"]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Imported here, beside the limiter it configures, rather than at the top.
from collector.ratelimit import RateLimiter  # noqa: E402

# 120 batches a minute per project. An SDK flushing every 5 seconds uses 12,
# so this leaves wide headroom while stopping a runaway retry loop.
INGEST_LIMITER = RateLimiter(limit=120, window_seconds=60.0)


def get_session():
    """One database session per request, always closed."""
    if SessionLocal is None:
        raise HTTPException(status_code=503, detail="database is not configured")
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def authenticate(
    x_api_key: str | None = Header(default=None),
    session=Depends(get_session),
) -> int:
    """Resolve an API key to a project id, or reject the request."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="missing API key")

    project_id = session.execute(
        select(ApiKey.project_id).where(
            ApiKey.key_hash == hash_api_key(x_api_key),
            ApiKey.revoked_at.is_(None),
        )
    ).scalar()

    if project_id is None:
        raise HTTPException(status_code=401, detail="invalid API key")
    return project_id


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "collector"}


def require_write_access(
    x_api_key: str | None = Header(default=None),
    session=Depends(get_session),
) -> int:
    """Authenticate, then refuse a key that was issued for reading only."""
    project_id = authenticate(x_api_key=x_api_key, session=session)
    read_only = session.execute(
        select(ApiKey.read_only).where(
            ApiKey.key_hash == hash_api_key(x_api_key or ""),
            ApiKey.revoked_at.is_(None),
        )
    ).scalar()
    if read_only:
        raise HTTPException(status_code=403, detail="this key is read-only")
    return project_id


def enforce_ingest_rate_limit(project_id: int = Depends(require_write_access)) -> int:
    """Reject a project sending batches faster than the limit allows."""
    if not INGEST_LIMITER.allow(project_id):
        raise HTTPException(
            status_code=429,
            detail="rate limit exceeded",
            headers={"Retry-After": str(INGEST_LIMITER.retry_after(project_id))},
        )
    return project_id


@app.post("/v1/ingest", response_model=IngestResult)
def ingest(
    batch: IngestBatchIn,
    project_id: int = Depends(enforce_ingest_rate_limit),
    session=Depends(get_session),
) -> dict:
    """Receive one batch of usage counts."""
    try:
        result = record_batch(session, project_id, batch)
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("ingest failed for project %s", project_id)
        raise HTTPException(status_code=500, detail="ingest failed")

    logger.info(
        "ingest project=%s batch=%s status=%s rows=%s",
        project_id,
        batch.batch_id,
        result["status"],
        result["rows_applied"],
    )
    return result


_FIELDS_SQL = text(
    """
    SELECT f.method, f.route, f.path, f.signal_type,
           COALESCE(SUM(u.count), 0) AS total_count,
           COUNT(DISTINCT u.consumer_id) AS consumers,
           MAX(u.last_seen) AS last_seen
    FROM field f
    LEFT JOIN usage_bucket u ON u.field_id = f.id
    WHERE f.project_id = :project_id
      AND (CAST(:route AS text) IS NULL OR f.route = CAST(:route AS text))
      AND (CAST(:signal_type AS text) IS NULL
           OR f.signal_type = CAST(:signal_type AS text))
    GROUP BY f.method, f.route, f.path, f.signal_type
    ORDER BY total_count DESC, f.route, f.path
    LIMIT :limit OFFSET :offset
    """
)


def _as_verdict_out(verdict) -> dict:
    return {
        "method": verdict.method,
        "route": verdict.route,
        "path": verdict.path,
        "verdict": verdict.verdict,
        "confidence": verdict.confidence,
        "safe_to_remove": verdict.safe_to_remove,
        "recommendation": verdict.recommendation,
        "evidence": verdict.evidence,
    }


@app.get("/v1/summary")
def summary(
    window_days: int = 14,
    project_id: int = Depends(authenticate),
    session=Depends(get_session),
) -> dict:
    """Counts per verdict — what the dashboard header shows."""
    verdicts = evaluate_project(session, project_id, window_days=window_days)
    return {
        "project_id": project_id,
        "window_days": window_days,
        "fields": len(verdicts),
        "verdicts": dict(Counter(v.verdict for v in verdicts)),
        "safe_to_remove": sum(1 for v in verdicts if v.safe_to_remove),
    }


@app.get("/v1/fields", response_model=list[FieldSummary])
def list_fields(
    route: str | None = None,
    signal_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
    project_id: int = Depends(authenticate),
    session=Depends(get_session),
) -> list[dict]:
    """Observed fields with usage totals, filterable and paginated."""
    limit = max(1, min(limit, 500))
    offset = max(0, offset)

    rows = session.execute(
        _FIELDS_SQL,
        {
            "project_id": project_id,
            "route": route,
            "signal_type": signal_type,
            "limit": limit,
            "offset": offset,
        },
    ).all()

    return [
        {
            "method": row.method,
            "route": row.route,
            "path": row.path,
            "signal_type": row.signal_type,
            "total_count": int(row.total_count),
            "consumers": int(row.consumers),
            "last_seen": row.last_seen.isoformat() if row.last_seen else None,
        }
        for row in rows
    ]


@app.get("/v1/verdicts", response_model=list[VerdictOut])
def list_verdicts(
    window_days: int = 14,
    verdict: str | None = None,
    safe_only: bool = False,
    limit: int = 200,
    offset: int = 0,
    project_id: int = Depends(authenticate),
    session=Depends(get_session),
) -> list[dict]:
    """Every judgement, with its evidence."""
    limit = max(1, min(limit, 1000))
    offset = max(0, offset)

    results = evaluate_project(session, project_id, window_days=window_days)
    if verdict:
        results = [v for v in results if v.verdict == verdict]
    if safe_only:
        results = [v for v in results if v.safe_to_remove]

    return [_as_verdict_out(v) for v in results[offset : offset + limit]]


@app.post("/v1/check", response_model=CheckResult)
def check(
    payload: CheckRequest,
    project_id: int = Depends(authenticate),
    session=Depends(get_session),
) -> dict:
    """Is it safe to remove these fields?

    Always returns HTTP 200. A non-2xx response would make "this change is
    unsafe" indistinguishable from "the service is down", and a gate that
    cannot tell those apart is a gate teams switch off.

    Fails closed: anything not explicitly safe to remove blocks, including a
    field APIAttic has never observed. No record is not the same as cleared.
    """
    verdicts = evaluate_project(session, project_id, window_days=payload.window_days)
    by_identity = {(v.method, v.route, v.path): v for v in verdicts}

    blocking: list[dict] = []
    allowed: list[dict] = []

    for candidate in payload.removed:
        identity = (candidate.method.upper(), candidate.route, candidate.path)
        found = by_identity.get(identity)

        if found is None:
            blocking.append(
                {
                    "method": identity[0],
                    "route": identity[1],
                    "path": identity[2],
                    "verdict": "unknown",
                    "confidence": 0.0,
                    "safe_to_remove": False,
                    "recommendation": (
                        "Blocked: APIAttic has no record of this field. Absence of "
                        "a record is not evidence that nothing uses it."
                    ),
                    "evidence": {},
                }
            )
            continue

        (allowed if found.safe_to_remove else blocking).append(_as_verdict_out(found))

    return {
        "blocked": bool(blocking),
        "checked": len(payload.removed),
        "blocking": blocking,
        "allowed": allowed,
    }
