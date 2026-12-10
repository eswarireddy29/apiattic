"""Does APIAttic need HyperLogLog?

Measures the real distinct-count cardinalities in the database and how long
exact counting takes, so the decision rests on numbers from this project
rather than on what the structure is famous for.

Writes benchmarks/distinct_counting.md.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "collector"))

import sqlalchemy  # noqa: E402

from collector.database import DATABASE_URL, make_engine  # noqa: E402

QUERIES = {
    "distinct consumers": "SELECT COUNT(DISTINCT name) FROM consumer",
    "distinct field paths": "SELECT COUNT(DISTINCT path) FROM field",
    "distinct field identities": "SELECT COUNT(*) FROM field",
    "usage bucket rows": "SELECT COUNT(*) FROM usage_bucket",
    "distinct consumers per field (max)": (
        "SELECT COALESCE(MAX(c), 0) FROM ("
        " SELECT COUNT(DISTINCT consumer_id) AS c FROM usage_bucket GROUP BY field_id"
        ") t"
    ),
}


def main() -> None:
    if not DATABASE_URL:
        raise SystemExit("DATABASE_URL is not set; check your .env file")

    engine = make_engine()
    results = []

    with engine.connect() as connection:
        for label, sql in QUERIES.items():
            started = time.perf_counter()
            value = connection.execute(sqlalchemy.text(sql)).scalar()
            elapsed_ms = (time.perf_counter() - started) * 1000
            results.append((label, value, elapsed_ms))
            print(f"{label:<36} {value:>10,}   {elapsed_ms:>8.2f} ms")

    lines = [
        "# Distinct counting: is HyperLogLog justified?",
        "",
        "Measured against the project's own database on the development machine.",
        "",
        "| Measure | Value | Exact query time |",
        "|---|---|---|",
    ]
    lines += [f"| {label} | {value:,} | {ms:.2f} ms |" for label, value, ms in results]

    output = ROOT / "benchmarks" / "distinct_counting.md"
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWritten to {output}")


if __name__ == "__main__":
    main()
