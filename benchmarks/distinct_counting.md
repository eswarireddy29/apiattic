# Distinct counting: is HyperLogLog justified?

Measured against the project's own database on the development machine.

| Measure | Value | Exact query time |
|---|---|---|
| distinct consumers | 4 | 2.72 ms |
| distinct field paths | 66 | 2.37 ms |
| distinct field identities | 98 | 0.43 ms |
| usage bucket rows | 227 | 2.94 ms |
| distinct consumers per field (max) | 3 | 2.24 ms |
