# Task 2 — Engineering Task: Design Notes

Stack: FastAPI + PostgreSQL + Docker. No frontend — reviewer interacts via
Swagger (`/docs`). AI call is a plain SDK call (not LangChain/LangGraph —
no orchestration needed for a single-shot prompt).

## Data Model

### `User`
- `id`
- `name`
- `email` — not used to actually send anything in this project. Added because in a real product, the AI approval message would be emailed to the employee. For now, the message just shows up in the API response.
- `role` — `employee` | `manager`

### `LeaveRequest`
- `id`
- `employee_id` (FK → User)
- `start_date`
- `end_date`
- `reason` (optional, free text)
- `status` — `pending` | `approved` | `rejected`
- `approval_message` (nullable — filled on approval)
- `message_source` — `ai` | `template` (nullable — tracks how the message was produced, cheap to add, useful for future monitoring)
- `reviewed_by` (FK → User, nullable)
- `created_at`

## Assumptions
- Single manager for v1 (may be the owner or a delegated manager). Multi-manager/team structure is out of scope.
- Managers do not submit their own leave requests through this system in v1 (no second-level approver exists). Stated explicitly rather than built around.
- Auth: reused existing JWT login/logout/refresh template (already built, low marginal cost to include) with a `role` claim (`employee` | `manager`) used for access control.
- **No open "create user" endpoint.** Instead, a seed script runs automatically (e.g. on Docker startup) and creates a small set of test users — 1 manager, a few employees — with known login details. These are handed to the reviewer so they can log in right away.
  - Why: an open endpoint would let anyone sign up as a "manager," which is not safe even in a demo. A real product would only let an admin create users, or use an invite system. A seed script gets the same result (reviewer can log in and test) without that risk, and it's barely more work since test data was needed anyway.

## API Endpoints

- `POST /leave-requests` — employee submits a request. `employee_id` comes from the authenticated user (JWT), never from the request body.
- `GET /leave-requests` — list requests. Same endpoint for both roles; server-side filtering by role:
  - employee → only their own requests
  - manager → all requests
- `GET /leave-requests/{id}` — view a single request's detail.
- `PATCH /leave-requests/{id}/status` — manager approves/rejects. Body: `{"status": "approved" | "rejected"}`. One flexible endpoint rather than separate `/approve` and `/reject` routes.

### Example payloads

Request body (`POST /leave-requests`):
```json
{
  "start_date": "2026-08-10",
  "end_date": "2026-08-12",
  "reason": "Family event"
}
```

Response (after approval):
```json
{
  "id": 45,
  "employee_id": 12,
  "employee_name": "Amaka Obi",
  "start_date": "2026-08-10",
  "end_date": "2026-08-12",
  "reason": "Family event",
  "status": "approved",
  "approval_message": "Great news, Amaka! Your leave from Aug 10–12 has been approved. Enjoy your time off!",
  "message_source": "ai",
  "reviewed_by": 3,
  "created_at": "2026-08-01T09:15:00Z"
}
```

## AI-Generated Approval Message

- **Timing:** synchronous — generated inside the `PATCH .../status` call and returned in the same response. Chosen over async/background (Celery) because LLM latency (~1-3s) is a non-issue at this scale, and synchronous is far simpler to build and for a reviewer to test in one call. Would revisit if this needed to scale to high request volume.
- **Inputs to prompt:** employee name, leave start/end dates, approving manager's name.
- **System prompt:**
  > "You are an HR assistant that writes short, warm, and friendly approval messages for employee leave requests. Given the employee's name, leave start and end dates, and the approving manager's name, write a 1-2 sentence message congratulating them and confirming their approved dates. Do not invent any information beyond what is provided. Do not include policy details, payroll information, or anything not explicitly given to you."
- **User prompt (example):**
  ```
  Employee: Amaka Obi
  Leave dates: Aug 10, 2026 to Aug 12, 2026
  Approved by: Chidi Eze
  ```

### AI failure handling
- The approval action (status change) must **never fail** because of the AI — it's the critical-path business action; the message is an enhancement layered on top.
- On AI failure (timeout, rate limit, provider down): fall back to a deterministic template, e.g.
  > "Hi {employee_name}, your leave request from {start_date} to {end_date} has been approved by {manager_name}."
- `message_source` records whether the message came from `ai` or `template`.

## Input & Error Handling

- **Invalid input (e.g. malformed dates, missing fields):** handled by Pydantic → 422 automatically.
- **Logically invalid input (e.g. `end_date < start_date`):** Pydantic v2 `@model_validator` checking both fields together → still a clean 422, no manual endpoint-level `if` checks needed.
- **Database failure:** return 500 with a generic message (e.g. "Something went wrong, please try again later"). Raw DB errors are never shown to the client (avoids leaking schema/internal details) — logged server-side instead for debugging.
- **AI provider failure:** caught separately from DB failures; triggers the template fallback above rather than failing the request.

## Optional Extension (Staffing Shortage Warning) — Skipped

Skipped due to time budget. Proposed approach: count approved leave requests
that overlap a given date; if the number of employees on leave on any day
within the requested range exceeds a configurable threshold (or drops
staffing below a minimum headcount), return a warning alongside the
approval response — implemented as plain business-rule logic (a SQL
count/query), not AI.

## Open Items to Revisit When Coding
- Confirm Docker Compose setup (FastAPI + Postgres services).
- Decide on AI provider/SDK to call directly (no LangChain).
- Write Pydantic schemas (request/response models) matching the JSON shapes above.
- Write the seed script: creates 1 manager + 2-3 employees with known email/password, runs automatically on startup (e.g. via Docker entrypoint or a migration step). Print or document the login details so the reviewer can find them easily.
- Decide whether `email` is required or optional on `User` — either is fine since it's not used for real sending in this project.