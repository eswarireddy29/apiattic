"""Create a project and print a new API key. Run once per observed API.

    python scripts/create_project.py demo-api

The key is shown exactly once. Only its hash is stored.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collector.database import SessionLocal  # noqa: E402
from collector.models import ApiKey, Project  # noqa: E402
from collector.security import generate_api_key, hash_api_key  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a project and an API key.")
    parser.add_argument("name", help="project name, e.g. demo-api")
    parser.add_argument("--label", default="local-dev", help="label for this key")
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    key = generate_api_key()

    with SessionLocal() as session:
        project = session.query(Project).filter(Project.name == args.name).one_or_none()
        if project is None:
            project = Project(name=args.name)
            session.add(project)
            session.flush()
        session.add(
            ApiKey(project_id=project.id, key_hash=hash_api_key(key), label=args.label)
        )
        session.commit()
        project_id = project.id

    print(f"project: {args.name} (id {project_id})")
    print(f"API key: {key}")
    print("Store it now — only its hash is saved, so it cannot be shown again.")


if __name__ == "__main__":
    main()
