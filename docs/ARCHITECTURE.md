# Architecture

## System overview

```text
Browser
  │ HTML, Server Actions, httpOnly cookie, /api/lessons/{id}/video
  ▼
Next.js 16 (App Router, React 19, TypeScript)
  │ internal HTTP to API_URL with Authorization: Bearer <jwt>
  ▼
FastAPI (Python 3.13) ── REST / Strawberry GraphQL ── services.py
  ▲                        │                            ├─ SQLAlchemy / psycopg ── PostgreSQL 18
  │ public GET & /ws       │                            ├─ lessons.py ── videos volume
Browser                    └─ events.py                 └─ assistant.py ── mock or Gemini
```

- **Public reads:** the browser calls FastAPI directly only for public catalog reads (`GET`, no credentials, CORS locked to `FRONTEND_ORIGIN`, exposing `X-Total-Count` and `X-SQL-Queries`) and WebSocket `/ws`.
- **Authenticated requests:** go through Next.js Server Actions or Route Handlers, which read the `httpOnly`, `Secure`, `SameSite=Lax` cookie `session` and attach `Authorization: Bearer`. JWT never reaches browser JS or `localStorage`.
- **Route guards:** `web/proxy.ts` does an early redirect when the cookie is missing; `web/lib/dal.ts` (`verifySession`) and the FastAPI backend enforce real auth, role, and ownership checks.
- **Shared business logic:** REST (`api/main.py`) and GraphQL (`api/graphql_api.py`) share `api/services.py`. Database constraints enforce uniqueness/integrity; REST returns RFC 9457 Problem Details (`application/problem+json`) with `errors` on `422`, and GraphQL returns `userErrors` for domain errors and GraphQL errors for access denials.
- **Query budget (API-05):** catalog list aggregates lesson counts and durations in `<= 3` SQL queries. `/my-courses` uses one GraphQL query with per-request DataLoaders (`<= 6` SQL queries regardless of enrollment count).

## ER diagram

```text
students (id PK) ── 0..1 ─── 0..1 users (id PK, student_id FK UNIQUE)
    │                                  │
    │ 1                                │ 1
    ├── * enrollments * ── 1 courses   └── * course_likes * ── 1 courses
    ├── * favorites   * ── 1 courses
    └── * lesson_progress * ── 1 lessons * ── 1 courses
                                                  │ 1
                                                  └── 0..1 course_embeddings

demo_seeds (name PK) — tracks one-time dev seed runs.
```

Key constraints (`api/models.py`, Alembic migrations `0001`–`0009`):
- `students`: `name >= 2` chars, unique lowercase `email`.
- `users`: `role IN ('student', 'admin')`, unique lowercase `email`, `student_id` FK (`ON DELETE SET NULL`, unique).
- `courses`: slug PK `^[a-z0-9]+(-[a-z0-9]+)*$` (`<= 64`), `title` 3–120, `description <= 2000`, `credits > 0`, `level` check, indexes on `title`, `level`, `is_elective`.
- `enrollments`: unique `(course_id, student_id)`, `course_id` FK `RESTRICT`, `student_id` FK `CASCADE`, indexed `enrolled_at`.
- `lessons`: `course_id` FK `CASCADE`, `position >= 1`, `duration_seconds` 1–21600, CHECK that `video_key`/`video_type`/`video_size` are either all NULL (draft) or all set (`video_type IN ('mp4', 'webm')`, `video_size > 0`).
- `lesson_progress`, `favorites`, `course_likes`: composite PKs with `ON DELETE CASCADE`.
- `course_embeddings`: `course_id` PK/FK `CASCADE`, `content_hash` length 64, non-empty `real[]` vector.

## Permissions

Guest without a valid token gets `401` on protected routes; authenticated user without role/ownership gets `403`; missing resource gets `404`. Ownership is always derived from the JWT, never from request parameters.

