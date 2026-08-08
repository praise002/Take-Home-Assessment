# Final Evaluation — Deployment Architecture & File Storage

This document answers the two final-evaluation questions:

1. **Deployment Architecture Diagram** — how the solution is architected today and
   how it would be deployed to production.
2. **File Storage Approach** — how (and whether) the application stores files,
   and the reasoning behind the choice.

---

## 1. Deployment Architecture Diagram

### Current architecture (as built, development)

The solution is a single-host Docker Compose stack. There is no frontend — the
reviewer interacts with the API through Swagger UI.

```
                          ┌────────────────────────────────────────────────────┐
                          │          Docker Compose (single host)             │
                          │                                                    │
  Browser (Swagger UI)    │   ┌────────────────────────────────────────────┐   │
  http://localhost:8040   │   │  api container                             │   │
  ───────────────────────►│   │  FastAPI / uvicorn (src.main:app)          │   │
   /api/v1/docs           │   │  lifespan on startup:                      │   │
                          │   │   • wait for Postgres to accept connections│   │
                          │   │   • run Alembic migrations                 │   │
                          │   │   • seed test users                        │   │
                          │   └───────┬────────────────────────┬───────────┘   │
                          │           │                        │               │
                          │           ▼                        ▼               │
                          │   ┌──────────────┐        ┌─────────────────┐      │
                          │   │  PostgreSQL 17│        │  Redis 7        │      │
                          │   │  users,      │        │  refresh-token  │      │
                          │   │  leave_      │        │  JTI allowlist  │      │
                          │   │  requests    │        │  (session       │      │
                          │   │  (named      │        │   revocation)   │      │
                          │   │  volume)     │        └─────────────────┘      │
                          │   └──────┬───────┘                                 │
                          │          │                                         │
                          │   ┌──────┴───────┐                                 │
                          │   │  Adminer     │                                 │
                          │   │  (DB admin   │                                 │
                          │   │   UI)        │                                 │
                          │   └──────────────┘                                 │
                          └────────────┬───────────────────────────────────────┘
                                       │  outbound HTTPS
                                       ▼
                          ┌──────────────────────────────┐
                          │  AI provider                 │
                          │  (OpenAI-compatible:         │
                          │   OpenRouter / OpenAI /      │
                          │   Gemini / Claude)           │
                          └──────────────────────────────┘
```

Component roles:

- **API container** — FastAPI + uvicorn, the whole application. On startup it
  runs Alembic migrations and seeds the test users, so `docker compose up` is
  the entire onboarding.
- **PostgreSQL 17** — primary datastore. Holds `user` and `leave_request`
  records. Data lives on a named Docker volume so it survives container
  restarts.
- **Redis 7** — stores the allowlist of active refresh-token JTIs, which is
  what makes logout/refresh rotation actually revoke sessions. No persistence
  is required for this use.
- **Adminer** — optional convenience for inspecting the database during
  review.
- **AI provider** — an outbound HTTPS call to an OpenAI-compatible endpoint.
  The API calls it only to write the approval message; on any failure it falls
  back to a deterministic template (see `src/ai/provider.py`).

### Production target architecture

For a real production deployment, the same application moves onto managed
infrastructure. 

