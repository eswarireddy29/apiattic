"""The collector service: receive batches, verify, store. Nothing else."""

import logging

from fastapi import Depends, FastAPI, Header, HTTPException
from sqlalchemy import select

from collector.database import SessionLocal
from collector.ingest import record_batch
from collector.models import ApiKey
from collector.schemas import IngestBatchIn, IngestResult
from collector.security import hash_api_key

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
logger = logging.getLogger("apiattic.collector")

app = FastAPI(title="APIAttic collector", version="0.1.0")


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


@app.post("/v1/ingest", response_model=IngestResult)
def ingest(
    batch: IngestBatchIn,
    project_id: int = Depends(authenticate),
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
