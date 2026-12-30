"""The APIAttic schema.

Fixed-shape data gets real columns, so the database can index and validate it.
Only a verdict's evidence is JSONB, because its shape will keep changing as the
engine improves.
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from collector.database import Base


class Project(Base):
    """One observed API."""

    __tablename__ = "project"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates="project")
    consumers: Mapped[list["Consumer"]] = relationship(back_populates="project")
    fields: Mapped[list["Field"]] = relationship(back_populates="project")


class ApiKey(Base):
    """A hashed credential for one project. The key itself is never stored."""

    __tablename__ = "api_key"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_only: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    project: Mapped[Project] = relationship(back_populates="api_keys")


class Consumer(Base):
    """One named client of the observed API, e.g. mobile-ios."""

    __tablename__ = "consumer"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_consumer_project_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    first_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    project: Mapped[Project] = relationship(back_populates="consumers")


class Field(Base):
    """One observed field path on one route. The dictionary everything else references."""

    __tablename__ = "field"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "method",
            "route",
            "path",
            "signal_type",
            name="uq_field_identity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    route: Mapped[str] = mapped_column(String(255), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    signal_type: Mapped[str] = mapped_column(String(16), nullable=False)
    first_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    project: Mapped[Project] = relationship(back_populates="fields")


class UsageBucket(Base):
    """Counts for one field, one consumer, one time bucket.

    The unique constraint is what makes ingest idempotent at the row level: a
    replayed batch updates the existing row instead of inserting a second one.
    """

    __tablename__ = "usage_bucket"
    __table_args__ = (
        UniqueConstraint(
            "field_id",
            "consumer_id",
            "bucket_start",
            "bucket_size",
            name="uq_usage_bucket_identity",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    field_id: Mapped[int] = mapped_column(
        ForeignKey("field.id", ondelete="CASCADE"), nullable=False, index=True
    )
    consumer_id: Mapped[int] = mapped_column(
        ForeignKey("consumer.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bucket_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    bucket_size: Mapped[str] = mapped_column(
        String(8), nullable=False, default="hour", server_default="'hour'"
    )
    count: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    sample_rate: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0, server_default="1.0"
    )
    last_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class IngestBatch(Base):
    """Batch ids already processed, so a retried batch is not counted twice."""

    __tablename__ = "ingest_batch"
    __table_args__ = (
        UniqueConstraint("project_id", "batch_id", name="uq_ingest_batch_identity"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class SpecVersion(Base):
    """One uploaded OpenAPI document."""

    __tablename__ = "spec_version"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(
        String(100), nullable=False, default="manual", server_default="'manual'"
    )
    raw: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SpecField(Base):
    """A field the spec declares. Compared against observed fields."""

    __tablename__ = "spec_field"
    __table_args__ = (
        UniqueConstraint(
            "spec_version_id", "method", "route", "path", name="uq_spec_field_identity"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    spec_version_id: Mapped[int] = mapped_column(
        ForeignKey("spec_version.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    route: Mapped[str] = mapped_column(String(255), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    deprecated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )


class Verdict(Base):
    """The engine's conclusion about one field, with its evidence."""

    __tablename__ = "verdict"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    field_id: Mapped[int] = mapped_column(
        ForeignKey("field.id", ondelete="CASCADE"), nullable=False, index=True
    )
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0.0"
    )
    evidence: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
