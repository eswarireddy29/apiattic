# APIAttic

Field-level REST API usage monitoring and safe-deprecation recommendations.

APIAttic observes a REST API's real traffic, records which fields and endpoints
are actually exercised and by which consumers, and answers one question with
evidence: *is it safe to remove this?*

## Status

In development. See `docs/architecture.md` for the design and
`docs/roadmap.md` for progress.

## What APIAttic can and cannot prove

- A server-side SDK proves a field was **included in a response**. It does not
  prove the client **read** it. These signals are recorded separately.
- Request-side signals (query parameters, request-body fields, sparse-fieldset
  selections) do prove consumer intent, and are weighted accordingly.
- Observations are sampled. Zero observations are never treated as proof that a
  field is unused; every verdict carries its monitoring coverage and the
  smallest usage level it can statistically rule out.

## Repository layout

| Path | Contents |
|---|---|
| `packages/sdk-python` | Instrumentation SDK installed into the observed API |
| `services/collector` | FastAPI ingest, storage and verdict service |
| `apps/demo-api` | Sample API and traffic simulator used for development |
| `apps/dashboard` | React + Vite dashboard |
| `action` | GitHub Action enforcing the CI gate |
| `docs` | Architecture, security and performance documentation |

## License

MIT
