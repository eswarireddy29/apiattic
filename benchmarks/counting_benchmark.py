"""Measure exact counting against Count-Min Sketch on APIAttic-shaped data.

Writes benchmarks/counting.md. Every number in that file comes from this
script running on this machine — none are quoted from anywhere else.
"""

import statistics
import sys
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))

from apiattic_sdk.sketch import CountMinSketch  # noqa: E402

CARDINALITIES = [1_000, 10_000, 100_000]
EPSILON = 0.001
DELTA = 0.01


def make_workload(distinct_keys: int) -> dict[str, int]:
    """Build a realistic key set with a skewed count distribution.

    Real APIs are heavily skewed: a few fields are read constantly, most are
    read rarely. A uniform workload would flatter the sketch unrealistically.
    """
    workload = {}
    for index in range(distinct_keys):
        route = f"/resource{index % 50}/{{id}}"
        path = f"level1.level2.field_{index}"
        key = f"client{index % 5}|GET|{route}|{path}|response"
        rank = (index % 1000) + 1
        workload[key] = max(1, int(10_000 / (rank**1.1)))
    return workload


def measure_exact(workload: dict[str, int]) -> dict:
    tracemalloc.start()
    counts: dict[str, int] = {}
    for key, count in workload.items():
        counts[key] = counts.get(key, 0) + count
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"bytes": peak, "counts": counts}


def measure_sketch(workload: dict[str, int]) -> dict:
    tracemalloc.start()
    sketch = CountMinSketch.from_error_bounds(epsilon=EPSILON, delta=DELTA)
    for key, count in workload.items():
        sketch.add(key, count)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    errors = []
    exact_hits = 0
    for key, true_count in workload.items():
        estimate = sketch.estimate(key)
        assert estimate >= true_count, "a sketch must never underestimate"
        if estimate == true_count:
            exact_hits += 1
        errors.append((estimate - true_count) / true_count)

    errors.sort()
    return {
        "bytes": peak,
        "grid_bytes": sketch.memory_bytes(),
        "width": sketch.width,
        "depth": sketch.depth,
        "exact_fraction": exact_hits / len(workload),
        "mean_error": statistics.fmean(errors),
        "p95_error": errors[int(0.95 * (len(errors) - 1))],
        "max_error": errors[-1],
    }


def main() -> None:
    lines = [
        "# Counting: exact dictionary vs Count-Min Sketch",
        "",
        "Produced by `benchmarks/counting_benchmark.py` on the development machine",
        "(Dell Vostro 3420, i5-1235U, 8 GB RAM, Windows 11, Python 3.10).",
        "",
        f"Sketch sized for epsilon={EPSILON}, delta={DELTA}.",
        "",
        "Relative error is `(estimate - true) / true`. A sketch never",
        "underestimates, so every error is zero or positive.",
        "",
        "| Distinct keys | Exact (KB) | Sketch (KB) | Sketch grid (KB) | Exact estimates | Mean error | p95 error | Max error |",
        "|---|---|---|---|---|---|---|---|",
    ]

    for distinct_keys in CARDINALITIES:
        workload = make_workload(distinct_keys)
        exact = measure_exact(workload)
        sketch = measure_sketch(workload)
        lines.append(
            f"| {distinct_keys:,} "
            f"| {exact['bytes'] / 1024:.1f} "
            f"| {sketch['bytes'] / 1024:.1f} "
            f"| {sketch['grid_bytes'] / 1024:.1f} "
            f"| {sketch['exact_fraction'] * 100:.1f}% "
            f"| {sketch['mean_error'] * 100:.2f}% "
            f"| {sketch['p95_error'] * 100:.2f}% "
            f"| {sketch['max_error'] * 100:.2f}% |"
        )
        print(
            f"{distinct_keys:>7,} keys  "
            f"exact {exact['bytes'] / 1024:>9.1f} KB   "
            f"sketch grid {sketch['grid_bytes'] / 1024:>7.1f} KB   "
            f"exact estimates {sketch['exact_fraction'] * 100:>5.1f}%   "
            f"p95 error {sketch['p95_error'] * 100:>8.2f}%"
        )

    output = ROOT / "benchmarks" / "counting.md"
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWritten to {output}")


if __name__ == "__main__":
    main()
