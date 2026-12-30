# APIAttic — Project Record

**Last updated:** 2026-12-02
**Last updated:** 2026-12-02
**Status:** Tasks 1, 1.5, 2 and 3 complete. Next: Task 4 — traffic simulator.REST API.

2. In the PHASE A table, change the Task 2 row to:
**Repo:** https://github.com/eswarireddy29/apiattic

> **To continue this project in a new chat:** paste this entire file, then add
> one line — "Resume at Task N."

---

## WHO I AM

- Final-year Integrated M.Tech Software Engineering student, 2027 batch.
- Target: Software Engineer (fresher) roles. This project is portfolio and
  interview material, not a college submission.
- Complete beginner in this stack: Python, FastAPI, REST APIs, JSON, middleware,
  SDK design, PostgreSQL, SQL, OpenAPI, React, Vite, GitHub Actions, CI/CD,
  Count-Min Sketch, HyperLogLog.
- Previous project: StreamGuard (real-time fraud detection), completed.

---

## HOW I WANT YOU TO WORK WITH ME

- **One task at a time.** Do not explain the next task until the current one is
  verified. But give **all sub-steps of the current task in one reply.**
- Every sub-step: where to run it, the exact command or code, expected output,
  how to verify.
- Keep code in its own clean blocks, separate from the steps, so I can
  copy-paste cleanly. Keep prose minimal.
- Explain every new term: what it is, why this project needs it, how it works.
- Never say vague things like "configure the environment" or "set up the API".
- On an error: ask for the full message, explain the cause, give the exact fix,
  verify before moving on.
- Never claim an unimplemented feature works. Never invent test results or
  performance numbers — they must come from real runs on my machine.
- If a proposed feature is unnecessary, say so and recommend better.
- **Zero cost.** No paid tools, APIs, hosting or services at any step. Free
  tiers only, no card.
- At the end of every task: write the entry into this file, commit, push.

---

## MY COMPUTER (verified 2026-12-01)

| Item | Value |
|---|---|
| Machine | Dell Vostro 3420 |
| CPU / RAM | 12th Gen Intel i5-1235U, 8 GB, integrated graphics, no GPU |
| OS | Windows 11 Home, PowerShell, VS Code 1.143.1 |
| Python | 3.10.8 |
| Node / npm | v24.16.0 / 11.13.0 |
| Git | 2.54.0 |
| Project path | `C:\Users\eshur\apiattic` |
| Not installed yet | PostgreSQL, Docker (arrive at Task 10) |

---

## THE PROJECT

**APIAttic — field-level REST API usage monitoring and safe-deprecation
recommendations.**

APIAttic watches a live REST API's real traffic, records which JSON fields and
endpoints are actually exercised and by which consumers, and answers one
question with evidence: *is it safe to remove this?*

**The problem:** teams cannot safely delete anything from a REST API because
nobody knows what is still being consumed. So dead fields stay forever, payloads
bloat, and removals break unknown clients.

**Why it is not a copy of something existing:** Apollo GraphOS and WunderGraph
Cosmo sell field-level usage analytics for **GraphQL** only, as commercial
managed services. APM tools give endpoint-level metrics, not field-level. No
free, self-hostable equivalent exists for plain REST + OpenAPI.

### ACCURACY RULES — these govern every design decision

1. **Exposure is not consumption.** A server-side SDK proves a field was
   *included in a response*, not that the client *read* it. Signals are stored
   with their type:
   - `request` (query params, request-body fields, `fields=` selections) —
     strong evidence of consumer intent
   - `response` (field present in what we sent) — weak; exposure only
   - `client` (optional future client-side hook) — strong, needs cooperation
2. **Zero observations never prove a field is unused.** Every verdict carries
   its monitoring coverage and the smallest usage level it can rule out, using
   `(1 - p)^k` where `p` is the sampling rate and `k` the true usage count.
3. **Monitoring must never break the observed API.** The SDK fails open: on
   collector failure it retries once, then drops the batch.
4. **Never store field values** — only field paths and counts.
5. **CI checks are configurable** — fail or warn, thresholds set by the user.

---

## STACK

| Layer | Choice | Why |
|---|---|---|
| SDK + services | Python 3.10, FastAPI | Async ingest, auto OpenAPI docs, already installed |
| HTTP client | httpx | Used by the SDK flusher and the traffic simulator |
| Database | PostgreSQL | Time-bucketed usage, real indexing and query-tuning work |
| Migrations | SQLAlchemy + Alembic | Versioned schema, industry standard |
| Frontend | React + Vite | Real component work; Vite is fast on 8 GB |
| CI | GitHub Actions | Free on public repos; the CI gate is the project's differentiator |
| Testing | pytest, Schemathesis | Unit, integration and property-based API testing |
| Hosting | Neon + Render/HF Spaces + Vercel | Free tiers, no card |

---

## ARCHITECTURE

**Observation flow:** Your API + APIAttic SDK → Collector service → PostgreSQL →
Verdict engine → Dashboard and CI gate.

| # | Component | Responsibility |
|---|---|---|
| 1 | SDK (in-process) | Sample requests/responses, convert JSON to field paths, aggregate locally, flush async, never block |
| 2 | Collector (FastAPI) | Authenticate project, validate, deduplicate batches, store usage buckets |
| 3 | PostgreSQL | Field dictionary, hourly usage buckets, daily rollups, OpenAPI specs |
| 4 | Verdict engine | Join spec fields × usage window → verdict + evidence + confidence |
| 5 | Consumers | React dashboard and the GitHub Actions CI gate |

**Decision flow:** PR edits `openapi.yaml` → Action diffs old vs new spec →
`POST /v1/check` → engine returns verdicts with evidence → Action comments on
the PR and passes or fails the check.

**Tables:** `project`, `api_key`, `client`, `field`, `usage_bucket`,
`spec_version`, `spec_field`, `verdict`.

**Verdicts:** `hot`, `cooling`, `single-consumer`, `dead`, `drift` (sent but not
declared), `ghost` (declared but never sent), `insufficient-evidence`.

**Repo layout:** `packages/sdk-python`, `services/collector`, `apps/demo-api`,
`apps/dashboard`, `action`, `docs`, `tests`, `benchmarks`.

---

## TASK LIST

✅ done · 🔄 in progress · ⬜ not started

### PHASE A — FOUNDATION
| # | Task | Status |
|---|---|---|
| 1 | Environment and project skeleton | ✅ |
| 1.5 | Project record and continuity | ✅ |
| 2 | Python, HTTP and JSON fundamentals | ✅ |

### PHASE B — DEMO API AND SDK
| # | Task | Status |
|---|---|---|
| 3 | Demo REST API with nested JSON | ✅|
| 4 | Traffic simulator | ⬜ |
| 5 | Middleware fundamentals | ⬜ |
| 6 | Field-path extraction engine | ⬜ |
| 7 | Consumer identity and signal types | ⬜ |
| 8 | Sampling and local aggregation | ⬜ |
| 9 | Batching, flush and fail-open | ⬜ |

### PHASE C — STORAGE AND COLLECTOR
| # | Task | Status |
|---|---|---|
| 10 | PostgreSQL install and SQL basics | ⬜ |
| 11 | Schema design and migrations | ⬜ |
| 12 | Collector service | ⬜ |
| 13 | End-to-end integration | ⬜ |

### PHASE D — INTELLIGENCE
| # | Task | Status |
|---|---|---|
| 14 | Exact counts vs Count-Min Sketch | ⬜ |
| 15 | HyperLogLog, only if justified | ⬜ |
| 16 | Time buckets and rollups | ⬜ |
| 17 | OpenAPI spec parsing | ⬜ |
| 18 | Schema diff, drift and ghost detection | ⬜ |
| 19 | Verdict / risk engine | ⬜ |

### PHASE E — SERVING
| # | Task | Status |
|---|---|---|
| 20 | Verdict and check APIs | ⬜ |
| 21 | React dashboard | ⬜ |
| 22 | GitHub Actions CI gate | ⬜ |

### PHASE F — HARDENING AND SHIP
| # | Task | Status |
|---|---|---|
| 23 | Automated testing | ⬜ |
| 24 | Security, privacy, tenant isolation | ⬜ |
| 25 | Performance and overhead measurement | ⬜ |
| 26 | Deployment | ⬜ |
| 27 | Documentation and final presentation | ⬜ |

**Optional, after the core is done:** Node/Express SDK · client-side read
tracking · GraphQL support · Slack alerts · RBAC · OpenTelemetry export.

---

## PROGRESS LOG

### Task 1 — Environment and project skeleton ✅ 2026-12-01

**Files:** `.gitignore`, `README.md`, `.env.example`, `.vscode/settings.json`,
`tests/test_environment.py`, `requirements.txt`, 14 directories with `.gitkeep`.

**Goal:** a reproducible Python environment, the monorepo structure, Git, and an
automated test proving the environment is correct — before any project code.

**Decisions:**
- Monorepo, not separate repos — one commit can change SDK and collector
  together, and it presents as one portfolio project.
- Public repository — free unlimited GitHub Actions minutes, which Task 22
  depends on.
- Kept Python 3.10.8 rather than upgrading; every dependency supports it.
- Environment checks written as real pytest tests, not a manual checklist, so
  "it works" is a command anyone can run.
- PostgreSQL and Docker deliberately deferred to Task 10.

**Bugs found and fixed:**
- `Python: Select Interpreter` returned "No matching results" — VS Code was in
  **Restricted Mode**, which disables extensions. Fixed by trusting the folder.
- Command still missing — the quick-open box was in file-search mode; the `>`
  prefix was missing. Fixed by typing `>interpreter`.
- `git push` failed with HTTP 400 — the remote URL still contained the literal
  placeholder `<your-username>`. Fixed with `git remote set-url`.

