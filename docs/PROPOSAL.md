# Course Catalog proposal

A student should be able to compare courses, enroll and resume a video lesson. An administrator should be able to publish a lesson and see whether students use it. The four-person team selected three basic extensions worth one point each under FX-01.

## Scope and permissions

| Feature and reason | Interface | API | Access |
| --- | --- | --- | --- |
| Favorites let students keep a private shortlist before enrolling. | Catalog, course page and `/favorites` | `GET /favorites`, `PUT` and `DELETE /favorites/{id}` | Student, own list only |
| Similar courses give visitors another option when the current course is unsuitable. Stored vectors keep browsing independent of Gemini. | `/courses/[id]` | `GET /courses/{id}/similar?limit=4` | Everyone |
| Analytics lets administrators compare enrollment trends with likes and lesson completions. | `/admin/analytics` | `GET /admin/analytics` | Admin only |

The extensions preserve existing route permissions. All changes to private data pass through the Next.js server.

## Architecture

```text
Browser ── pages and session ──> Next.js ── Bearer token ──> FastAPI
   └──── public reads and ticketed WebSocket ────────────────┘
                                                            ├─ PostgreSQL 18
                                                            ├─ videos volume
                                                            └─ mock or Gemini
```

## Data relationships

```text
students  0..1 ─── 0..1 users
students     1 ─── * enrollments   * ─── 1 courses
students     1 ─── * favorites     * ─── 1 courses
users        1 ─── * course_likes  * ─── 1 courses
courses      1 ─── * lessons       1 ─── * lesson_progress * ─── 1 students
courses      1 ─── 0..1 course_embeddings
```

Analytics groups existing rows in SQL. An index on enrollment time supports the 30-day view. The [architecture notes](ARCHITECTURE.md) describe keys, deletion rules and the independent demo seed marker.

## Weekly work plan

| Week | Artyom | Ilya | Yaroslav | Dilshat |
| --- | --- | --- | --- | --- |
| 10 | REST and GraphQL rules | Login and catalog | Identity and constraints | Access checks and README |
| 11 | Course and lesson APIs | Admin forms and upload | Lesson migration and seed | Compose, volumes and CI |
| 12 | Range, progress and socket events | Player and live counters | Progress and favorite keys | Two-client and video tests |
| 13 | Recommendation contract | Assistant and favorites | Embedding storage | Mock and live clients |
| 14 | Query budget and integration | Similar courses, charts and accessibility | Analytics index and audit | Retrieval, regression tests and freeze |
| 15 | Explain transactions and review | Rehearse demo and fallback | Verify production settings and permissions | Prepare release, verify HTTPS once hosted |

## Risks and acceptance

A failed upload must leave a usable draft. A dropped socket must reconnect and reread counts. An unavailable model must leave the catalog usable. A clean checkout must start with Compose and pass `check_all.py` twice. Keep local screenshots available during the defense. A public deployment requires a host with persistent database and video storage.
