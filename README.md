# Leave Request Tracker

A small FastAPI + PostgreSQL service where employees submit leave requests and
a manager approves or rejects them with an AI-written approval message as a
bonus. This is a take-home assessment implementation (see
`docs/DESIGN_NOTES.md`). The other tasks exercises can be found in `docs/ASSESSMENT_ANSWERS.md`.
Final-evaluation deliverables (deployment architecture + file storage): `docs/DEPLOYMENT_AND_STORAGE.md`.

## Quick start

```bash
cp .env.example .env   # then edit .env with your own secrets
docker compose up --build 
```

That's it. Docker Compose starts Postgres, Redis, and the API, applies the
Alembic migrations, and runs the seed script automatically.

- **Swagger UI:** http://localhost:8040/api/v1/docs (the root `/` redirects there)
- **Health check:** http://localhost:8040/health

### Seed users

A seed script runs automatically on startup and creates test users with known
credentials so you can log in immediately:

| Role     | Email                    | Password    |
|----------|--------------------------|-------------|
| Manager  | manager@example.com      | changeme123 |
| Employee | employee@example.com     | changeme123 |
| Employee | nkechi.okafor@example.com | changeme123 |

## How to review

Swagger is the interface.

1. `POST /api/v1/auth/login` with a seed user's email/password. Copy both the `access_token` and `refresh_token` from the response.
2. In Swagger, click **Authorize**. You'll see two separate entries:
   - **`AccessTokenBearer`** — paste the `access_token` here. Used by most routes (leave requests, `/logout-all`, etc).
   - **`RefreshTokenBearer`** — paste the `refresh_token` here. Used only by `/auth/refresh` and `/auth/logout`.

   Both need to be filled in separately — pasting into one does not fill the other, and each route only accepts the token type it expects.
3. As an employee, create and list your own leave requests.
4. Log in as the manager (new token pair, re-authorize both boxes) to see all requests and approve/reject them. The `PATCH .../status` response includes the AI-generated approval message.

### Endpoints

| Method | Path                                 | Role     | Description                                   |
|--------|--------------------------------------|----------|-----------------------------------------------|
| POST   | `/api/v1/auth/login`                 | public   | Login, returns access + refresh tokens        |
| POST   | `/api/v1/auth/refresh`               | any auth | Rotate tokens                                 |
| POST   | `/api/v1/auth/logout`                | any auth | Revoke a session                              |
| POST   | `/api/v1/auth/logout-all`            | any auth | Revoke all sessions                           |
| POST   | `/api/v1/leave-requests`             | employee | Submit a leave request                        |
| GET    | `/api/v1/leave-requests`             | both     | Employees see their own; managers see all     |
| GET    | `/api/v1/leave-requests/{id}`        | both     | View a request's detail                       |
| PATCH  | `/api/v1/leave-requests/{id}/status` | manager  | Approve/reject (`{"status": "approved"}`)     |

## AI approval message

On approval, the API calls an **OpenAI-compatible** provider to write a short,
friendly approval message. It works with OpenRouter, OpenAI, Gemini, and
Claude — just point `AI_BASE_URL` at your provider's endpoint.

Configure in `.env`:

```
AI_BASE_URL=https://openrouter.ai/api/v1   # any OpenAI-compatible base URL
AI_API_KEY=sk-or-v1-...                    # your provider key
AI_MODEL=openai/gpt-4o-mini                # any model id the provider exposes
```

**Never fails:** the status change is the critical-path action. If the AI call
times out, hits a rate limit, or the provider is down, the API falls back to a
deterministic template message and records `message_source: "template"` so you
can tell AI-written messages from fallback ones.


Tests use **testcontainers** (real Postgres + Redis, no mocks) plus
pytest-asyncio:

```bash
pytest tests/ -v
```

## Project structure

```
src/
├── main.py               # FastAPI app, lifespan (migrate → seed), router wiring
├── config.py             # pydantic-settings (DB, Redis, AI provider, seed creds)
├── middleware.py         # logging, CORS, trusted hosts, sessions
├── db/                   # async engine/session, declarative base, model imports
├── core/                 # error classes + handlers, structlog setup
├── auth/                 # login/refresh/logout, JWT, RBAC, seed users
├── leave_requests/       # models, schemas, repository, service, router
└── ai/                   # provider.py (SDK call), prompts.py, fallback.py
migrations/               # Alembic migrations (initial: user + leave_request)
tests/                    # testcontainers-backed pytest suite
docs/                     # design notes, written answers, build plan
```

## Task 7 — Submission Notes

### How should the reviewer run your solution?

**Run the API:**

```bash
cp .env.example .env          # then edit .env with your own secrets + AI provider key
docker compose up --build
```

Docker Compose starts Postgres, Redis, and the API, applies the Alembic
migrations, and runs the seed script automatically. Open Swagger at
http://localhost:8040/api/v1/docs (the root `/` redirects there) and use the
seed credentials in the table above to log in.

**Run the tests:**

```bash
pytest tests/ -v
```

Docker must be running — the suite uses **testcontainers** to spin up real
Postgres + Redis containers, so no mocks of the DB or Redis layer. See
`docs/TEST_PLAN.md` for the full coverage map.

### Which parts are complete, mocked, or intentionally simplified?

**Complete:**
- Auth: login, refresh (JTI rotation in Redis), logout, logout-all, JWT
  access/refresh token separation, RBAC (`employee` / `manager`).
- Leave requests: create, list (role-scoped), get, manager approve/reject.
- AI approval message with a deterministic template fallback that never
  fails the status change.
- Alembic migration for `user` + `leave_request`.
- Testcontainers-backed test plan for auth + leave_requests service and
  router layers.