**Verified:**

| Check | Result |
|---|---|
| `python -c "import sys; print(sys.prefix)"` | `C:\Users\eshur\apiattic\.venv` |
| `pytest -q` | `3 passed in 0.80s` |
| `Get-ChildItem -Recurse -Directory` | 14 directories |
| `git log --oneline` | `792f1d chore: initialise APIAttic monorepo skeleton and environment tests` |
| `git push -u origin main` | `branch 'main' set up to track 'origin/main'` |

**Known weakness:** `requirements.txt` mixes direct and transitive dependencies
and does not separate dev tools. Split at Task 23.

**Interview talking point:** why environment assumptions are written as tests —
a checklist rots silently, a test fails loudly in CI when a deployment image
ships a different Python version.

---

### Task 1.5 — Project record and continuity ✅ 2026-12-01

**Files:** `docs/PROJECT_RECORD.md`, `README.md` updated.

**Goal:** one file that records the whole project — context, constraints, task
list and a dated log of every task — so the work is reviewable later and the
project can be resumed in a fresh chat by pasting a single file.

**Decisions:**
- One record file instead of a multi-file docs system. Same pattern used in
  StreamGuard; keeps everything pasteable and in one place.
- Every task entry logs decisions, bugs and verification, not just what was
  built — the bugs and the reasoning are what interviews actually probe.

**Verified:** file present in the repo, README links to it.

---
### Task 2 — Python, HTTP and JSON fundamentals ✅ 2026-12-02

**Files:** `learning/task02_fundamentals.py`, `tests/test_task02_fundamentals.py`.

**Goal:** learn only the Python and web concepts APIAttic needs, and prove it by
making a test suite pass. Six functions, each a miniature of something the SDK
will do for real later.

| Function | Rehearses | Used later in |
|---|---|---|
| `count_fields` | dict basics | everywhere |
| `classify_status` | HTTP status families | Task 5 — only successful responses count as usage |
| `parse_query_string` | query-string parsing | Task 7 — request-side signals |
| `describe_type` | Python ↔ JSON type mapping | Task 6 — field typing |
| `get_nested` | safe traversal of nested dicts | Task 6 — tolerating malformed payloads |
| `flatten_keys` | recursion over nested JSON | Task 6 — the field-path engine itself |

**Decisions:**
- Exercises written as failing tests first, implemented after. Running the suite
  before implementing proves the tests actually test something.
- Lists deliberately excluded from `flatten_keys` at this stage. Array handling
  (`items[*].sku`), depth caps and sensitive-path policy arrive in Task 6, so
  the recursion is learned on its own before the complications.
- `get_nested` returns `None` rather than raising. Monitoring code must never
  crash the API it observes.

**Bugs found and fixed:**
- `pytest` aborted with "import file mismatch" — a duplicate copy of the test
  file existed in `learning/`, giving two modules the same name. Fixed by
  deleting the stray copy and clearing `__pycache__`.
