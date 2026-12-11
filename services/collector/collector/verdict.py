"""Turn observations into judgements, with the arithmetic that justifies them.

Every verdict carries the evidence it was derived from. A recommendation an
engineer cannot audit is a recommendation they should not act on.

The central question is not "did we see this field?" but "would we have seen
it if it were being used?". With sampling rate p and n requests on a route,
the chance of noticing a field used on every request is 1 - (1-p)^n. When that
number is low, the only honest verdict is insufficient-evidence.
"""

import math
from dataclasses import dataclass, field as dataclass_field
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from collector.diff import (
    UNOBSERVABLE_PREFIXES,
    declared_identities,
    latest_spec_version,
)

DEFAULT_WINDOW_DAYS = 14
DEFAULT_MIN_ROUTE_OBSERVATIONS = 50
DEFAULT_CONFIDENCE_TARGET = 0.99

IN_USE = "in-use"
EXPOSED_ONLY = "exposed-only"
DEAD = "dead"
INSUFFICIENT = "insufficient-evidence"
UNOBSERVABLE = "unobservable"


@dataclass(frozen=True)
class FieldEvidence:
    """Everything known about one field inside the window."""

    method: str
    route: str
    path: str
    request_count: int = 0
    response_count: int = 0
    consumers: int = 0
    last_seen: datetime | None = None
    sample_rate: float = 1.0
    route_observations: int = 0
    declared: bool = False

    @property
    def observable(self) -> bool:
        return not self.path.startswith(UNOBSERVABLE_PREFIXES)


@dataclass(frozen=True)
class Verdict:
    method: str
    route: str
    path: str
    verdict: str
    confidence: float
    safe_to_remove: bool
    recommendation: str
    evidence: dict = dataclass_field(default_factory=dict)


def detection_power(sample_rate: float, observations: int) -> float:
    """Chance of noticing a field used on every request of a route."""
    if observations <= 0 or sample_rate <= 0:
        return 0.0
    if sample_rate >= 1.0:
        return 1.0
    return 1.0 - (1.0 - sample_rate) ** observations


def min_detectable_uses(
    sample_rate: float, confidence: float = DEFAULT_CONFIDENCE_TARGET
) -> float:
    """Smallest usage level that can be ruled out at the given confidence."""
    if sample_rate >= 1.0:
        return 1
    if sample_rate <= 0:
        return math.inf
    return math.ceil(math.log(1 - confidence) / math.log(1 - sample_rate))


def evaluate(
    evidence: FieldEvidence,
    window_days: int = DEFAULT_WINDOW_DAYS,
    min_route_observations: int = DEFAULT_MIN_ROUTE_OBSERVATIONS,
    confidence_target: float = DEFAULT_CONFIDENCE_TARGET,
) -> Verdict:
    """Judge one field. Pure: no database, no clock."""
    power = detection_power(evidence.sample_rate, evidence.route_observations)
    detail = {
        "request_count": evidence.request_count,
        "response_count": evidence.response_count,
        "consumers": evidence.consumers,
        "last_seen": evidence.last_seen.isoformat() if evidence.last_seen else None,
        "sample_rate": round(evidence.sample_rate, 4),
        "route_observations": evidence.route_observations,
        "route_observations_note": "approximated by the most-observed field on this route",
        "declared": evidence.declared,
        "detection_power": round(power, 6),
        "min_detectable_uses": min_detectable_uses(evidence.sample_rate),
        "window_days": window_days,
    }

    def made(name, confidence, safe, recommendation):
        return Verdict(
            method=evidence.method,
            route=evidence.route,
            path=evidence.path,
            verdict=name,
            confidence=round(confidence, 6),
            safe_to_remove=safe,
            recommendation=recommendation,
            evidence=detail,
        )

    if not evidence.observable:
        return made(
            UNOBSERVABLE,
            0.0,
            False,
            "Cannot assess: the SDK does not capture this kind of signal.",
        )

    if evidence.request_count > 0:
        who = (
            f"{evidence.consumers} consumer(s)" if evidence.consumers else "a consumer"
        )
        extra = (
            " Only one consumer uses it, so removal could be coordinated."
            if evidence.consumers == 1
            else ""
        )
        return made(IN_USE, 1.0, False, f"Keep: explicitly requested by {who}.{extra}")

    if (
        evidence.route_observations < min_route_observations
        or power < confidence_target
    ):
        return made(
            INSUFFICIENT,
            power,
            False,
            "Not enough traffic or coverage to judge. Collect more data before acting.",
        )

    floor = detail["min_detectable_uses"]

    if evidence.response_count > 0:
        return made(
            EXPOSED_ONLY,
            power,
            True,
            f"Removal candidate: shipped in responses but never requested. "
            f"Used fewer than {floor} times in {window_days} days at this sampling rate.",
        )

    return made(
        DEAD,
        power,
        True,
        f"Removal candidate: no observations of any kind in {window_days} days "
        f"(fewer than {floor} uses at this sampling rate).",
    )


