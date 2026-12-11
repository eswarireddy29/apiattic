"""Compute and optionally store verdicts for a project.

python scripts/run_verdicts.py demo-api
python scripts/run_verdicts.py demo-api --window-days 30 --store
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from collector.database import SessionLocal  # noqa: E402
from collector.models import Project  # noqa: E402
from collector.verdict import evaluate_project, store_verdicts  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute deprecation verdicts.")
    parser.add_argument("project")
    parser.add_argument("--window-days", type=int, default=14)
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--store", action="store_true", help="persist the verdicts")
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    with SessionLocal() as session:
        project_id = session.execute(
            select(Project.id).where(Project.name == args.project)
        ).scalar()
        if project_id is None:
            raise SystemExit(f"no project named {args.project!r}")

        verdicts = evaluate_project(session, project_id, window_days=args.window_days)
        if args.store:
            stored = store_verdicts(session, project_id, verdicts)
            session.commit()
            print(f"stored {stored} verdicts\n")

    print(f"project: {args.project}   window: {args.window_days} days")
    print(f"summary: {dict(Counter(v.verdict for v in verdicts))}\n")

    removable = [v for v in verdicts if v.safe_to_remove]
    print(f"SAFE TO REMOVE ({len(removable)})")
    print("-" * 78)
    for verdict in removable[: args.limit]:
        print(f"  {verdict.method:<5} {verdict.route:<28} {verdict.path}")
        print(f"        confidence {verdict.confidence:.4f} — {verdict.recommendation}")
    if len(removable) > args.limit:
        print(f"  ... and {len(removable) - args.limit} more")


if __name__ == "__main__":
    main()