- `pytest` then collected only 3 tests — `tests/test_task02_fundamentals.py`
  was 0 bytes; the paste had never been saved. Fixed by re-pasting and saving.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` before implementing | `16 failed, 3 passed` |
| `pytest -q` after implementing | `19 passed in 0.47s` |
| Commits | `adec870` exercises and tests, `b3d3e35` implementations |

**Known weakness:** `flatten_keys` ignores lists entirely and has no depth
limit, so a deeply nested or hostile payload would recurse without bound. Both
are fixed in Task 6.

**Interview talking points:**
- *Why check `bool` before `int` when typing JSON values?* In Python `bool`
  subclasses `int`, so `isinstance(True, int)` is `True`. Check numbers first
  and every boolean field in the API gets reported as a number.
- *`append` vs `extend` in the recursive call?* The recursive call returns a
  list. `append` would nest that list inside the result, producing
  `["id", ["customer.name"]]`. `extend` merges its items, producing a flat list.
- *Why does traversal return `None` instead of raising?* An observability SDK
  that crashes on an unexpected payload shape takes the production API down with
  it. Fail quietly, record nothing, let the request succeed.

### Task 3 — Demo REST API ✅ 2026-12-02

**Files:** `apps/demo-api/app/__init__.py`, `data.py`, `models.py`, `main.py`,
`tests/test_demo_api.py`.

**Goal:** a realistic API for APIAttic to observe — nested objects, arrays,
nullable fields, a sparse-fieldset query parameter, and legacy fields that no
consumer should still need.

**Endpoints:**

| Method | Route | Notes |
|---|---|---|
| GET | `/health` | liveness, order count |
| GET | `/orders` | paging (`page`, `limit`) and sparse fieldset (`fields=id,total`) |
| GET | `/orders/{order_id}` | nested customer, address, items array, shipping; 404 when absent |
| POST | `/orders` | Pydantic-validated body; 201 on success, 422 on bad input, 404 on unknown customer |
| GET | `/customers/{customer_id}` | nested address |

**Decisions:**
- Legacy fields (`legacy_discount_code`, `customer.fax`,
  `shipping.courier_code_old`, `items[].legacy_catalog_id`) planted on purpose.
  Without known-dead fields the deprecation engine cannot be evaluated against
  ground truth.
- A sparse-fieldset parameter included from the start. It is the strongest
  request-side signal APIAttic can collect — a consumer naming the exact fields
  it wants — and Task 7 depends on it existing.
- In-memory dicts rather than a database. State resets on restart and is not
  thread-safe; recorded as acceptable for a fixture and replaced in Task 10.
- Validation left entirely to Pydantic. No hand-written type checks in any
  endpoint; invalid bodies are rejected with 422 before endpoint code runs.
- Port 8001, keeping 8000 free for the collector in Task 12.

**Verified:**

| Check | Result |
|---|---|
| `uvicorn app.main:app --reload --port 8001` | server started on 127.0.0.1:8001 |
| `/docs` | all five endpoints listed and callable |
| `GET /orders?limit=2&fields=id,total` | two orders trimmed to `id` and `total` only |
| `pytest -q` | `30 passed` (19 earlier + 11 new) |
| Commit | `5196ea6` |

**Known weaknesses:**
- Sparse fieldsets filter top-level keys only; `fields=customer.name` is not
  supported. Acceptable — real APIs vary, and APIAttic must handle both.
- Data resets on every restart, so usage history across restarts is impossible
  until Task 10.
- One warning surfaced in the test run: _<paste the warning line here>_.
  Triaged at Task 23.

**Interview talking point:** why the demo API deliberately contains bad
practice. A monitoring tool tested only against a clean API proves nothing —
the legacy fields are the ground truth the deprecation engine is measured
against.

### Task 4 — Traffic simulator ✅ 2026-12-02

**Files:** `apps/demo-api/simulate.py`, `tests/test_simulator.py`.

**Goal:** manufacture realistic traffic so every later task has usage data to
work against. Three simulated consumers with different habits, weighted so the
request mix resembles a real system rather than an even spread.

**Traffic mix:**

| Client | Route | Weight | Behaviour |
|---|---|---|---|
| mobile-ios | GET /orders | 40 | sparse fieldset `fields=id,total,status` |
| mobile-ios | GET /orders/{order_id} | 25 | full payload |
| partner-acme | GET /orders | 15 | full payload, no fieldset |
| partner-acme | POST /orders | 5 | creates orders |
| admin-dashboard | GET /customers/{customer_id} | 10 | — |
| admin-dashboard | GET /orders/{order_id} | 5 | — |

**Decisions:**
- Planning and sending are separate functions. `build_plan` returns pure data,
  so the traffic logic is testable without a server and without network.
- Seeded randomness (`random.Random(seed)`). An unrepeatable bug is an
  expensive bug; the same seed must always produce the same run.
- No simulated client ever requests a legacy field, but clients that omit the
  `fields` parameter still receive them. This manufactures the exposed-but-never-
  requested gap that the whole project exists to detect.
- `X-Client-Id` header carries consumer identity — the mechanism Task 7 will
  read to attribute field usage to a specific consumer.
- Route templates (`/orders/{order_id}`) stored alongside concrete paths, so
  counting groups by endpoint rather than exploding per order id.
- `httpx.Client` reused across the run instead of one connection per request.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `39 passed` (30 earlier + 9 new) |
| `python simulate.py --requests 200` | 200 requests, status 400+ count: 0 |
| Same seed twice (`--seed 5 --requests 100`) | identical counts both runs |
| Commit | `01b7bc3` |

**Known weakness:** traffic is uniformly distributed over time with no bursts,
no idle periods and no diurnal pattern. Sampling behaviour under bursty load is
therefore untested until Task 25.

**Interview talking point:** why the plan is built as data before anything is
sent. It makes the traffic logic unit-testable with no network, makes runs
reproducible by seed, and means a failed run can be replayed exactly — the same
reason record/replay is used for debugging distributed systems.

### Task 5 — Request-observing middleware ✅ 2026-12-02

**Files:** `apps/demo-api/app/observability.py`, `tests/test_middleware.py`,
`apps/demo-api/app/main.py` (two lines added).

**Goal:** observe every request without any endpoint knowing it is observed.
This is the installation model APIAttic depends on — a company adopting the
tool adds one line at startup, not changes to 200 endpoint functions.

**What the middleware captures per request:** HTTP method, route template,
status code, consumer identity from `X-Client-Id`, and duration in
milliseconds. It also attaches an `X-Response-Time-Ms` response header.

**Decisions:**
- Route templates resolved by asking the app's own router which route matches
  (`route.matches(...)` returning `Match.FULL`), with a fallback to the
  concrete path. Counting by concrete path would turn 10,000 orders into
  10,000 endpoints and make every number meaningless.
- `time.perf_counter()` rather than wall-clock time. A monotonic clock cannot
  jump backwards on a clock correction and report a negative duration.
- Observation wrapped in `try/except`, logging failures instead of raising.
  **Fail-open is the project's core safety rule:** no one installs monitoring
  that can take their API down.
- Named logger (`apiattic.demo.access`) so these messages can be filtered or
  silenced independently of the application's own logging.
- Lazy `%s` log formatting rather than f-strings, so the message is only built
  if it is actually emitted.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `46 passed` (39 earlier + 7 new) |
| Live run, 50 simulated requests | every request logged with template, client and duration |
| Log line sample | `GET /orders/{order_id} status=200 client=admin-dashboard duration_ms=0.50` while uvicorn logged the concrete `/orders/5003` |
| Fail-open test | observer forced to raise; request still returned 200 |
| Commit | `731f509` |

**Known weaknesses:**
- `resolve_route_template` loops over every route on every request. Fine at six
  routes; needs caching before any real workload. Revisited in Task 25.
- Nothing is extracted from the response body yet — that is Task 6.

**Interview talking point:** why monitoring code must fail open, and how it was
proved. A test deliberately makes the observer raise and asserts the endpoint
still returns 200. Claiming "it's safe" is worthless; a test that breaks the
thing on purpose is evidence.

### Task 6 — Field-path extraction engine ✅ 2026-12-02

**Files:** `packages/sdk-python/apiattic_sdk/__init__.py`, `paths.py`,
`tests/test_paths.py`.

**Goal:** turn any JSON payload into a list of field addresses, never values —
the foundation every count and verdict in the project is built on.

**Rules the engine enforces:**

| Rule | Reason |
|---|---|
| Arrays collapse to `[*]` | `items[0].sku` … `items[499].sku` are one fact, not 500. Prevents cardinality explosion |
| Depth cap (default 8) | Deeply nested or hostile payloads would exhaust Python's recursion limit and crash the host API |
| Path cap (default 500) | One pathological response must not consume the host's memory |
| Array sampling (first 10) | Items in a list are homogeneous; measuring ten of ten thousand is enough |
| Blocked keys | A customer can forbid a key by name, and the engine does not walk inside it |
| Truncation flags | The caller must be able to distinguish "nothing deeper existed" from "I stopped looking" |

**Decisions:**
- Results carry `depth_truncated`, `count_truncated`, `array_sampled` and
  `blocked_count`, plus a `complete` property. Task 19 uses these to lower
  confidence: a field that looks dead but came from a truncated extraction
  cannot be recommended for deletion with full certainty.
- `seen` is a set, so duplicate paths from array items deduplicate for free.
- Flags live on a mutated result object rather than being returned up through
  every recursion level and merged.
- Output sorted, so the same payload always produces the same list — needed for
  stable tests and for caching later.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `60 passed` (46 earlier + 14 new) |
| Real order payload from the demo API | 26 paths, `complete: True` |
| Legacy fields found | `legacy_discount_code`, `customer.fax`, `shipping.courier_code_old`, `items[*].legacy_catalog_id` |
| No concrete indices | no path contains `[0]` |
| Commit | `0707cbd` |

**Known weaknesses:**
- Dictionaries used as maps with user-defined keys (`attributes.<anything>`)
  still explode path cardinality; only the blunt path cap protects against it.
  A high-cardinality key detector is a candidate enhancement.
- No caching — the same response shape is re-walked on every request. Measured
  and addressed in Task 25 if the overhead justifies it.

**Interview talking points:**
- *Why collapse arrays?* Counting per index turns one fact into hundreds,
  destroys the usefulness of the data and blows up storage. `items[*].sku`
  answers "is sku used?"; `items[347].sku` answers nothing.
- *Why return truncation flags?* Silence about what you didn't measure is how
  false confidence gets built. The flags let a later verdict say "unused, but I
  only saw 8 levels deep" instead of "unused, delete it".
- *Why record `customer.fax` but never the fax number?* It is the difference
  between a library catalogue and a photocopier. The catalogue answers the
  business question with none of the privacy, security or compliance exposure
  of holding the contents — which is what makes the tool installable at all.
### Task 7 — Consumer identity and signal types ✅ 2026-12-02

**Files:** `packages/sdk-python/apiattic_sdk/signals.py`, `tests/test_signals.py`.

**Goal:** turn one observed request into evidence — who touched which field,
and how strong that evidence is.

**The two evidence types:**

| Type | Meaning | Strength |
|---|---|---|
| `request` | the consumer named the field (query parameter, sparse fieldset, or request body) | strong — proof of intent |
| `response` | the API included the field in what it sent | weak — proof of exposure only |

**Three namespaces,** so unrelated things are never counted together:
`query.<name>` for query parameters, `body.<path>` for request-body fields, and
unprefixed paths for response-shape fields. A sparse fieldset
(`?fields=id,total`) is deliberately recorded **unprefixed** as a `request`
signal, because those names address response fields — that is the join that
lets a field accumulate both kinds of evidence and makes the eventual verdict
possible.

**Decisions:**
- `X-Client-Id` is attacker-controlled input: lowercased, trimmed, length-capped
  at 64 and matched against `^[a-z0-9][a-z0-9._-]*$`. Anything failing becomes
  `unknown` rather than being dropped — the usage still happened, and discarding
  the whole record over one bad header would lose real data.
- Two concrete risks this closes: cardinality explosion (a buggy client sending
  a fresh random id per request would create a new "client" per request), and
  log/storage injection via newlines or control characters.
- `Signal` is a frozen dataclass — immutable, hashable, safe to batch.
- `SignalSet.complete` is the logical AND of every extraction's completeness, so
  truncation uncertainty travels with the data instead of being lost at the
  boundary.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `74 passed` (60 earlier + 14 new) |
| Real order payload | `legacy_discount_code` and `customer.fax` present as exposed, absent from requested |
| Sparse fieldset | `?fields=id,total` produced unprefixed `id` and `total` request signals |
| Commit | `3896851` |

**Known weaknesses:** signals were produced and discarded at this stage —
aggregation arrived in Task 8, persistence in Task 12. Only three signal
sources exist (query, body, response); true client-side read tracking remains
an optional future enhancement.

**Interview talking point:** why a monitoring tool that counts response fields
is worse than useless. Every response ships every field, so exposure counts make
dead fields look like the most popular ones in the system. Separating "named by
the consumer" from "shipped by the server" is the distinction the entire product
rests on.

### Task 7 — Consumer identity and signal types ✅ 2026-12-02

**Files:** `packages/sdk-python/apiattic_sdk/signals.py`, `tests/test_signals.py`.

**Goal:** turn one observed request into evidence — who touched which field,
and how strong that evidence is.

**The two evidence types:**

| Type | Meaning | Strength |
|---|---|---|
| `request` | the consumer named the field (query parameter, sparse fieldset, or request body) | strong — proof of intent |
| `response` | the API included the field in what it sent | weak — proof of exposure only |

**Three namespaces,** so unrelated things are never counted together:
`query.<name>` for query parameters, `body.<path>` for request-body fields, and
unprefixed paths for response-shape fields. A sparse fieldset
(`?fields=id,total`) is deliberately recorded **unprefixed** as a `request`
signal, because those names address response fields — that is the join that
lets a field accumulate both kinds of evidence and makes the eventual verdict
possible.

**Decisions:**
- `X-Client-Id` is attacker-controlled input: lowercased, trimmed, length-capped
  at 64 and matched against `^[a-z0-9][a-z0-9._-]*$`. Anything failing becomes
  `unknown` rather than being dropped — the usage still happened, and discarding
  the whole record over one bad header would lose real data.
- Two concrete risks this closes: cardinality explosion (a buggy client sending
  a fresh random id per request would create a new "client" per request), and
  log/storage injection via newlines or control characters.
- `Signal` is a frozen dataclass — immutable, hashable, safe to batch.
- `SignalSet.complete` is the logical AND of every extraction's completeness, so
  truncation uncertainty travels with the data instead of being lost at the
  boundary.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `74 passed` (60 earlier + 14 new) |
| Real order payload | `legacy_discount_code` and `customer.fax` present as exposed, absent from requested |
| Sparse fieldset | `?fields=id,total` produced unprefixed `id` and `total` request signals |
| Commit | `3896851` |

**Known weaknesses:**
- Nothing is counted or stored yet — signals are produced and discarded. Task 8
  adds aggregation, Task 12 adds persistence.
- Only three signal sources exist (query, body, response). True client-side read
  tracking stays an optional future enhancement.

**Interview talking point:** why a monitoring tool that counts response fields is
worse than useless. Every response ships every field, so exposure counts make
dead fields look like the most popular ones in the system. Separating "named by
the consumer" from "shipped by the server" is the distinction the entire product
rests on — and it is why the tool can state honestly that it measures exposure,
not consumption, unless the consumer named the field.

### Task 8 — Sampling and the aggregation buffer ✅ 2026-12-02

**Files:** `packages/sdk-python/apiattic_sdk/buffer.py`, `tests/test_buffer.py`.

**Goal:** count signals in memory instead of discarding them, while controlling
both CPU cost (sampling) and network cost (aggregation).

**Decisions:**
- **Sampling decided per request, not per signal.** A half-sampled response
  would report an inconsistent picture of its own shape.
- **Novelty-biased sampling:** a field path never seen before on a route is
  recorded regardless of the sampling decision. Measured effect at rate 0.0 over
  200 requests: 26 signals recorded, 5,174 skipped, and all 26 distinct fields
  still discovered. A rare, newly appearing field is exactly the one a
  sampled-only system would wrongly report as dead.
- **`sample_rate` stored on every row.** A count of 7 at rate 0.1 means
  something entirely different from a count of 7 at rate 1.0; Task 19's
  estimation needs to know which it has.
- **Key cap with an overflow flag.** A misbehaving client sending random paths
  must not grow the buffer until the host API runs out of memory. On overflow,
  existing keys keep incrementing and the flag records that it happened.
- **A single lock around each request's signals**, so concurrent requests cannot
  interleave reads and writes of the same counter.
- `drain()` clears inside the lock, so counts arriving mid-drain are not lost.
- `rng` and `clock` are injectable, making sampling tests exact rather than
  flaky.

**The sampling arithmetic, recorded because every verdict depends on it:** if a
field is truly used `k` times at sampling rate `p`, the chance of observing it
zero times is `(1 - p)^k`. At p = 0.1: k=5 → 59%, k=10 → 35%, k=50 → 0.5%,
k=100 → 0.003%. Zero observations therefore never mean "unused"; they mean
"unused, or used fewer than roughly this many times".

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `88 passed` (74 earlier + 14 new) |
| rate=0.0, 200 requests | recorded 26, skipped 5,174, 26 distinct keys |
| rate=0.1 | recorded 676, skipped 4,524, 26 distinct keys |
| rate=1.0 | recorded 5,200, skipped 0, 26 distinct keys |
| Concurrency test | 10 threads × 100 increments = exactly 1,000 |
| Commit | `e16102f` |

**Known weaknesses:**
- Novelty-biased sampling protects newly appearing fields. A field that was
  common and later became rare is still subject to the miss probability above.
- First observation of every shape is always counted, so counts are biased
  upward by at most one per shape. Immaterial at scale, documented for honesty.

**Interview talking point:** why "zero observations" is not "unused", and what
was done about it. Sampling buys affordability at the price of certainty, so the
sampling rate is stored with every count, the miss probability is computable,
and rare new fields bypass sampling entirely. A tool that reported "unused:
delete" from sampled data without that arithmetic would eventually delete a
field a paying customer depended on.
### Task 9 — Batching, flushing and fail-open delivery ✅ 2026-12-03

**Files:** `packages/sdk-python/apiattic_sdk/flusher.py`, `tests/test_flusher.py`.

**Goal:** empty the buffer in the background and deliver it, without ever
slowing or breaking the host API, and without unbounded memory growth.

**Decisions:**
- Delivery runs on a **daemon** background thread, so monitoring can never keep
  the host process alive or make a request wait on the network.
- `threading.Event.wait(interval)` instead of `sleep`, so `stop()` takes effect
  immediately rather than after the full interval.
- Each batch carries a **batch id**, and a retry re-sends the same id. Delivery
  is therefore **at-least-once**; the collector will deduplicate by id in
  Task 12. Over an unreliable network you can guarantee delivery or uniqueness
  cheaply, not both — so uniqueness is handled on the receiving side.
- After the attempts are exhausted the batch is **dropped**, logged and counted.
  Losing monitoring data is a nuisance; taking down a customer's API ends the
  product.
- The transport is **injected**, not constructed internally. Every failure path
  — first-attempt failure, permanent failure, duplicate delivery — is tested in
  milliseconds with no network and no server.
- `stop()` performs a final flush so a clean shutdown delivers what is left.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `101 passed` (88 earlier + 13 new) |
| Batching | 10 rows at max 4 per batch → batches of 4, 4, 2 |
| Retry identity | the same `batch_id` sent on both attempts |
| Recovery | success after one failure, 0 rows dropped |
| Fail-open demo | collector permanently dead: `rows_sent: 0, rows_dropped: 26, ok: False`, process unaffected |
| Commit | `332d694` |

**Known weaknesses:**
- `HttpTransport` is written but **unproven** — the collector does not exist
  yet. It is verified end to end in Task 13, not before.
- Dropped batches are gone for good; there is no disk spool or retry queue.
  Deliberate: a spool would reintroduce the unbounded growth this design exists
  to prevent.
- A single flusher thread. Adequate at the interval and batch sizes used.

**Interview talking points:**
- *At-least-once vs exactly-once delivery.* A retried batch may already have
  arrived, so the receiver must be idempotent. The batch id is what makes that
  possible.
- *Why drop data on failure?* The alternative is growing memory inside someone
  else's production process. Monitoring that can kill the host is worse than
  monitoring with gaps — and the gaps are counted, not hidden.

### Task 10 — PostgreSQL and SQL fundamentals ✅ 2026-12-03

**Files:** `learning/task10_sql_practice.sql`, `tests/test_database.py`, `.env`
(untracked).

**Goal:** storage that survives a restart. Every claim APIAttic makes —
"not requested in 90 days" — is impossible from in-memory counters alone.

**Setup:** PostgreSQL 19 on **port 5433**, database `apiattic`, owned by a
non-superuser role `apiattic`. Driver: `psycopg` 3.3.9.

**Decisions:**
- A dedicated non-superuser role owns the database. The superuser is used once
  to create it and then not again.
- Credentials live in `.env`, which is gitignored. Only `.env.example` is
  committed.
- Database tests **skip** rather than fail when no database is reachable, so the
  suite stays green on a machine without PostgreSQL — necessary for CI in
  Task 22.
- `DATABASE_URL` is stored in SQLAlchemy form (`postgresql+psycopg://`); the raw
  psycopg driver needs the `+psycopg` suffix stripped.