| REST route | Access |
| --- | --- |
| `GET /health`, `GET /stats/courses` | Everyone |
| `POST /auth/register`, `POST /auth/login` | Everyone |
| `GET /me` | Signed-in |
| `GET /courses`, `GET /courses/{id}` | Everyone |
| `POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}` | Admin |
| `POST /courses/{id}/like`, `DELETE /courses/{id}/like` | Signed-in (own like) |
| `GET /courses/{id}/lessons` | Everyone (published summaries); Admin also sees drafts & file metadata |
| `POST /courses/{id}/lessons`, `PUT /lessons/{id}`, `DELETE /lessons/{id}` | Admin |
| `GET /lessons/{id}`, `GET /lessons/{id}/video` | Enrolled student or admin; any signed-in user for preview |
| `PUT /lessons/{id}/video` | Admin |
| `PUT /lessons/{id}/progress` | Enrolled student only |
| `GET /courses/{id}/progress` | Signed-in (own progress) |
| `POST /students`, `GET /enrollments` | Admin |
| `GET /students/{id}`, `GET /students/{id}/enrollments` | Owner or admin |
| `POST /enrollments`, `DELETE /enrollments/{id}` | Owner or admin |
| `GET /search`, `POST /ai/recommend`, `POST /ai/ask` | Signed-in (shared 10 req/min limit) |
| `POST /ws/ticket`, `GET /ws` | Signed-in (ticket + exact `Origin`) |
| **FX** `GET /favorites`, `PUT /favorites/{id}`, `DELETE /favorites/{id}` | Student (own list only) |
| **FX** `GET /courses/{id}/similar` | Everyone |
| **FX** `GET /admin/analytics` | Admin |

GraphQL (`api/graphql_api.py`): `courses`, `course`, `Course.lessons` are public (published lessons only); `me`, `likeCourse`, `unlikeCourse` require login; `student`, `Student.email`, `Student.enrollments`, `Enrollment.progress`, `enroll` require owner or admin; `students`, `enrollments`, `Course.enrollments` require admin. Depth max 5, aliases max 10, `limit` 1–100, `MaskErrors` enabled, introspection and IDE disabled in production.

## Key decisions

| Decision | Why | Alternative rejected |
| --- | --- | --- |
| **403** for another student's profile/enrollments | Lets the UI distinguish permission denial from missing records. Draft lessons still return **404** so students cannot see unpublished items. | Uniform 404 hides existence but makes permission bugs harder to debug. |
| **In-memory login limiter** per normalized email (`services.py`) | Simple for a single Uvicorn worker: tracks 5 failures in 15 min with `monotonic()`, returns `Retry-After`, and runs `DUMMY_HASH` for unknown emails. | Redis/DB limiter adds extra infrastructure for a single-process setup. |
| **30s single-use WebSocket ticket** (`POST /ws/ticket`) | Browser cannot send `Authorization` header on WS handshake; a short-lived single-use ticket avoids leaking reusable credentials. | Passing JWT in `?token=` exposes a 15-minute credential in logs, browser history, and proxies. |
| **Post-commit broadcast** via per-client `asyncio.Queue` | Rolled-back transactions never emit false events; slow clients get dropped without blocking others. | Emitting inside DB transaction risks phantom updates. |
| **PostgreSQL `real[]` + Python cosine similarity** | Works on stock `postgres:18` without installing extensions; scanning tens of courses takes < 1 ms. | `pgvector` is better for thousands of rows, unnecessary overhead here. |
| **Next.js Route Handler for video upload & Range streaming** | Streams raw body directly to FastAPI, bypassing the 1 MB Server Action limit and the 10 MB proxy buffer while keeping JWT server-side. | Server Actions buffer the body; public static files would bypass enrollment checks. |
| **Progress keyed by `(student_id, lesson_id)`** | Canceling and re-enrolling keeps previous lesson completions. | Tying progress to `enrollment_id` would wipe history on cancel. |
| **SQL aggregation for analytics** | Single grouped queries using the `enrolled_at` index; no Python loops over raw rows. | Separate analytics event table adds write complexity for little gain. |

## Scaling & security notes