```
 ┌─────────────────────┐      HTTPS/TLS
 │  Browser / frontend │ ─────────────────► ┌──────────────────────────────┐
 │  (React/Vite, etc.) │                     │ Reverse proxy / load         │
 └─────────────────────┘                     │ balancer                    │
                                             │ • TLS termination            │
                                             │ • routing to API instances   │
                                             └──────────────┬───────────────┘
                                                            │
                                                            ▼
                                             ┌──────────────────────────────┐
                                             │  API containers (xN)         │
                                             │  FastAPI / uvicorn           │
                                             │  horizontally scaled         │
                                             └───────┬──────────────┬───────┘
                                                     │              │
                        ┌────────────────────────────┘              └────────────────────────────┐
                        ▼                                                                       ▼
             ┌─────────────────────────┐                                            ┌──────────────────────┐
             │  Managed PostgreSQL     │                                            │  Managed Redis        │
             │  (RDS / Supabase /      │                                            │  (Upstash /          │
             │   Neon / Railway DB)    │                                            │   ElastiCache)       │
             │  automated backups,     │                                            │  point-in-time       │
             │  HA                     │                                            │  recovery            │
             └────────────┬────────────┘                                            └──────────────────────┘
                          │  outbound HTTPS
                          ▼
             ┌────────────────────────────────┐
             │  AI provider (OpenAI-compatible)│
             └────────────────────────────────┘

  Secrets:  managed secrets manager (not .env) — DATABASE_URL, REDIS_URL,
            SECRET_KEY, JWT_SECRET_KEY, AI_API_KEY
  CI/CD:    GitHub Actions → ruff (lint) → mypy (typecheck) → pytest
            (testcontainers suite) → build & push container image → deploy
  Observability:  structured logs (structlog) shipped to a log aggregator;
            health endpoint used by the platform's uptime checks
```

**How the pieces move from the current stack to production:**

- **Database & Redis** move to managed instances — Postgres on RDS, Supabase,
  Neon, or the database provided by the hosting platform, and Redis on Upstash
  or ElastiCache. Managed Postgres gives automated backups and failover; the
  app connects over an encrypted connection string from a secrets manager.
- **The API container** is deployed behind HTTPS on a platform like Fly.io,
  Render, Railway, DigitalOcean, or ECS, with a reverse proxy / load balancer
  in front for TLS termination and horizontal scaling. Migrations run as an
  explicit deploy step, and the seed script is gated to
  non-production environments.
- **Secrets** move from `.env` into a proper secrets manager, so credentials
  are never committed or baked into images.

**PaaS vs. IaaS (what you own depends on where you run it):**

- **On a PaaS (Railway, Fly.io, Render):** most of the operational plumbing —
  HTTPS certificates, load balancing, container registry, health checks,
  log shipping is handled by the hosting provider. You supply the Dockerfile
  (already present) and the environment variables; the platform does the rest.
  This is the fastest path to production for a small team.
- **On IaaS (EC2, DigitalOcean Droplet):** you own everything the PaaS would
  have done — a reverse proxy (e.g. Caddy/Traefik/NGINX) for TLS termination,
  the load balancer, OS patching, log shipping, and monitoring. A tool like
  **Coolify** can sit on top of a VM and provide a Heroku-like deploy surface,
  but the VM, certificates, and backups are still yours to operate.

### Deploying on Railway (the concrete path for this repo)

The repository already ships everything Railway needs: a `railway.json`, a
production `Dockerfile`, and a gunicorn runner.

**`railway.json`** tells Railway to build with the `Dockerfile` (the
`DOCKERFILE` builder), which paths to watch for rebuilds
(`requirements/prod.txt`, `requirements/base.txt`, `src/**`, `migrations/**`,
`scripts/**`, `Dockerfile`), and the deploy settings: a 300s startup timeout,
an always-restart policy.

**`Dockerfile`** is multi-stage. The `builder` stage installs
`requirements/prod.txt` — runtime dependencies only — into a Python venv. The
slim `runner` stage copies that venv plus the application code, sets
`ENVIRONMENT=production`, and starts `scripts/runner.sh`. Installing in one
stage and copying the venv into a smaller final image keeps the deploy image
small.

**`scripts/runner.sh`** first runs `alembic upgrade head` — Railway has no
release phase, so migrations run at container start — then launches gunicorn
as a master process whose workers are each a `uvicorn.workers.UvicornWorker`,
the standard production FastAPI setup:

```
gunicorn src.main:app \
  --workers ${WEB_CONCURRENCY:-4} \        # process count, set via WEB_CONCURRENCY
  --worker-class uvicorn.workers.UvicornWorker \
  --timeout 120 --graceful-timeout 30 \    # worker timeout + graceful shutdown window
  --keep-alive 5 \
  --max-requests 1000 --max-requests-jitter 50 \  # recycle workers to avoid memory creep
  --bind "[::]:$RUN_PORT"                  # binds Railway's PORT (default 8000)
```

**Services and environment:**

1. Create three services in the Railway dashboard (or `railway up` from this
   repo): the API, plus Railway **Postgres** and **Redis** plugins.
2. Set the API's environment variables:
   - `DATABASE_URL` — Railway Postgres provides a `postgres://...` URL; the
     app expects the async driver scheme, so set it to
     `postgresql+asyncpg://...` (swap the scheme of Railway's generated URL).
   - `REDIS_URL` — the internal URL Railway generates for the Redis plugin.
   - `ENVIRONMENT=production`
   - `SECRET_KEY`, `JWT_SECRET_KEY` — strong random values
   - `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL` — the OpenAI-compatible provider
   - `WEB_CONCURRENCY=4` to start; adjust per instance size
   - `BACKEND_CORS_ORIGINS`, `TRUSTED_HOSTS`, `FRONTEND_HOST` — the deployed
     app's own origin (e.g. `https://ascendx.up.railway.app`)
3. Railway provisions a TLS URL automatically. Use the Swagger UI at `<url>/api/v1/docs` and the
   seed credentials from the README to log in.

**Two things to be aware of when deploying:**

- **Migrations run on every container start** (`alembic upgrade head` in
  `runner.sh`). This is idempotent, but if multiple replicas start at once
  they can briefly race; with a single replica (the default) it's a non-issue.
- **Seed users are created in production too** — the startup seed runs in any
  non-test environment. For this assessment that's intentional (known login
  credentials for the reviewer); a real product would gate it to
  local/staging only.

---

## 2. File Storage Approach

**This application doesn't currently store files.** The leave-request flow in
this submission doesn't involve uploads — the request is just dates, a reason,
and a status. So there is no file storage to describe today; what follows is
the approach I would take if the app were extended to handle files (for
example, letting an employee attach a supporting document like a medical
certificate to a leave request).

If that extension were built, files would live in **cloud object storage**
rather than the database or local disk:

- **Cloudinary** for images/videos — it also handles resizing, optimization,
  and CDN delivery out of the box.
- **Cloudflare R2** for general file storage (documents, PDFs).

### Reasoning behind the chosen approach

- **Databases aren't built for large binary data.** Storing files as bytes in
  Postgres bloats the database, slows down backups, and makes queries and
  replication heavier than they need to be. The database should hold structured
  data and a *reference* to the file (a URL or file key), not the file itself.
- **Local disk storage doesn't fit a containerized deployment.** The app runs
  in Docker containers that can be redeployed, restarted, or scaled to multiple
  instances. Anything written to local disk would be lost on redeploy or
  inconsistent across instances. Object storage is external to the container
  lifecycle, so it persists regardless of what happens to the app containers.
- **Object storage is built for this exact use case** — durable, scalable file
  storage with direct URLs. The app itself never needs to serve file bytes; it
  just stores the reference (e.g. a `document_url` column) on the relevant
  record (like a `LeaveRequest`) and lets the client fetch the file directly
  from Cloudinary/R2.
- **Cost and simplicity** — R2 in particular has no egress fees, which matters
  if files are downloaded often, and both services have generous free tiers
  appropriate for a small business tool like this.

### What the flow would look like in practice

1. The client requests an upload URL from the backend.
2. The backend generates a **signed upload URL** (Cloudinary/R2 pre-signed) and
   returns it.
3. The client uploads the file **directly** to Cloudinary/R2 over HTTPS.
4. Only the resulting file URL/key is saved to the `LeaveRequest` record in
   Postgres