**Bugs found and fixed:**
- `password authentication failed for user "postgres"` — two PostgreSQL servers
  were installed: version 17 on port 5432 (pre-existing, password unknown) and
  version 19 on port 5433 (newly installed). The client was connecting to the
  wrong one. Diagnosed by reading the `port` setting in each instance's
  `postgresql.conf` and matching the listening process. Resolved by using 5433
  throughout and leaving the 17 instance alone.
- `psql` on PATH was version 17 while the server was 19, producing a
  version-mismatch warning. Fixed by putting version 19's `bin` first on PATH.
- `password authentication failed for user "apiattic"` — the role existed but
  its password had not been set as expected. Fixed with `ALTER USER ... WITH
  PASSWORD`, then `$env:PGPASSWORD` used to remove interactive-typing errors
  for the rest of the session.

**Verified:**

| Check | Result |
|---|---|
| `psql --version` | PostgreSQL 19 client matching the 19 server |
| `SELECT version()` as `apiattic` | PostgreSQL 19.0 |
| SQL practice file | all statements ran; the "exposed but never requested" query returned `legacy_discount_code`, `customer.fax`, `customer.name` |
| `pytest -q` | `105 passed` (101 earlier + 4 new) |

**Interview talking point:** the six-line SQL query that finds fields sent but
never requested is the entire product in miniature. Everything from Task 11
onward exists to make that query trustworthy at scale — real volumes, time
windows, sampling rates, and a confidence figure attached to every answer.

### Task 11 — Schema design and migrations ✅ 2026-12-07

**Files:** `services/collector/collector/{__init__,database,models}.py`,
`services/collector/alembic.ini`, `services/collector/alembic/env.py`,
`services/collector/alembic/versions/09469aa21c2b_initial_schema.py`,
`tests/test_schema.py`.

**Goal:** the real storage shape, created by a numbered, reviewable, repeatable
migration rather than by hand.

**Tables (9, plus `alembic_version`):** `project`, `api_key`, `consumer`,
`field`, `usage_bucket`, `ingest_batch`, `spec_version`, `spec_field`,
`verdict`.

**Change from the Task 1.5 plan, recorded honestly:** the plan listed eight
tables. `ingest_batch` is a ninth, added because Task 9's retry logic re-sends
the same batch when a response is lost. Without a record of processed batch ids
the collector would double-count. An earlier design decision had a consequence
that had not been thought through, and the schema changed to meet it.

**Decisions:**
- The collector's Python package is named `collector`, not `app`, because the
  demo API already uses `app`. Two packages with the same name on the test
  suite's import path would shadow each other.
- `ondelete="CASCADE"` from `project` downward: deleting a project removes its
  data rather than leaving orphaned rows.
- API keys stored as hashes only. A stolen database must not yield working
  credentials.
- A unique constraint on `(field_id, consumer_id, bucket_start, bucket_size)`
  means the **database itself** refuses a double count — correctness enforced by
  the schema, not by application code remembering to be careful.
- Indexes on `bucket_start`, `field_id` and `consumer_id`, the columns every
  dashboard query filters on.
- `TIMESTAMPTZ` everywhere: the development laptop and the deployed server are
  in different timezones.
- `JSONB` only for verdict evidence, whose shape will keep changing. Everything
  with a fixed shape gets a real, indexable column.
- Alembic's `env.py` reads the URL and metadata from the application, so there
  is one source of truth instead of a URL duplicated in `alembic.ini`.

**Verified:**

| Check | Result |
|---|---|
| `alembic upgrade head` | applied revision `09469aa21c2b` |
| `\dt` | 10 tables present |
| `pytest -q` | `113 passed` (105 earlier + 8 new) |
| Constraint tests | duplicate project name rejected; unknown foreign key rejected; duplicate usage bucket rejected; project delete cascaded to fields; JSONB evidence round-tripped |
| Commit | `ad97ef7` |

**Known weaknesses:** no partitioning or retention policy on `usage_bucket`, the
table that will grow fastest. Rollups and retention arrive in Task 16.

**Interview talking point:** why migrations rather than "recreate the database".
Recreating works until real data exists, at which point it is destructive and
irreversible. Migrations are numbered, reviewable, applied identically to a
laptop and a production server, and they make a schema change visible in code
review — which is also why the autogenerated file gets read before it is
applied, rather than trusted.

### Task 12 — Collector service ✅ 2026-12-07

**Files:** `services/collector/collector/{security,schemas,ingest,main}.py`,
`services/collector/scripts/create_project.py`, `tests/test_collector.py`.

