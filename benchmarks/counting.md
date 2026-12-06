# Counting: exact dictionary vs Count-Min Sketch

Produced by `benchmarks/counting_benchmark.py` on the development machine
(Dell Vostro 3420, i5-1235U, 8 GB RAM, Windows 11, Python 3.10).

Sketch sized for epsilon=0.001, delta=0.01.

Relative error is `(estimate - true) / true`. A sketch never
underestimates, so every error is zero or positive.

| Distinct keys | Exact (KB) | Sketch (KB) | Sketch grid (KB) | Exact estimates | Mean error | p95 error | Max error |
|---|---|---|---|---|---|---|---|
| 1,000 | 54.9 | 56.9 | 53.1 | 99.7% | 0.12% | 0.00% | 100.00% |
| 10,000 | 436.6 | 54.7 | 53.1 | 11.2% | 207.88% | 700.00% | 2520.00% |
| 100,000 | 7745.1 | 54.5 | 53.1 | 0.0% | 7173.27% | 16980.00% | 93220.00% |
