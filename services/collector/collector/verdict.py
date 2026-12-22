"""Turn observations into judgements, with the arithmetic that justifies them.

Every verdict carries the evidence it was derived from. A recommendation an
engineer cannot audit is a recommendation they should not act on.

The central question is not "did we see this field?" but "would we have seen
it if it were being used?". With sampling rate p and n requests on a route,
the chance of noticing a field used on every request is 1 - (1-p)^n. When that
number is low, the only honest verdict is insufficient-evidence.

A second limit matters just as much: a consumer that never names the fields it
wants cannot be observed at all. On a route where no consumer uses a sparse
fieldset, "never requested" is not evidence of non-use.
"""

import math
from collections import Counter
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
REMOVAL_CONFIDENCE_FLOOR = 0.95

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
    naming_consumers: int = 0
    route_consumers: int = 0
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


def detect_envelope(response_paths: set[str]) -> str:
    """Find a collection envelope such as "items[*]." if the route has one.

    A list endpoint wraps its resources: {page, limit, total, items: [...]}.
    A consumer asking for ?fields=id means the resource's id, which lives at
    items[*].id. Without this, every enveloped field looks unrequested.

    Heuristic, and documented as one: the prefix must cover at least half the
    route's response paths, so a single nested array does not hijack a route
    that is not actually a collection.
    """
    if not response_paths:
        return ""
    counts = Counter(
        path.split("[*].", 1)[0] + "[*]." for path in response_paths if "[*]." in path
    )
    if not counts:
        return ""
    prefix, hits = counts.most_common(1)[0]
    return prefix if hits >= max(2, len(response_paths) // 2) else ""


def resolve_request_target(
    name: str, response_paths: set[str], envelope: str
) -> str | None:
    """Map a sparse-fieldset name onto the response path it actually refers to."""
    if name in response_paths:
        return name
    if envelope and (envelope + name) in response_paths:
        return envelope + name
    return None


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
        "naming_consumers": evidence.naming_consumers,
        "route_consumers": evidence.route_consumers,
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
    coverage = (
        f"Every request on this route was observed over {window_days} days."
        if evidence.sample_rate >= 1.0
        else f"Used fewer than {floor} times in {window_days} days at this sampling rate."
    )

    if evidence.response_count > 0:
        if evidence.naming_consumers == 0:
            return made(
                INSUFFICIENT,
                0.0,
                False,
                "Cannot judge: no consumer of this route ever names the fields it "
                "wants, so what they actually read is invisible from the server.",
            )

        observable_share = evidence.naming_consumers / max(evidence.route_consumers, 1)
        confidence = power * observable_share
        unnamed = evidence.route_consumers - evidence.naming_consumers
        caveat = (
            f" {unnamed} of {evidence.route_consumers} consumers never name fields, "
            "so their use of it cannot be observed."
            if unnamed > 0
            else ""
        )
        return made(
            EXPOSED_ONLY,
            confidence,
            confidence >= REMOVAL_CONFIDENCE_FLOOR,
            f"Removal candidate: shipped in responses but never requested. "
            f"{coverage}{caveat}",
        )

    return made(
        DEAD,
        power,
        True,
        f"Removal candidate: no observations of any kind in {window_days} days. "
        f"{coverage}",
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


def _empty_cell(rate: float = 1.0) -> dict:
    return {
        "request": 0,
        "response": 0,
        "consumers": 0,
        "request_consumers": 0,
        "last_seen": None,
        "rate": rate,
    }


def _promote_fieldset_requests(merged: dict) -> None:
    """Attach sparse-fieldset request signals to the response paths they name.

    Scoped to (method, route), not route alone: GET /orders returns a list
    envelope while POST /orders returns a single resource, so merging their
    response shapes makes every bare name look like a direct match and the
    promotion never happens.

    Mutates `merged` in place. The original bare-name entry is kept, because
    it is a real observed signal, but the enveloped path now carries the
    request evidence too.
    """
    for method, route in {(m, r) for (m, r, _path) in merged}:
        response_paths = {
            path
            for (m2, r2, path), entry in merged.items()
            if m2 == method and r2 == route and entry["response"] > 0
        }
        envelope = detect_envelope(response_paths)
        if not envelope:
            continue

        for (m2, r2, path), entry in list(merged.items()):
            if (m2, r2) != (method, route) or entry["request"] <= 0:
                continue
            if path.startswith(("query.", "body.")):
                continue
            target = resolve_request_target(path, response_paths, envelope)
            if target is None or target == path:
                continue
            destination = merged.setdefault(
                (method, route, target), _empty_cell(entry["rate"])
            )
            destination["request"] += entry["request"]
            destination["consumers"] = max(destination["consumers"], entry["consumers"])


def collect_evidence(
    session, project_id: int, window_days: int = DEFAULT_WINDOW_DAYS, now=None
) -> list[FieldEvidence]:
    """Assemble per-field evidence from usage and the latest specification."""
    reference = now or datetime.now(timezone.utc)
    since = reference - timedelta(days=window_days)

    merged: dict[tuple, dict] = {}
    for row in session.execute(_USAGE_SQL, {"project_id": project_id, "since": since}):
        entry = merged.setdefault((row.method, row.route, row.path), _empty_cell())
        entry[row.signal_type] = entry.get(row.signal_type, 0) + int(row.total)
        entry["consumers"] = max(entry["consumers"], int(row.consumers))
        if row.signal_type == "request":
            entry["request_consumers"] = max(
                entry["request_consumers"], int(row.consumers)
            )
        entry["rate"] = float(row.rate)
        if row.last_seen and (
            entry["last_seen"] is None or row.last_seen > entry["last_seen"]
        ):
            entry["last_seen"] = row.last_seen

    # Count consumers that genuinely named fields. This must happen before
    # promotion, which copies enveloped consumer counts onto those paths and
    # would otherwise make a route look fully observable when it is not.
    naming_consumers: dict[tuple, int] = {}
    for (method, route, path), entry in merged.items():
        named_by = entry.get("request_consumers", 0)
        if named_by > 0 and not path.startswith(("query.", "body.")):
            key = (method, route)
            naming_consumers[key] = max(naming_consumers.get(key, 0), named_by)

    _promote_fieldset_requests(merged)

    spec_version_id = latest_spec_version(session, project_id)
    declared = (
        declared_identities(session, spec_version_id) if spec_version_id else set()
    )
    for identity in declared:
        merged.setdefault(
            (identity.method, identity.route, identity.path), _empty_cell()
        )

    route_totals: dict[str, int] = {}
    route_consumers: dict[tuple, int] = {}
    for (method, route, path), entry in merged.items():
        seen = entry["request"] + entry["response"]
        route_totals[route] = max(route_totals.get(route, 0), seen)
        key = (method, route)
        route_consumers[key] = max(route_consumers.get(key, 0), entry["consumers"])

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
            naming_consumers=naming_consumers.get((method, route), 0),
            route_consumers=route_consumers.get((method, route), 0),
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