**Goal:** a service that receives batches from SDKs, verifies them, and stores
them exactly once. It deliberately does nothing else — no verdicts, no
dashboards, no analysis.

**Endpoints:** `GET /health` (no auth), `POST /v1/ingest` (API key required).

**Decisions:**
- API keys stored as **SHA-256 hashes**, compared with `hmac.compare_digest`
  so response timing reveals nothing. SHA-256 rather than bcrypt is deliberate:
  slow hashing exists to make guessing human-chosen passwords expensive, while
  these keys are 256 bits of randomness where guessing is infeasible at any
  hash speed.
- **Idempotency via `ingest_batch`.** A batch id is claimed with
  `INSERT ... ON CONFLICT DO NOTHING RETURNING id`; no row returned means the
  batch was already processed, and it is acknowledged without being applied.
  This is what makes Task 9's retries safe.
- **Upserts, not check-then-write.** Consumers, fields and usage buckets all
  use `ON CONFLICT DO UPDATE`. A check followed by a write has a gap in which a
  concurrent request can create the same row; a single statement has no gap.
- **One transaction per batch**, so the "already processed" marker can never be
  written without the counts it represents.
- **Strict validation at the boundary**: row count, string lengths, count
  range, sample-rate range, and `signal_type` restricted to two literals.
  Malformed input is rejected with 422 before any database work.
- Counts bucketed by the **UTC hour** of `last_seen`.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `125 passed` (113 earlier + 12 new) |
| Live ingest | first send `accepted`, identical replay `duplicate` |
| Database after two identical sends | one row, `count = 7` — not 14 |
| Auth | missing key, wrong key and revoked key all rejected with 401 |
| Validation | `count: 0`, empty rows and unknown `signal_type` all rejected with 422 |
| Commit | `b78d26a` |

**Known weaknesses:**
- No rate limiting; a client could flood the ingest endpoint. Added in Task 24.
- API keys cannot yet be revoked except by direct SQL. Task 24.
- `_upsert_fields` reads all of a project's fields to map identities to ids.
  Fine at current scale; becomes a problem with very large field dictionaries.

**Interview talking points:**
- *How do you stop a retried message being counted twice?* Record the batch id
  and claim it atomically in the same transaction as the counts. The sender
  guarantees at-least-once delivery; the receiver makes it effectively
  exactly-once.
- *Why upsert instead of check-then-insert?* The check and the insert are two
  statements with a window between them. Under concurrency that window is where
  duplicate rows come from.
- *Why is SHA-256 right here but wrong for passwords?* Entropy. Slow hashing
  buys nothing against 256 bits of randomness, and costs latency on every
  request.

### Task 13 — End-to-end integration ✅ 2026-12-07

**Files:** `packages/sdk-python/apiattic_sdk/integration.py`,
`tests/test_integration.py`, `apps/demo-api/app/main.py` (SDK installed).

**Goal:** connect every component and prove real traffic produces real rows.
`install(app)` attaches the middleware, creates the buffer and starts the
flusher — one line, which is the product's entire adoption cost.

**Decisions:**
- The response stream is consumed to read the body, then the response is
  **rebuilt** from the captured bytes. A dedicated test asserts the body is
  returned unchanged; without it, a mistake here would silently empty every
  response the API sends.
- **Request-body signals are deliberately not captured.** Consuming the request
  stream inside `BaseHTTPMiddleware` can leave the endpoint with an empty body.
  Rather than ship something that works most of the time, this waits for a
  rewrite as pure ASGI middleware. `build_signals` already supports it.
- Only successful responses count as usage; 4xx and 5xx are ignored.
- `/health`, `/docs`, `/openapi.json` and `/redoc` are ignored — infrastructure
  traffic would be noise nobody will ever deprecate.
- Captured bodies are capped at 1 MB and parsed only when the content type is
  JSON.
- Shutdown flush registered with `atexit` rather than FastAPI event handlers,
  which avoids deprecated APIs and keeps the SDK framework-agnostic.
- `APIATTIC_ENABLED=0` disables instrumentation entirely — needed to measure
  the SDK's overhead against a clean baseline in Task 25.

**Bugs found and fixed:**
- Collector returned 401 for every batch: `.env` contained
  `APIATTIC_API_KEY=APIATTIC_API_KEY=apiattic_...` — the variable name pasted
  twice, giving a 69-character value instead of 52. Found by printing the
  loaded key's length.
- After fixing the key, batches still never arrived: `httpx.ConnectTimeout`.
  A leftover process was holding port 8000 without serving. Diagnosed by
  calling `HttpTransport` directly from the command line rather than guessing;
  the error named the exact failure. Resolved by killing the process on the
  port and restarting the collector.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `136 passed` (125 earlier + 11 new) |
| Live run, 300 simulated requests | 0 error responses |
| Collector | batches accepted over real HTTP |
| Database | 5 request fields, 93 response fields recorded |
| Deprecation query | `legacy_discount_code`: 107 exposures, 3 consumers, 0 requests |
| Commit | `2f60e78` |

**Finding that changes Task 19 — recorded because it was discovered from real
data, not planning:** comparing requested and exposed field names as plain
strings is wrong.
- `/orders` returns an envelope `{page, limit, total, items: [...]}`, so an
  order's `id` appears at `items[*].id` while the consumer requests it as `id`
  via `?fields=id,total,status`. The naive query marks `items[*].id` unused
  when it is one of the most-used fields in the system.
- `limit` and `page` are echoed in the response body but requested as
  `query.limit` and `query.page`, so the namespaces never match.

The verdict engine must therefore resolve requested names against the response
shape **per route**, including envelope prefixes. Without that it would
confidently recommend deleting fields that are in constant use — the single
worst failure this product could have.

**Known weaknesses:** request-body signals uncaptured (above); `HttpTransport`
now proven, but only against a local collector.

**Interview talking point:** the discovery above. Building the naive version
first and running it against realistic traffic surfaced a correctness flaw that
no amount of up-front design discussion had caught — and it was caught before
the engine that would have acted on it existed.

### Task 14 — Exact counts vs Count-Min Sketch ✅ 2026-12-07

**Files:** `packages/sdk-python/apiattic_sdk/sketch.py`, `tests/test_sketch.py`,
`benchmarks/counting_benchmark.py`, `benchmarks/counting.md`.

**Goal:** decide how APIAttic counts, by measuring both options rather than
assuming.

**Outcome: Count-Min Sketch implemented, benchmarked, and NOT adopted.**

**Measured on the development machine** (sketch sized for epsilon=0.001,
delta=0.01):

```
<paste the three corrected benchmark lines here>
```

| Distinct keys | Estimates exact | p95 relative error |
|---|---|---|
| 1,000 | 99.7% | 0% |
| 10,000 | 11.2% | 700% |
| 100,000 | 0% | 16,980% |

**Why rejected — the reason is structural, not just "the errors are large":**
a Count-Min Sketch's overestimate is proportional to the **total** count across
all keys, not to the individual key's count. Rare keys therefore get the worst
estimates. Rare fields are precisely what APIAttic exists to find, so the one
structure property that matters most here is the one that fails. At 100,000
keys, a field used twice could be reported as used hundreds of times and would
never be flagged.

The error is one-sided, so the sketch would never cause deletion of a live
field — it fails safe. But it removes the ability to conclude "dead" at all,
which is the product's only output.

The memory saving is also unnecessary: array collapsing to `[*]` means path
cardinality is a function of API shape, not traffic volume, and the buffer's
`max_keys` cap already bounds the worst case. At the cardinalities this product
operates in, the exact dictionary and the sketch grid cost roughly the same and
the dictionary is exact.

**Bug found and fixed in the benchmark itself:** the first run constructed the
sketch before `tracemalloc.start()`, so the reported sketch memory (0.9–2.5 KB)
excluded the counter grid entirely and was meaningless. Fixed by moving
construction inside the measured region and reporting the grid size explicitly.
A measurement that flatters one option is worse than no measurement.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `147 passed` (136 earlier + 11 new) |
| Never underestimates | asserted for every key in every benchmark run |
| Error within stated bound | tested against `error_bound()` |
| Memory independent of key count | 50,000 keys added, grid size unchanged |
| Commit | `9976495` |

**Interview talking points:**
- *When would you use a Count-Min Sketch?* When cardinality is unbounded and
  you care about heavy hitters — trending topics, top talkers, hot keys. Its
  error is irrelevant for the largest counts and ruinous for the smallest.
- *Why not here?* Because this product's output is about the smallest counts.
  The structure's weakness lines up exactly with the product's requirement.
- *Why keep the code?* The benchmark is the evidence for the decision, and the
  decision can be revisited if cardinality assumptions ever change.
### Task 15 — HyperLogLog, evaluated and rejected ✅ 2026-12-10

**Files:** `benchmarks/distinct_analysis.py`, `benchmarks/distinct_counting.md`,
`tests/conftest.py`.

**Goal:** the roadmap listed HyperLogLog as "only if justified". This task
checked whether it is, against this project's own database.

**Outcome: not justified. No approximate distinct-counting structure adopted.**

**Measured:**

| Measure | Value | Exact query time |
|---|---|---|
| distinct consumers | 4 | 2.72 ms |
| distinct field paths | 66 | 2.37 ms |
| distinct field identities | 98 | 0.43 ms |
| usage bucket rows | 227 | 2.94 ms |
| max distinct consumers per field | 3 | 2.24 ms |

**Reasoning:**
1. **Correctness.** A verdict of "used by exactly one consumer — coordinate and
   remove" must be exact. HyperLogLog's typical ~2% error and its behaviour at
   small cardinalities cannot support that claim.
2. **Cardinality is bounded by API shape, not traffic.** Distinct consumers is
   the number of client applications — tens to low hundreds even for a large
   enterprise API. HyperLogLog's advantage begins in the millions.