**Intentionally simplified:**
- **No open "create user" endpoint.** A seed script creates known test users
  instead. An open signup would let anyone self-promote to `manager`, which
  isn't safe even in a demo.
- **Single manager for v1** — no team/multi-approver structure.
- **Managers don't submit their own leave** — no second-level approver
  exists, so it's stated as an assumption rather than built around.
- **AI message is synchronous** inside the `PATCH .../status` call. At this
  scale LLM latency is a non-issue; async (Celery) would be reconsidered at
  higher volume.
- **Email field on `User` is unused for delivery** — it's there because a
  real product would email the approval message; here the message just
  appears in the API response.
- **Staffing-shortage warning extension was skipped** due to time budget
  (proposed approach documented in `DESIGN_NOTES.md`).

**Mocked (tests only, and only where there's no real seam):**
- `src.ai.provider.generate_approval_message` is patched in the
  leave_requests service/router tests. A
  second test forces it to raise, to cover the template-fallback branch.
- `decode_token` is patched in one auth service test to hit the defensive
  "freshly signed token failed to decode" branch that can't be triggered
  with a valid secret.
- Everything else — Postgres, Redis, password hashing, JWT signing — runs
  for real.

### What were your most important technical and product decisions?

1. **The approval action never depends on the AI succeeding.** The status
   change is the critical-path business action; the message is an
   enhancement. On any provider failure the API falls back to a template
   and records `message_source: "template"` so AI-written and fallback
   messages are distinguishable. This is the single most important design
   choice in the codebase.
2. **Access and refresh tokens are separate token types, enforced at the
   dependency layer.** Refresh-only endpoints reject access tokens
   (`refresh_token_required`) and vice versa (`access_token_required`), and
   refresh JTIs are tracked in a Redis allowlist so logout/rotation actually
   revokes sessions rather than just expiring them.
3. **Role-based visibility, not role-based routes.** `GET /leave-requests`
   is one endpoint for both roles; the server filters by role so employees
   see only their own and managers see all. `GET /{id}` returns the same
   404 for "not found" and "not yours" so the endpoint never leaks whether
   a request exists that the caller can't access.
4. **`employee_id` comes from the JWT, never the request body.** Prevents
   an employee from submitting leave on someone else's behalf.
5. **One `PATCH .../status` endpoint** accepting `{"status": "approved" |
   "rejected"}` rather than separate `/approve` and `/reject` routes — less
  surface area, same behaviour.
6. **Seed users instead of open signup.** Lets the reviewer log in
   immediately without exposing a privilege-escalation footgun.

### What would you improve if you had one additional day?

- **Staffing-shortage warning** on approval — a plain SQL count of
  overlapping approved leave, returned alongside the approval response
  (documented but not built).
- **Rate limiting on login** to slow brute-force attempts.
- **A small CI workflow** running `ruff`, `mypy`, and `pytest` on push so
  the testcontainers suite is enforced on every PR.
- Emailing the approval message
- Broader automated test coverage beyond the core paths, and support
for more than one manager.

### What AI tools, code assistants, external libraries, or reference materials did you use?

- **Claude, GLM 5, OpenCode Zen**
- **OpenAI-compatible SDK (`openai` python package)** — used in
  `src/ai/provider.py` to call any OpenAI-compatible endpoint (OpenRouter,
  OpenAI, Gemini, Claude) for the approval message.
- **Key libraries:** FastAPI, SQLAlchemy 2.0 (async), Alembic, Pydantic v2,
  `pydantic-settings`, PyJWT, `pwdlib` (argon2 + bcrypt hashing), redis
  (async), structlog, tenacity, testcontainers, pytest-asyncio.


### Which part of the assessment best reflects how you work, and why?

More than any single feature, it's the **project structure and the
discipline behind it**. I organise code by domain, borrowing from DDD and
the onion pattern: `auth/` and `leave_requests/` are self-contained
modules, each owning its own `models`, `repository`, `service`, `router`,
`schemas`, `enums`, `exceptions`, and `errors`. The folder structure *is*
the architecture — a reviewer can open `leave_requests/` and understand the
whole feature without spelunking through a generic `utils/` or `services/`
dump, and `leave_requests` never reaches into `auth`'s internals except
through the public `User` model and the `get_current_user` dependency.

Inside each domain I keep the layers honest:
- **router** — HTTP only: parse the request, call the service, return the
  response. No business logic.
- **service** — business rules: status transitions, role-based scoping, the
  AI fallback decision.
- **repository** — persistence only. No business logic, no HTTP knowledge.

That separation is what made the test plan clean: service tests don't need
an HTTP client, and router tests don't re-test business logic.

A few concrete habits that fall out of this mindset and show up across the
codebase:
- **I write tests alongside features, not as an afterthought.** 
  I'd rather pay the cost of real
  Postgres + Redis via testcontainers than mock them mocks let the
  service↔repository↔DB contract drift silently, and I'd rather catch that
  in CI than in production.
- **I prefer the smaller, reversible decision.** One `PATCH .../status`
  endpoint instead of two, seed users instead of a signup flow, sync AI
  instead of Celery. Defer complexity until it's earned.

The **AI-fallback design** in `src/ai/provider.py` + `src/ai/fallback.py`
is the sharpest example of the same instinct: identify the one thing that
must always work (the status change), isolate the risky enhancement (the
LLM call) behind a try/except, and make the failure path deterministic and
observable (`message_source: "template"`). The feature degrades gracefully
instead of breaking — and because the fallback is recorded, you can later
measure how often the AI path actually succeeds in production without adding
new instrumentation.
