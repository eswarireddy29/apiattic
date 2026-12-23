"""List or revoke API keys. Run when a key leaks or a consumer is retired.

    python scripts/revoke_key.py --list demo-api
    python scripts/revoke_key.py --revoke 3

Revoking sets revoked_at rather than deleting the row, so the audit trail of
which key was issued when, and when it was withdrawn, survives.
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collector.database import SessionLocal  # noqa: E402
from collector.models import ApiKey, Project  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="List or revoke API keys.")
    parser.add_argument("--list", metavar="PROJECT", help="list keys for a project")
    parser.add_argument(
        "--revoke", type=int, metavar="KEY_ID", help="revoke this key id"
    )
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")
    if not args.list and not args.revoke:
        raise SystemExit("give --list PROJECT or --revoke KEY_ID")

    with SessionLocal() as session:
        if args.list:
            project = (
                session.query(Project).filter(Project.name == args.list).one_or_none()
            )
            if project is None:
                raise SystemExit(f"no project named {args.list}")
            keys = session.query(ApiKey).filter(ApiKey.project_id == project.id).all()
            if not keys:
                print("no keys for this project")
            for key in keys:
                state = f"revoked {key.revoked_at}" if key.revoked_at else "active"
                print(
                    f"id {key.id}  label {key.label}  created {key.created_at}  {state}"
                )

        if args.revoke:
            key = session.get(ApiKey, args.revoke)
            if key is None:
                raise SystemExit(f"no key with id {args.revoke}")
            if key.revoked_at is not None:
                print(f"key {key.id} was already revoked at {key.revoked_at}")
                return
            key.revoked_at = datetime.now(timezone.utc)
            session.commit()
            print(f"key {key.id} ({key.label}) revoked")


if __name__ == "__main__":
    main()