3. **Exact counting already costs ~3 ms** on indexed columns, with no error to
   explain to a user.

**Side fix:** added `tests/conftest.py` setting `APIATTIC_ENABLED=0`. Importing
the demo API in tests was running `install(app)`, starting a real background
flusher that tried to reach a collector that was not running and dropped ~96
rows at interpreter exit. Harmless — fail-open behaving correctly — but it
polluted test output and slowed the suite.

**Verified:** `pytest -q` → `147 passed`, no flush errors.

**Interview talking point:** two probabilistic structures were evaluated for
this project and both were rejected, each for a specific measured reason. Count-
Min Sketch because its error is proportional to total volume and therefore worst
for the rare fields the product must detect; HyperLogLog because the product's
output requires exact small counts. Knowing when *not* to use a well-known
structure is the harder half of knowing it.
### Task 16 — Time buckets and rollups ✅ 2026-12-10

**Files:** `services/collector/collector/rollup.py`,
`services/collector/scripts/run_rollup.py`, `tests/test_rollup.py`.

**Goal:** stop `usage_bucket` growing without limit. A realistic API with 5,000
field identities and 20 consumers produces roughly 2.4 million hourly rows per
day; without compaction the table becomes unusable within weeks.

**What the rollup does:** hourly rows older than a cutoff (default 7 days) are
compacted into one daily row per field, per consumer, per day. Rows older than
the retention window (default 90 days) are deleted.

**Decisions:**
- The rollup preserves `SUM(count)` and `MAX(last_seen)` — the two facts every
  verdict depends on. Losing either would blind the engine.
- **Sample rate is carried forward as a count-weighted average**,
  `SUM(count * sample_rate) / SUM(count)`, not a plain average. An hour with
  10,000 observations must not count the same as an hour with three. Tested
  explicitly: 900 rows at rate 1.0 and 100 at rate 0.5 roll up to 0.95, not the
  naive 0.75.
- Insert and delete happen **in one transaction**, making the job idempotent —
  a second run finds nothing left to compact.
- The job is global maintenance, not per-project, and operates on the whole
  table by design.
- `--dry-run` reports what would change and rolls back, so the job can be
  inspected before being scheduled.

**Bug found in the tests, not the code:** two tests asserted on the job's global
return value while a shared development database contained rows from earlier
manual testing — including a row dated December 2025 from the Task 12 curl test,
which fell outside both cutoffs. The functions were correct; the assertions were
claiming ownership of data the tests did not create. Fixed by asserting exactly
on the test's own `field_id` and treating global tallies as lower bounds.

**Verified:** `pytest -q` → `155 passed` (147 earlier + 8 new), covering
compaction, untouched recent rows, `last_seen` preservation, count-weighted
sample rate, idempotency, day separation, and both retention cases.

**Interview talking point:** why the sample rate needs weighted aggregation.
It is the kind of detail that silently corrupts analytics — the data still looks
plausible, the totals still add up, and every confidence calculation downstream
is quietly wrong.
### Task 17 — OpenAPI specification parsing ✅ 2026-12-11

**Files:** `services/collector/collector/openapi.py`,
`services/collector/scripts/load_spec.py`, `tests/test_openapi.py`,
`apps/demo-api/app/models.py` and `main.py` (response models added).

**Goal:** read what the API *claims* to offer, so Task 18 can compare it against
what was *observed*. Declared fields are flattened using exactly the same path
conventions and namespaces as the observation engine — without that alignment
the two sides could never be compared.

**Parsing decisions:**
- `$ref` resolved for local references; remote references are not fetched.
- Reference **cycles** tracked with a visited set, so a self-referencing schema
  (a `Node` containing `Node` children) stops instead of hanging.
- `allOf` / `anyOf` / `oneOf`: **every** branch is collected. A field missed
  here could later be recommended for deletion, so over-collecting is the safe
  direction.
- Only 2xx responses count as declared output; error schemas are ignored.
- Free-form maps (`additionalProperties`) record the parent path only — their
  keys are not knowable from the spec.
- Specs are fingerprinted with SHA-256, so re-loading an identical document is
  a no-op while one changed character creates a new version.

**Finding that forced a change to the demo API:** the first run of the parser
against the real generated spec returned **zero** declared fields for
`/orders/{order_id}`. The endpoint was annotated `-> dict`, so FastAPI emitted
"an object, contents unknown". A spec that declares nothing makes Task 18's
drift and ghost detection impossible to demonstrate. Response models
(`OrderOut`, `CustomerOut`, `AddressOut`, `ItemOut`, `ShippingOut`) were added
and applied to `GET /orders/{order_id}` and `POST /orders`.

`/orders` (the list) and `/customers/{customer_id}` were **deliberately left
undeclared**: the list endpoint's sparse-fieldset responses cannot fit a fixed
model, and leaving them undeclared gives Task 18 genuine drift to detect.

The legacy fields are declared on purpose — documented, shipped, and unused is
precisely the situation the product exists to find.

**Bug during the edit:** the `response_model` change was applied to the wrong
decorator, leaving `get_order` behind `@app.post` and deleting the
`GET /orders/{order_id}` route entirely. Five tests failed at once —
404 on single-order reads, 422 on creates, and the middleware logging a
concrete path because no route template matched. Diagnosed by listing every
decorator and function in file order and seeing the mismatch directly.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `168 passed` (155 earlier + 13 new) |
| Spec loaded from the live demo API | `stored`, `<N>` declared fields |
| Second load | `unchanged` — checksum recognised the identical document |
| Cycle safety | self-referencing schema parsed without hanging |

**Interview talking point:** a specification is a claim, not evidence. The
parser's job is to capture the claim faithfully — including its gaps — so the
system can report where claim and reality disagree. The demo API's `-> dict`
annotation is the most common form of that gap in real codebases: the endpoint
works perfectly and documents nothing.

### Task 18 — Schema diff: drift, ghost and unobservable ✅ 2026-12-11

**Files:** `services/collector/collector/diff.py`,
`services/collector/scripts/report_drift.py`, `tests/test_diff.py`.

**Goal:** put declared (Task 17) and observed (Task 13) side by side and
classify every field.

| Class | Meaning | Why it matters |
|---|---|---|
| matched | declared and observed | normal |
| drift | observed, never declared | undocumented behaviour clients may already depend on, with no contract covering it |
| ghost | declared, never observed | the documentation is lying; developers write code against a field that never arrives |
| unobservable | declared, and the SDK cannot see it | absence of evidence, explicitly not treated as evidence of absence |

**Result against real data:**
`{'matched': 54, 'drift': 43, 'ghost': 1, 'unobservable': 4}`

- **Genuine ghost:** `GET /orders query.page` — declared in the spec, never used
  by any consumer across 300 simulated requests.
- **Genuine drift:** 11 fields on `/customers/{customer_id}` and the `/orders`
  list response, both deliberately left undeclared in Task 17.

**The finding that changed the design — false ghosts.** The first run reported
five ghosts, four of them `POST /orders body.*`. Those fields are not unused;
the SDK cannot observe request bodies at all (the deliberate ASGI limitation
from Task 13). Reporting them as "declared but never observed" implies evidence
that does not exist, and had Task 19 inherited it, the verdict engine would
have recommended deleting the fields every create request depends on — the
worst failure this product could produce.

Fixed by adding a fourth classification. `UNOBSERVABLE_PREFIXES` lists path
prefixes the SDK has no way of seeing; those are reported separately with the
reason, never as ghosts. The rule generalises: any future blind spot gets
declared as one rather than silently inflating the deletion list.

**Design decisions:**
- Classification is a pure function over two sets, so the logic is tested in
  milliseconds with no database; the database functions only load the sets.
- Identity is `(method, route, path)`. The same path on a different route or
  method is a different field, and tests assert that.
- Output is sorted, so reports are stable and diffable.
- `diff_spec_versions` compares two spec versions and returns added/removed —
  the input the Task 22 CI gate needs to ask "is anyone still using what this
  pull request removes?"

**Known limitation carried into Task 19:** sparse-fieldset request signals are
compared against declared response paths, so `GET /orders id` (a consumer
asking for `id` via `?fields=id`) is reported as drift. On this API that is
arguably correct, since the list endpoint declares no response shape at all —
but the general rule needs the route-aware, envelope-aware resolution recorded
in the Task 13 finding.

**Bugs found and fixed:**
- Raw-SQL inserts into `spec_field` failed with a NOT NULL violation on
  `deprecated`. The ORM defines `default=False`, which SQLAlchemy applies in
  Python, not in the database — so any insert bypassing the ORM produces NULL.
  The same gap exists on `usage_bucket.bucket_size`, `count`, `sample_rate`,
  `spec_version.source` and `verdict.confidence`. Server-side defaults are
  scheduled for Task 24.
- `UNOBSERVABLE_PREFIXES` was pasted twice, and two older tests asserted the
  three-key summary after a fourth key was added.

**Verified:** `pytest -q` → `181 passed` (168 earlier + 13 new).

**Interview talking point:** the four-way classification instead of three. A
monitoring tool's credibility rests on never implying evidence it does not
have. Separating "we looked and saw nothing" from "we cannot look" is the
difference between a recommendation an engineer can act on and one that will
eventually cause an outage.
cd $HOME\apiattic
$entry = @'

### Task 19 — The verdict engine ✅ 2026-12-22

**Files:** `services/collector/collector/verdict.py`,
`services/collector/scripts/run_verdicts.py`, `tests/test_verdict.py`.

**Goal:** turn facts into judgements an engineer can act on — keep, remove, or
not yet known — each carrying the evidence and confidence behind it.