# --- database layer --------------------------------------------------------

_USAGE_SQL = text(
    """
    SELECT f.method, f.route, f.path, f.signal_type,
           COALESCE(SUM(u.count), 0) AS total,
           MAX(u.last_seen) AS last_seen,
           COUNT(DISTINCT u.consumer_id) AS consumers,
           COALESCE(SUM(u.count * u.sample_rate) / NULLIF(SUM(u.count), 0), 1.0) AS rate
    FROM field f
    LEFT JOIN usage_bucket u
           ON u.field_id = f.id AND u.bucket_start >= :since
    WHERE f.project_id = :project_id
    GROUP BY f.method, f.route, f.path, f.signal_type
    """
)


def collect_evidence(
    session, project_id: int, window_days: int = DEFAULT_WINDOW_DAYS, now=None
) -> list[FieldEvidence]:
    """Assemble per-field evidence from usage and the latest specification."""
    reference = now or datetime.now(timezone.utc)
    since = reference - timedelta(days=window_days)

    merged: dict[tuple, dict] = {}
    for row in session.execute(_USAGE_SQL, {"project_id": project_id, "since": since}):
        key = (row.method, row.route, row.path)
        entry = merged.setdefault(
            key,
            {
                "request": 0,
                "response": 0,
                "consumers": 0,
                "last_seen": None,
                "rate": 1.0,
            },
        )
        entry[row.signal_type] = entry.get(row.signal_type, 0) + int(row.total)
        entry["consumers"] = max(entry["consumers"], int(row.consumers))
        entry["rate"] = float(row.rate)
        if row.last_seen and (
            entry["last_seen"] is None or row.last_seen > entry["last_seen"]
        ):
            entry["last_seen"] = row.last_seen

    spec_version_id = latest_spec_version(session, project_id)
    declared = (
        declared_identities(session, spec_version_id) if spec_version_id else set()
    )
    for identity in declared:
        merged.setdefault(
            (identity.method, identity.route, identity.path),
            {
                "request": 0,
                "response": 0,
                "consumers": 0,
                "last_seen": None,
                "rate": 1.0,
            },
        )

    route_totals: dict[str, int] = {}
    for (method, route, path), entry in merged.items():
        seen = entry["request"] + entry["response"]
        route_totals[route] = max(route_totals.get(route, 0), seen)

    declared_keys = {(i.method, i.route, i.path) for i in declared}

    return [
        FieldEvidence(
            method=method,
            route=route,
            path=path,
            request_count=entry["request"],
            response_count=entry["response"],
            consumers=entry["consumers"],
            last_seen=entry["last_seen"],
            sample_rate=entry["rate"],
            route_observations=route_totals.get(route, 0),
            declared=(method, route, path) in declared_keys,
        )
        for (method, route, path), entry in sorted(merged.items())
    ]


def evaluate_project(
    session, project_id: int, window_days: int = DEFAULT_WINDOW_DAYS, now=None
):
    """Judge every field of a project."""
    return [
        evaluate(evidence, window_days=window_days)
        for evidence in collect_evidence(session, project_id, window_days, now)
    ]


def store_verdicts(session, project_id: int, verdicts) -> int:
    """Persist verdicts for fields that exist in the observed dictionary.

    Declared-but-never-observed fields have no `field` row to attach to, so
    they are reported but not stored. Caller commits.
    """
    from collector.models import Field, Verdict as VerdictRow

    rows = session.execute(
        select(Field.id, Field.method, Field.route, Field.path).where(
            Field.project_id == project_id
        )
    ).all()
    field_ids = {(m, r, p): fid for fid, m, r, p in rows}

    stored = 0
    for verdict in verdicts:
        field_id = field_ids.get((verdict.method, verdict.route, verdict.path))
        if field_id is None:
            continue
        session.add(
            VerdictRow(
                field_id=field_id,
                verdict=verdict.verdict,
                confidence=verdict.confidence,
                evidence=verdict.evidence,
            )
        )
        stored += 1
    return stored
