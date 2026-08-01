# Leave Request Tracker

A small FastAPI + PostgreSQL service where employees submit leave requests and
a manager approves or rejects them — with an AI-written approval message as a
bonus. This is a take-home assessment implementation (see
`docs/DESIGN_NOTES.md` and `docs/PHASE_PLAN.md`).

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

There is no frontend — Swagger is the interface.

1. `POST /api/v1/auth/login` with a seed user's email/password. Copy the
   `access_token` from the response.
2. In Swagger, click **Authorize** and paste the token in.
3. As an **employee**, create and list your own leave requests.
4. Log in as the **manager** (new token) to see all requests and
   approve/reject them. The `PATCH .../status` response includes the
   AI-generated approval message.

### Endpoints

| Method | Path                                 | Role     | Description                                   |
|--------|--------------------------------------|----------|-----------------------------------------------|
| POST   | `/api/v1/auth/login`                 | public   | Login, returns access + refresh tokens        |
| POST   | `/api/v1/auth/refresh`               | public   | Rotate tokens                                 |
| POST   | `/api/v1/auth/logout`                | public   | Revoke a session                              |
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