**Verdicts:** `in-use`, `exposed-only`, `dead`, `insufficient-evidence`,
`unobservable`. `safe_to_remove` is true only for a removal verdict at or above
0.95 confidence, so anything uncertain fails closed.

**The confidence arithmetic:** with sampling rate p and n requests on a route,
the chance of noticing a field used on every request is `1 - (1-p)^n`
(detection power). The smallest usage level that can be ruled out at 99%
confidence is `ceil(ln(0.01) / ln(1-p))` — 44 uses at p=0.1. Below the
confidence target, the only honest verdict is insufficient-evidence.

**Three defects found by running it on real data, each fixed:**

1. **First run recommended deleting 82 of 97 fields**, including
   `items[*].customer.email`. Cause: `/orders` returns an envelope
   `{page, limit, total, items: [...]}`, so a consumer asking `?fields=id`
   produces a request signal on the bare path `id` while the real field lives
   at `items[*].id`. Fixed with envelope detection and request-target
   resolution.
2. **The fix silently did nothing.** `_promote_fieldset_requests` grouped by
   route alone, but field identity everywhere else is `(method, route, path)`.
   `POST /orders` returns a single order containing a top-level `id`, so every
   bare name looked like a direct match and promotion never ran. One dropped
   dimension, no error, wrong results.
3. **Exposure was still being treated as evidence of non-use.** `partner-acme`
   takes whole payloads and never names a field, so what it reads is invisible
   from the server. Verdicts now weight confidence by the share of a route's
   consumers that use sparse fieldsets; where none do, the verdict is
   insufficient-evidence rather than a removal recommendation. A further bug
   here: the naming tally was computed after promotion, which had already
   copied enveloped consumer counts onto those paths and made a route look
   fully observable. It is now computed from genuine request signals first.

**Final result on real data (30-day window):**
`{'insufficient-evidence': 63, 'in-use': 7, 'exposed-only': 26, 'dead': 2,
'unobservable': 4}` with **2** fields marked safe to remove:
`GET /orders query.page` (declared, never used) and
`GET /orders legacy_discount_code` (no observations in the window; traceable to
leftover manual test traffic).

**Operational note:** a 14-day window now returns all-insufficient, because the
simulated traffic is older than that. The engine is correct; the data aged out.
Re-running the simulator or widening the window restores it.

**Known limitations:** route observation count is approximated by the
most-observed field on the route, and every verdict records that it is an
approximation. Envelope detection is a heuristic requiring the prefix to cover
half a route's response paths. Demonstrating a confident `exposed-only`
recommendation needs a route where every consumer names fields — a simulator
change, not an engine change.

**Verified:** `pytest -q` → `207 passed` (181 earlier + 26 new).

**Interview talking point:** the first version of this engine would have
deleted most of the API. Three rounds of running it against real traffic turned
it into one that makes two recommendations and says "I cannot tell" about a
hundred others. The hard part of a tool like this is not computing an answer —
it is knowing which questions the measurement method is not entitled to answer.
'@
Add-Content -Path docs\PROJECT_RECORD.md -Value $entry -Encoding utf8
git add -A
git commit -m "feat: verdict engine with envelope resolution and observability-weighted confidence"
git push
cd $HOME\apiattic
$entry = @'

### Task 20 — Verdict and check APIs ✅ 2026-12-22

**Files:** `services/collector/collector/main.py` (four endpoints),
`services/collector/collector/schemas.py` (five response models),
`tests/test_api.py`.

**Goal:** make the engine reachable over HTTP, so the dashboard (Task 21) and
the CI gate (Task 22) have something to call.

| Endpoint | Caller | Answers |
|---|---|---|
| `GET /v1/summary` | dashboard header | field count and counts per verdict |
| `GET /v1/fields` | dashboard field tree | observed fields with usage, filterable and paginated |
| `GET /v1/verdicts` | dashboard main view | every verdict with its evidence |
| `POST /v1/check` | CI gate | "this PR removes these fields — is that safe?" |

**Decisions:**
- `/v1/check` is a POST despite changing nothing, because it carries a list of
  fields and GET requests should not have bodies.
- **It always returns HTTP 200**, with the answer in `blocked`. A non-2xx would
  make "this change is unsafe" indistinguishable from "the service is down",
  and a gate that cannot tell those apart is one a team eventually switches
  off. Real errors stay real errors.
- **Fails closed.** Anything not explicitly `safe_to_remove` blocks — including
  a field APIAttic has never observed, which returns a synthetic `unknown`
  verdict. No record is not the same as cleared.
- Filtering and pagination happen in SQL, not in the caller.
- All four endpoints reuse the existing API-key dependency, so authentication
  and project scoping are identical to ingest.

**Verified:**

| Check | Result |
|---|---|
| `pytest -q` | `219 passed` (207 earlier + 12 new) |
| `GET /v1/summary?window_days=30` | 102 fields; `{insufficient-evidence: 63, in-use: 7, exposed-only: 26, dead: 2, unobservable: 4}`; 2 safe to remove |
| `POST /v1/check` with `query.page` and `items[*].id` | `blocked: true`, `items[*].id` blocking as `in-use`, `query.page` allowed |
| Unknown field | blocked with verdict `unknown` |
| Commit | `d81ef9b` |

**Interview talking point:** why a blocking result is HTTP 200. The gate has
three possible outcomes — safe, unsafe, and unreachable — and conflating two of
them is how safety checks end up disabled. The status code reports whether the
service worked; the body reports what it decided.
'@
Add-Content -Path docs\PROJECT_RECORD.md -Value $entry -Encoding utf8
Select-String -Path docs\PROJECT_RECORD.md -Pattern "^### Task 19|^### Task 20" | ForEach-Object { $_.Line }
cd $HOME\apiattic
$entry = @'

### Task 21 — React dashboard ✅ 2026-12-22

**Files:** `apps/dashboard/` — `package.json`, `vite.config.js`, `index.html`,
`src/main.jsx`, `src/App.jsx`, `src/api.js`, `src/styles.css`;
`services/collector/collector/main.py` (CORS); two CORS tests in
`tests/test_api.py`.

**Goal:** make the verdicts readable by a person rather than a terminal.

**What it shows:** stat cards (field count, safe-to-remove count, and a count
per verdict), filter buttons per verdict, a window selector (7/14/30/90 days),
and a table of every field with its verdict, confidence and full
recommendation — including the observability caveat, so the reasoning is
visible in the product rather than buried in a log.

**Decisions:**
- Plain JavaScript with React and Vite, no component library and no chart
  library. Two runtime dependencies keeps the build small and the failure
  surface narrow. TypeScript would be more typical in industry and is recorded
  as a deliberate simplification, not an oversight.
- All HTTP lives in `src/api.js`; no component knows the API exists. Swapping
  the transport later touches one file.
- `useEffect` re-fetches when the window or filter changes, with a `cancelled`
  flag so a slow earlier request cannot overwrite a newer one — a race that
  silently shows stale data.
- CORS is restricted to the two local development origins, and a test asserts
  an unknown origin gets no allow header.

**Known limitation, stated rather than hidden:** the API key is read from
`.env.local` and ends up in the browser bundle, where anyone can read it.
Acceptable for local development; **not acceptable deployed**. A production
dashboard needs a login and a short-lived read-only token issued server-side.
`.env.local` is gitignored.

**Problems hit:** the collector was repeatedly already bound to port 8000 from
an earlier run, and the older process predated the CORS middleware, so the
browser discarded every response while the API itself looked healthy. Resolved
by killing the process on the port before restarting. Worth remembering: a
stale server with old code is indistinguishable from a broken new one.

**Verified:** `pytest -q` → `221 passed` (219 earlier + 2 new). Dashboard
renders live data from the collector at `http://localhost:5173`.

**Interview talking point:** why the recommendation text, not just the verdict,
is shown in the table. A tool that prints "exposed-only, 0.67" invites blind
trust; one that prints "1 of 3 consumers never name fields, so their use of it
cannot be observed" invites a decision. The second is the one an engineer can
defend to their team.
'@
Add-Content -Path docs\PROJECT_RECORD.md -Value $entry -Encoding utf8
git add -A
git commit -m "docs: record task 21 completion"
git push

### Task 22 — GitHub Actions deprecation gate ✅ 2026-12-22

**Files:** `action/check_spec.py`, `action/action.yml`,
`.github/workflows/api-deprecation-gate.yml`, `tests/test_gate.py`.

**Goal:** turn the advice into enforcement. A pull request that deletes a field
someone still uses fails the build, with the evidence written into the run
summary.

**How it works:** the script flattens the OpenAPI document on the pull request
and the one on the base branch, takes the set difference to find removed
fields, posts them to `POST /v1/check`, and returns exit code 1 if any are
blocked. `mode: warn` reports without failing, for teams adopting the gate
gradually.

**Decisions:**
- **Fails closed.** If the collector cannot be reached, the gate fails. A
  safety check that passes silently when it cannot run is worse than no check,
  because it manufactures confidence nobody earned.
- The HTTP call is injected into `run()` as a callable, so all ten tests run
  with no network and no database. The transport is the only untested line.
- Output is markdown written to both stdout and `GITHUB_STEP_SUMMARY`, and
  names the field, verdict, confidence and recommendation — not just "failed".
- Packaged as a composite action so another repository can consume it with
  four lines of YAML.

**Verified locally against the running collector, 30-day window:**
- Removing `GET /orders query.page` → **Passed**, exit code 0, cleared as
  `dead` with confidence 1.00.
- Removing `GET /orders query.fields` → **Blocked**, exit code 1, `in-use`,
  confidence 1.00, "explicitly requested by 2 consumer(s)".
- Collector pointed at a dead port → **Could not reach the collector**
  (WinError 10061), exit code 1. Fail-closed behaviour confirmed with a real
  connection error, not a mocked one.
