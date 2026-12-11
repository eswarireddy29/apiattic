"""Print the declared-versus-observed report for a project.

    python scripts/report_drift.py demo-api
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from collector.database import SessionLocal  # noqa: E402
from collector.diff import compare_project  # noqa: E402
from collector.models import Project  # noqa: E402


def show(title: str, identities, limit: int) -> None:
    print(f"\n{title} ({len(identities)})")
    print("-" * 72)
    for identity in identities[:limit]:
        print(f"  {identity.method:<6} {identity.route:<28} {identity.path}")
    if len(identities) > limit:
        print(f"  ... and {len(identities) - limit} more")


def main() -> None:
    parser = argparse.ArgumentParser(description="Report drift and ghost fields.")
    parser.add_argument("project", help="project name, e.g. demo-api")
    parser.add_argument("--limit", type=int, default=15, help="rows to show per group")
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    with SessionLocal() as session:
        project_id = session.execute(
            select(Project.id).where(Project.name == args.project)
        ).scalar()
        if project_id is None:
            raise SystemExit(f"no project named {args.project!r}")

        comparison = compare_project(session, project_id)

    print(f"project: {args.project}")
    print(f"summary: {comparison.summary}")
    show("DRIFT — observed but never declared", comparison.drift, args.limit)
    show("GHOST — declared but never observed", comparison.ghost, args.limit)
    show("UNOBSERVABLE — declared, and the SDK cannot see it", comparison.unobservable, args.limit)
    show("MATCHED — declared and observed", comparison.matched, args.limit)


if __name__ == "__main__":
    main()
