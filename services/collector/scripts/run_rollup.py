"""Run the rollup and retention jobs.

    python scripts/run_rollup.py
    python scripts/run_rollup.py --rollup-after-days 3 --retain-days 30
    python scripts/run_rollup.py --dry-run

Intended to be run on a schedule. In deployment (Task 26) this becomes a
scheduled job rather than a manual command.
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collector.database import SessionLocal  # noqa: E402
from collector.rollup import (  # noqa: E402
    DEFAULT_RETAIN_DAYS,
    DEFAULT_ROLLUP_AFTER_DAYS,
    purge_old_buckets,
    rollup_hours_to_days,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compact and prune usage history.")
    parser.add_argument(
        "--rollup-after-days", type=int, default=DEFAULT_ROLLUP_AFTER_DAYS
    )
    parser.add_argument("--retain-days", type=int, default=DEFAULT_RETAIN_DAYS)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would change, then roll back",
    )
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    with SessionLocal() as session:
        rolled = rollup_hours_to_days(session, args.rollup_after_days)
        purged = purge_old_buckets(session, args.retain_days)

        if args.dry_run:
            session.rollback()
            print("dry run — nothing was changed")
        else:
            session.commit()

    print(
        f"hourly rows compacted: {rolled['hours_compacted']} (cutoff {rolled['cutoff']})"
    )
    print(f"rows purged:           {purged['rows_purged']} (cutoff {purged['cutoff']})")


if __name__ == "__main__":
    main()