- `pytest -q` → `231 passed` (221 + 10).

**NOT yet verified, stated plainly:** the workflow has never executed on
GitHub's runners. GitHub's machines are on the internet; the collector is on
localhost, so they cannot reach it. The workflow file and the two repository
secrets it expects (`APIATTIC_COLLECTOR_URL`, `APIATTIC_API_KEY`) only become
live once the collector is deployed in Task 26. Until then the gate is proven
logic with an unproven deployment path, and should be described that way.

**Interview talking point:** why fail-closed was the right default here even
though it is the annoying one. A deprecation gate exists to prevent an outage
that only shows up in someone else's system days later. If it waves changes
through whenever the evidence service is down, the one time it matters is
exactly the time it will not fire. The cost of being wrong is asymmetric, so
the default follows the asymmetry.

### Task 23 — Testing hardening: coverage, property tests, CI ✅ 2026-12-23

**Files:** `.coveragerc`, `requirements-dev.txt`, `tests/test_properties.py`,
`tests/test_persistence.py`, four tests added to `tests/test_gate.py`,
`.github/workflows/tests.yml`; fixes to
`services/collector/alembic/versions/09469aa21c2b_initial_schema.py`,
`tests/test_buffer.py`, `tests/test_environment.py`.

**Goal:** be able to answer "what do your 221 tests actually cover?", and prove
the suite passes somewhere that is not this laptop.

**What was added:**
- Branch coverage via pytest-cov. Measured, not guessed: 90% at the start of
  the task, 94% at the end.
- Ten property-based tests (Hypothesis) over `extract_paths` and
  `detection_power`. The valuable one asserts that array length does not change
  the path set — the invariant the whole array-collapsing design rests on.
- Four tests for `check_spec.main()`, covering argument parsing, the GitHub
  step summary, and `mode=warn`, taking the CI gate from 63% to 91%.
- Six persistence tests for `store_spec` and `store_verdicts`, run inside a
  transaction that is always rolled back. These turned "re-uploading the same
  spec is a no-op" from a claim proven by one manual run into something the
  suite proves every time.
- A GitHub Actions workflow running the suite on Ubuntu against a PostgreSQL 16
  service container, applying migrations first and uploading the test log.

**Three bugs found, two of them real:**

1. **The schema was not reproducible from scratch.** The initial alembic
   migration contained `DROP INDEX idx_practice_usage_route_path` and
   `op.drop_table('practice_usage')`, autogenerated from the Task 10 SQL
   practice table that happened to exist in the development database. Those
   statements succeeded locally and failed on every fresh database. Anyone
   cloning the repo would have been unable to create the schema. Removed.

2. **A test that only passed because of Windows.**
   `test_sampling_is_deterministic_with_a_seeded_rng` filled two buffers and
   compared snapshots, which include `first_seen` and `last_seen` from the
   clock. Windows `time.time()` only advances about every 15 ms, so both
   buffers read the same value and the test passed. On Linux the clock is finer
   and the test failed. It had never been testing seeded determinism at all.
   Fixed by injecting a fixed clock, which the buffer already supported.

3. `test_running_inside_project_virtualenv` is a laptop check and now skips when
   the `CI` environment variable is set.

Hypothesis also caught a wrong assumption in a test I wrote — `extract_paths`
returns a list, not a set — and shrank the counter-example to `{'_': None}`.

**Known gap, deliberately left:** Schemathesis fuzzing against the demo API's
own specification was considered and deferred. It pins versions of httpx,
pytest and starlette that conflict with this project's pinned set, and the
drift engine already compares the specification against observed reality, which
covers most of the same ground. Worth revisiting if the dependency conflict
eases.

**Verified:** `pytest -q` → `251 passed` locally. GitHub Actions run 51354645112
on commit d5b4940 → success: migrations applied to an empty PostgreSQL 16 and
all 251 tests passed on Ubuntu.

**Interview talking point:** CI's value was not running tests that already
passed. It was running them somewhere that was not my machine, which exposed
two bugs invisible locally — a migration that could never have been applied by
anyone else, and a test whose success depended on the granularity of the
Windows clock. Both had been in the repository for weeks, both were silent, and
no amount of local testing would have found either.

### Task 24 — Security and tenancy ✅ 2026-12-30

**Files:** migrations `b7f3c21a9e04_server_side_defaults.py` and
`c4a8e51d2b37_read_only_keys.py`; `collector/ratelimit.py`;
`collector/models.py`, `collector/main.py`;
`scripts/revoke_key.py`, `scripts/issue_key.py`;
`tests/test_defaults.py`, `tests/test_revocation.py`,
`tests/test_ratelimit.py`, `tests/test_readonly.py`;
`tests/conftest.py` gained the shared rolled-back database fixtures.

#### Part 1 — data integrity and key revocation

Six columns had Python-side defaults only (`spec_field.deprecated`,
`usage_bucket.bucket_size/count/sample_rate`, `spec_version.source`,
`verdict.confidence`). Any write that bypassed the ORM hit a NOT NULL
violation — the gap first seen in Task 13, where the test was changed instead
of the schema. A migration adds real database defaults, the models mirror them,
and six tests read `information_schema` to confirm the database itself would
supply the value.

Revocation already worked: `authenticate` filtered on `revoked_at IS NULL`.
What was missing was a way to use it and any proof it worked. `revoke_key.py`
lists and revokes keys, setting `revoked_at` rather than deleting the row so
the audit trail survives. Three tests cover a valid key, a revoked key and an
unknown key. Key id 12, a stray credential from the 7 December setup, was
revoked live on 23 December; the dashboard, on key 13, was unaffected.

#### Part 2 — rate limiting

A per-project fixed-window limiter, 120 ingest batches a minute. An SDK
flushing every five seconds uses twelve, so a normal client never notices while
a runaway retry loop is stopped. Over the limit returns 429 with `Retry-After`.
The clock is injectable, so nine tests run without sleeping, and one of them
exercises the FastAPI dependency rather than only the limiter class. Expired
windows are pruned so the dictionary cannot grow without bound.

**Limitation, stated plainly:** the counters live in one process's memory. With
several workers each keeps its own, so the effective limit multiplies by the
worker count. The standard remedy is a shared store such as Redis, which this
project does not have because it must cost nothing to run. For the
single-instance deployment this project targets, the limit is exact.

Only ingest is limited. The read endpoints are polled by the dashboard and
cannot fill the database.

#### Part 3 — read-only keys

The dashboard's key is compiled into the browser bundle by Vite, where anyone
can read it — and it could write. A `read_only` column on `api_key`, a
`require_write_access` dependency, and `issue_key.py --read-only` fix the
blast radius: a leaked dashboard key can now only read. Verified live — the
read-only key returns 403 on `/v1/ingest` while the dashboard continues to
render.

**Limitation, stated plainly:** the key is still exposed in the bundle. This
reduces what a leak costs; it does not prevent the leak. A real fix needs a
login and a short-lived token issued per session, which is out of scope for a
project with no user accounts.

**Verified:** `pytest -q` → `273 passed` (260 → 269 → 273). Migrations apply
cleanly to an empty database in CI. GitHub Actions green on the part 1 and
part 2 commits.

**Problems hit:** `issue_key.py` ran and printed nothing, with no error. The
paste had dropped the final `if __name__ == "__main__": main()`, so Python
defined the function and exited successfully. A script that silently does
nothing is harder to diagnose than one that crashes — the exit code said
success and the database was untouched.

**Interview talking point:** three of these four changes narrow what goes wrong
when something else has already failed. Revocation matters once a key has
leaked; a read-only key matters once the bundle has been read; the rate limit
matters once a client is already misbehaving. None of them prevents the first
failure, and that is the point — security work is mostly about the second one.

### Task 25 — Measuring SDK overhead ✅ 2026-12-30

**Files:** `benchmarks/overhead_benchmark.py`, `benchmarks/overhead.md`.

**Goal:** replace the claim that monitoring does not hurt the monitored API
with a measured number.

**Result:** roughly 0.5 ms added per request at 488 bytes and roughly 0.75 ms
at 5,780 bytes, in-process, median of paired differences over 800 rounds,
reproduced across two runs.

**The finding worth having:** sample rates of 1.0, 0.1 and 0.0 are
indistinguishable — they agree to within about 0.1 ms. Recording nothing costs
what recording everything costs, so the whole overhead is consuming and
rebuilding the response body; path extraction and buffering are negligible
beside it. Sampling reduces stored rows and network traffic, not latency. That
contradicts the intuition the sampling feature was built on, and it means any
future optimisation must target the body round-trip rather than the sample
rate.

**Method correction, recorded because it matters more than the numbers:** the
first version timed each configuration in its own block. Its results were
unusable — the baseline measured 6.1 ms in one run and 2.9 ms in the next for
identical code, and sample rate 0.0, which does strictly less work, came out
slower than 1.0. Between-block machine drift exceeded the effect being
measured. Rewritten to interleave the configurations round by round and
compare each against the baseline from its own round, which cancels drift. The
rewritten benchmark reproduces across runs and never shows a cheaper
configuration costing more.

**Stated limits:** in-process measurement, so absolute figures are not
real-world latency and the percentage overhead is meaningless — 0.6 ms is 20%
of a 3 ms in-process request and about 1% of a 50 ms deployed one. The
background flush, batch serialisation and concurrent behaviour are not
measured. One laptop, other software running; the two runs differ by about
0.15 ms, so one significant figure is all this supports.

**Interview talking point:** the first benchmark gave a clean-looking answer
that was wrong, and the tell was an impossible ordering — a configuration
doing less work appearing to cost more. Treating that as a bug in the
measurement rather than a quirk in the data is what produced the real finding,
which was the opposite of what the sampling design assumed.