- **Login rate limit (`SEC-03`):** stored in a process-local `OrderedDict` behind a `Lock`. Limitations: resets on restart; with 2+ API instances each worker has its own counter (allowing `5 * N` attempts); limiting only by email allows an attacker to lock out a known user or spray passwords across many emails. At scale, move counters to shared Redis and combine per-email and per-IP limits.
- **WebSocket with multiple API instances (`RT-01`–`RT-03`):** in-memory `tickets` and `clients` maps only work in one process. With 2+ API instances, a ticket issued on instance A fails on instance B, and events published on A never reach sockets on B. Fix: store tickets/connection counts in Redis and fan out events via PostgreSQL `LISTEN/NOTIFY` or Redis Pub/Sub.
- **Video upload & streaming (`VID-03`, `VID-04`, `SEC-14`):** Route Handler (`/api/lessons/[id]/video`) is excluded from `proxy.ts` matcher and streams chunks to FastAPI. FastAPI verifies auth before reading the stream, checks magic bytes (MP4 `ftyp` at bytes 4–7 excluding `qt  `, WebM `1A 45 DF A3`), writes to a temp file in `VIDEO_DIR`, renames to `<uuid>.<ext>`, and deletes temp/old files safely. `GET` supports `Range` (`200`, `206`, `416`) with `Cache-Control: private, no-store` and `X-Content-Type-Options: nosniff`. With 2+ API instances, local volume breaks (404 on the other node) — fix with shared storage (NFS/EFS or S3-compatible object store).
- **CSRF & headers (`SEC-06`, `SEC-07`):** Next.js Server Actions check `Origin` against `Host`/`X-Forwarded-Host` automatically. Cookie-backed mutating Route Handlers (`PUT /api/lessons/[id]/video`, `POST /api/ws/ticket`) explicitly verify `Origin == FRONTEND_ORIGIN`. `proxy.ts` sets per-request CSP nonce, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and HSTS in production.
- **Dependency audit (`SEC-13`):** checked with `pip-audit -r api/requirements.txt` and `npm audit --omit=dev --prefix web`; no high/critical vulnerabilities or exceptions.

## Embeddings & search threshold (`AI-05`–`AI-07`)

Vectors are stored in `course_embeddings` (`model`, SHA-256 `content_hash` of `title + description + level`, `real[]` of size `EMBEDDING_DIMENSIONS=768`). `PUT /courses/{id}` updates the embedding after commit so provider failures never roll back course edits. `python reindex.py` fills missing or stale rows.

- **Mock mode (`SEARCH_MIN_SCORE=0.15`):** deterministic signed hashed bag-of-words with a small alias map and token-overlap check.
  - Calibration on the 12-course seed: `containerization` -> Docker and Compose (`0.236`), `versioning` -> Teamwork with Git (`0.289`), `optimization` -> Operations Research (`0.226`), `scripting` -> Practical Python (`0.243`), `qzxzzyy` -> no match.
- **Live Gemini mode (`SEARCH_MIN_SCORE=0.64`, `gemini-embedding-2`, 768 dims):**
  - Positive queries: `containerization` (`0.726`), `versioning` (`0.644`), `optimization` (`0.693`), *"Which course covers PostgreSQL indexes?"* (`0.788`), *"Which course teaches Docker and persistent database volumes?"* (`0.804`).
  - Unrelated queries: `violin tuning` (`0.541`), `Japanese traditional cooking` (`0.553`), *"How do I tune a violin?"* (`0.510`).
  - Threshold `0.64` sits cleanly in the gap between unrelated (`<= 0.591`) and relevant (`>= 0.644`).

## Additional libraries & known limitations

Extra libraries beyond the starter template: `google-genai` (Gemini SDK), `httpx2` (SDK transport), `scalar-fastapi` (Scalar API Reference at `/docs` in development), `websockets` (WS server/tests), `anyio` (async file I/O), `class-variance-authority`, `clsx`, `tailwind-merge` (UI components).

Out of scope (per specification section 2): email verification, password reset, 2FA, refresh tokens / JWT revocation (tokens expire in 15 min), multi-instance API deployment, video transcoding / HLS / CDN, payments, emails, i18n, mobile app. Public HTTPS deployment runs on Vercel (`https://final-web-gray.vercel.app`) and Railway (`https://final-web-production.up.railway.app`).
