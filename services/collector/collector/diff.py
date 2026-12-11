"""Compare what an API declares against what it was observed doing.

Three outcomes:

    matched  declared and observed      — normal
    drift    observed, never declared   — undocumented behaviour clients may
                                          already depend on
    ghost    declared, never observed   — the documentation is lying

The classification itself is a pure function over two sets, so it is testable
without a database. The database functions only load the sets and call it.
"""

from dataclasses import dataclass, field

from sqlalchemy import select

from collector.models import Field, SpecField, SpecVersion
# Paths the SDK cannot currently observe. Request bodies are not captured
# (see Task 13), so "declared but not observed" proves nothing about them.
UNOBSERVABLE_PREFIXES = ("body.",)


@dataclass(frozen=True)
class FieldIdentity:
    """What uniquely names a field on an API."""

    method: str
    route: str
    path: str

    def as_dict(self) -> dict:
        return {"method": self.method, "route": self.route, "path": self.path}


@dataclass
class Comparison:
    """The result of putting declared and observed side by side."""

    matched: list[FieldIdentity] = field(default_factory=list)
    drift: list[FieldIdentity] = field(default_factory=list)
    ghost: list[FieldIdentity] = field(default_factory=list)
    unobservable: list[FieldIdentity] = field(default_factory=list)

    @property
    def summary(self) -> dict:
        return {
            "matched": len(self.matched),
            "drift": len(self.drift),
            "ghost": len(self.ghost),
            "unobservable": len(self.unobservable),
        }


def classify(
    declared: set[FieldIdentity],
    observed: set[FieldIdentity],
    unobservable_prefixes: tuple = UNOBSERVABLE_PREFIXES,
) -> Comparison:
    """Pure set comparison. No database, no clock, no side effects.

    Declared fields the SDK has no way of seeing are reported separately
    rather than as ghosts: absence of evidence is not evidence of absence.
    """
    missing = declared - observed
    unobservable = {i for i in missing if i.path.startswith(unobservable_prefixes)}

    return Comparison(
        matched=sorted(declared & observed, key=_sort_key),
        drift=sorted(observed - declared, key=_sort_key),
        ghost=sorted(missing - unobservable, key=_sort_key),
        unobservable=sorted(unobservable, key=_sort_key),
    )


def _sort_key(identity: FieldIdentity) -> tuple:
    return (identity.route, identity.method, identity.path)


def latest_spec_version(session, project_id: int) -> int | None:
    """Return the most recently uploaded spec version id for a project."""
    return session.execute(
        select(SpecVersion.id)
        .where(SpecVersion.project_id == project_id)
        .order_by(SpecVersion.uploaded_at.desc(), SpecVersion.id.desc())
        .limit(1)
    ).scalar()


def declared_identities(session, spec_version_id: int) -> set[FieldIdentity]:
    rows = session.execute(
        select(SpecField.method, SpecField.route, SpecField.path).where(
            SpecField.spec_version_id == spec_version_id
        )
    ).all()
    return {FieldIdentity(*row) for row in rows}


def observed_identities(session, project_id: int) -> set[FieldIdentity]:
    rows = session.execute(
        select(Field.method, Field.route, Field.path).where(
            Field.project_id == project_id
        )
    ).all()
    return {FieldIdentity(*row) for row in rows}


def compare_project(
    session, project_id: int, spec_version_id: int | None = None
) -> Comparison:
    """Compare a project's latest (or given) spec against everything observed."""
    version_id = spec_version_id or latest_spec_version(session, project_id)
    if version_id is None:
        raise ValueError(f"project {project_id} has no specification loaded")

    return classify(
        declared=declared_identities(session, version_id),
        observed=observed_identities(session, project_id),
    )


def diff_spec_versions(session, old_version_id: int, new_version_id: int) -> dict:
    """What a specification change adds and removes.

    The CI gate in Task 22 asks for `removed` and then checks whether anything
    on that list is still being used.
    """
    old = declared_identities(session, old_version_id)
    new = declared_identities(session, new_version_id)
    return {
        "added": sorted(new - old, key=_sort_key),
        "removed": sorted(old - new, key=_sort_key),
        "unchanged": len(old & new),
    }

