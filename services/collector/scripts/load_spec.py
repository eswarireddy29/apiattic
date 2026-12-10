"""Load an OpenAPI document into APIAttic.

python scripts/load_spec.py demo-api --url http://127.0.0.1:8001/openapi.json
python scripts/load_spec.py demo-api --file ..\\..\\openapi.yaml
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from collector.database import SessionLocal  # noqa: E402
from collector.models import Project  # noqa: E402
from collector.openapi import store_spec  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Load an OpenAPI spec for a project.")
    parser.add_argument("project", help="project name, e.g. demo-api")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="fetch the spec from a running API")
    source.add_argument("--file", help="read the spec from a local file")
    args = parser.parse_args()

    if SessionLocal is None:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    if args.url:
        import httpx

        raw = httpx.get(args.url, timeout=10.0).text
        origin = args.url
    else:
        raw = Path(args.file).read_text(encoding="utf-8")
        origin = args.file

    with SessionLocal() as session:
        project_id = session.execute(
            select(Project.id).where(Project.name == args.project)
        ).scalar()
        if project_id is None:
            raise SystemExit(f"no project named {args.project!r}")

        result = store_spec(session, project_id, raw, source=origin)
        session.commit()

    print(
        f"{result['status']}: spec version {result['spec_version_id']}, "
        f"{result['fields']} declared fields"
    )


if __name__ == "__main__":
    main()
