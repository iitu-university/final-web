# Project Proposal

Course Catalog lets students browse courses, save favorites, enroll, watch video lessons, and track progress. Admins manage courses, upload lesson videos, and check enrollment/completion analytics.

## Selected features (FX-01 — 3 points, 4-person team)

| Feature | Points | Why | UI | API | Access |
| --- | ---: | --- | --- | --- | --- |
| Favorites | 1 | Students can shortlist courses before enrolling. | Catalog, course page, `/favorites` | `GET /favorites`, `PUT /favorites/{id}`, `DELETE /favorites/{id}` | Student (own list only) |
| Similar courses | 1 | Helps visitors find alternatives using stored embeddings without extra LLM calls. | `/courses/[id]` | `GET /courses/{id}/similar?limit=4` | Everyone |
| Analytics | 1 | Shows admins enrollment trends, popular courses, and top completed lessons in SQL. | `/admin/analytics` | `GET /admin/analytics` | Admin only |

## Architecture

```text
Browser ── pages, httpOnly session, Route Handlers ──> Next.js 16 ── Bearer JWT ──> FastAPI
   └──── public GET reads & ticketed WebSocket ───────────────────────────────────────┘
                                                                                     ├─ PostgreSQL 18
                                                                                     ├─ videos volume
                                                                                     └─ mock / Gemini
```

## ER diagram

```text
students  0..1 ─── 0..1 users
students     1 ─── * enrollments      * ─── 1 courses
students     1 ─── * favorites        * ─── 1 courses
users        1 ─── * course_likes     * ─── 1 courses
courses      1 ─── * lessons          1 ─── * lesson_progress * ─── 1 students
courses      1 ─── 0..1 course_embeddings
```

## Weekly plan

| Week | Artyom (Backend / Lead) | Ilya (Frontend) | Yaroslav (Data & Security) | Dilshat (DevOps & AI) |
| --- | --- | --- | --- | --- |
| 10 | REST & GraphQL services | Auth forms & catalog | Schema, constraints, auth | `check_all.py` access matrix, README |
| 11 | Course & lesson CRUD, uploads | Admin pages & upload form | Lesson migrations & seed | Docker Compose, volumes, CI |
| 12 | HTTP Range, progress, WebSocket | Video player & live counters | Progress & favorites keys | Video & WS tests |
| 13 | AI endpoints & validation | Assistant & favorites UI | Embeddings table | Mock & live Gemini client |
| 14 | Query budget (N+1) & polish | Similar courses, analytics UI, a11y | Analytics SQL & indexes | Retrieval tuning, regression tests |
| 15 | Code review & defense prep | Demo rehearsal & screenshots | Prod security check | Public HTTPS deploy (Vercel + Railway) |

## Risks

- **Failed video upload:** must remove temp files and leave the lesson as a draft.
- **Dropped WebSocket:** client reconnects with backoff and refetches counts via REST.
- **AI provider outage / missing key:** return `503` on AI routes while keeping the rest of the app working.
- **Clean-clone reproducibility:** Compose + `check_all.py` tested twice in CI on every PR.
