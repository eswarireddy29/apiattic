"""Issue an additional API key for an existing project.

    python scripts/issue_key.py demo-api --label dashboard --read-only

A read-only key authenticates for the reporting endpoints but is refused by
/v1/ingest, so it is the right key to ship to a browser.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collector.database import SessionLocal  # noqa: E402
from collector.models import ApiKey, Project  # noqa: E402
from collector.security import generate_api_key, hash_api_key  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Issue an API key for a project.")
    parser.add_argument("name", help="project name, e.g. demo-api")
    parser.add_argument("--label", default="extra", help="label for this key")
    parser.add_argument(
        "--read-only",
        action="store_true",
        dest="read_only",
        help="issue a key that cannot write",
    )
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    key = generate_api_key()

    with SessionLocal() as session:
        project = session.query(Project).filter(Project.name == args.name).one_or_none()
        if project is None:
            raise SystemExit(f"no project named {args.name}")
        session.add(
            ApiKey(
                project_id=project.id,
                key_hash=hash_api_key(key),
                label=args.label,
                read_only=args.read_only,
            )
        )
        session.commit()

    kind = "read-only" if args.read_only else "read-write"
    print(f"project: {args.name}")
    print(f"{kind} API key: {key}")
    print("Store it now — only its hash is saved, so it cannot be shown again.")

if __name__ == "__main__":
    main()
