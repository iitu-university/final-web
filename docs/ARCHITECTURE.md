# Course Catalog architecture

## Request paths

```text
Browser
  │ HTML, forms, httpOnly session, /api/lessons/{id}/video
  ▼
Next.js 16 · React 19 · TypeScript
  │ Server Components, Server Actions, Route Handlers
  │ HTTP to api:8000 with Authorization when signed in
  ▼
FastAPI · Python 3.13 ── REST / Strawberry ── services.py
  ▲                         │                  │
  │ public reads only       │                  ├─ SQLAlchemy / psycopg ── PostgreSQL 18
  │ and ticketed socket     │                  ├─ lessons.py ── videos volume
Browser                     └─ events.py       └─ assistant.py ── mock or Gemini
```

The two browser labels refer to the same client. [Compose](../docker-compose.yml) starts the database, the API and then the web server behind health checks. [start.py](../api/start.py) runs migrations and seeds before starting one Uvicorn worker. Only the web and API ports are reachable on the host. A server-rendered first page can be read before client JavaScript takes over.

1. The initial catalog comes from a Server Component. Filters, sorting and pagination use public reads. The API exposes `X-Total-Count` and `X-SQL-Queries` to the exact configured frontend origin. CORS allows GET without credentials.
2. A Server Action signs in or registers a student. Registration inserts the profile and account in one transaction. The API uses Argon2id and signs a 15-minute JWT. The Next.js server places it in an httpOnly, Secure, SameSite=Lax cookie. JavaScript has no token to persist.
3. [proxy.ts](../web/proxy.ts) redirects early when the cookie is missing. [The data access layer](../web/lib/dal.ts) verifies identity with the API. The API checks the bearer token, role and ownership on each protected request. Expired sessions return to sign-in with an internal destination.
4. [REST](../api/main.py) and [GraphQL](../api/graphql_api.py) share [services.py](../api/services.py) for rules and writes. PostgreSQL constraints decide conflicting writes. Services map named constraint failures to domain errors. HTTP exposes them as RFC 9457 Problem Details with field errors on 422. GraphQL mutations expose expected domain errors through `userErrors` and access failures through GraphQL errors.
5. [My courses](../web/app/my-courses/page.tsx) reads the student's enrollments, dates, courses and progress in one GraphQL operation. Per-request DataLoaders batch the rows. The page and its total use six SQL statements for both one and five enrollments. Aggregated lesson counts and durations keep a catalog request within three statements, including identification.

## Entity relationships

```text
students (id PK) ── 0..1 ─── 0..1 users (id PK, student_id FK UNIQUE)
    │                                  │
    │ 1                                │ 1
    ├── * enrollments * ── 1 courses   └── * course_likes * ── 1 courses
    ├── * favorites   * ── 1 courses
    └── * lesson_progress * ── 1 lessons * ── 1 courses
                                                  │ 1
                                                  └── 0..1 course_embeddings

demo_seeds (name PK) records seed versions independently.
```

Repeated names denote the same table. The schema lives in [models.py](../api/models.py) and the ordered [Alembic revisions](../api/alembic/versions). Never run schema creation from a request.

| Table | Keys and data integrity |
| --- | --- |
| `students` | Identity PK, unique lowercase email, name at least two characters |
| `users` | Identity PK, unique lowercase email, password hash, checked role, optional unique student FK with SET NULL |
| `courses` | Immutable slug PK, checked title, description, positive credits and level. Indexes cover title, level and elective filters. |
| `enrollments` | Identity PK, unique course/student pair. Course FK uses RESTRICT, student FK uses CASCADE. Indexed enrollment timestamp. |
| `course_likes` | Course and user FKs form the PK. Counts come from rows. Both FKs cascade. |
| `lessons` | Identity PK, cascading course FK, positive position, duration 1–21600 seconds. Key, type and size are all present or all absent. |
| `lesson_progress` | Student and lesson FKs form the PK, with completion time. Both cascade. |
| `favorites` | Student and course FKs form the PK, with save time. Both cascade. |
| `course_embeddings` | Cascading course FK is the PK. Model, 64-character digest, nonempty real array and update time. |
| `demo_seeds` | Unique seed name stops edits and deletions from being undone on restart. |

Revisions 0001–0004 establish the catalog, level, accounts and constraints. 0005 adds individual likes, 0006 lessons and progress, 0007 legacy QuickTime support, 0008 favorites, vectors, seed markers and the analytics index, and 0009 restricts published videos to MP4 and WebM. In development a one-time seed fills missing demonstration records. Production uses a separate database and the configured first administrator.

## Permissions

A guest receives 401 on protected REST operations. A signed-in user without the required role or ownership receives 403. A missing resource returns 404. Owner means the student linked to the authenticated account. A request parameter cannot grant access.

| REST operation | Allowed caller and scope |
| --- | --- |
| `GET /health`, `GET /stats/courses` | Everyone |
| `POST /auth/register`, `POST /auth/login` | Everyone |
| `GET /me` | Signed-in user |
| `GET /courses`, `GET /courses/{id}` | Everyone |
| `POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}` | Admin |
| `POST /courses/{id}/like`, `DELETE /courses/{id}/like` | Signed-in user, own like only |
| `GET /courses/{id}/lessons` | Everyone gets published summaries. Admin also sees drafts and file metadata. |
| `POST /courses/{id}/lessons`, `PUT /lessons/{id}`, `DELETE /lessons/{id}` | Admin |
| `GET /lessons/{id}`, `GET /lessons/{id}/video` | Enrolled student or admin. Any signed-in user can access a published preview. |
| `PUT /lessons/{id}/video` | Admin |
| `PUT /lessons/{id}/progress` | Enrolled student only, including for previews |
| `GET /courses/{id}/progress` | Signed-in user, own progress, zeros without an enrollment |
| `POST /students`, `GET /enrollments` | Admin |
| `GET /students/{id}`, `GET /students/{id}/enrollments` | Owner or admin |
| `POST /enrollments`, `DELETE /enrollments/{id}` | Owner or admin |
| `GET /search`, `POST /ai/recommend`, `POST /ai/ask` | Signed-in user, shared limit of ten requests per minute per account |
| `POST /ws/ticket`, WebSocket `/ws` | Signed-in user, ticket and exact Origin required for handshake |
| **FX** `GET /favorites`, `PUT /favorites/{id}`, `DELETE /favorites/{id}` | Student only. The ID identifies a course. Identity always comes from the token. |
| **FX** `GET /courses/{id}/similar` | Everyone, 1–10 results requested, excludes the course itself |
| **FX** `GET /admin/analytics` | Admin only, aggregate results |

The extensions do not broaden access to any existing operation. The additional unlike operation lets the same account remove and later restore its single like. Likes and private favorites are independent.

| GraphQL field or operation | Access |
| --- | --- |
| `courses`, `course`, course counters, `Course.lessons` | Public summaries of published material |
| `me`, `likeCourse`, `unlikeCourse` | Signed in |
| `student`, `Student.email`, `Student.enrollmentCount`, `Student.enrollments`, `enroll` | Owner or admin |
| `Enrollment.course`, `Enrollment.student`, `Enrollment.progress` | Through an accessible enrollment. Progress checks ownership again. |
| `students`, `enrollments`, `Course.enrollments` | Admin |

GraphQL limits depth to five, aliases to ten and list limits to 1–100. Unexpected errors are masked. Introspection and the interactive IDE are disabled in production. The same mode disables Swagger, ReDoc and the OpenAPI document.

Public pages are `/`, `/about`, `/courses`, `/courses/[id]`, `/register` and `/login`. Signed-in pages include `/account`, `/my-courses`, `/assistant` and the lesson player. A locked lesson offers enrollment. Students can open `/favorites`. Admins manage `/admin/courses`, `/admin/courses/[id]/lessons` and `/admin/analytics`. The page guard is only the first check.

## Pagination

REST lists accept `page` starting at 1 and `page_size` from 1 to 100 (default 20). `X-Total-Count` counts all rows visible to the caller after filtering, including when the requested page is empty. Invalid parameters return 422. Search and similar courses retain their stricter 1–10 bounds. Their default sizes are 5 and 4 respectively. Explicit `page_size` takes precedence over `limit`. Analytics paginates `byCourse` and keeps its 30 daily totals and top-five rankings intact.

The student enrollment list accepts `course_id` so a course page can find its enrollment on any page. For playback, `around_id` selects a window around a visible lesson instead of using a page number. The player uses `X-Page-Offset` to number lessons and link across boundaries. Without `isPreview` a new lesson defaults to private.

GraphQL list fields take `page` and `limit`. Nested loaders use SQL row numbers per parent and keep each page separate in the request cache. `Student.enrollmentCount` requires the same ownership check as the list. Enrollment progress, retrieved citations and aggregate charts remain complete for the selected records.

## Decisions and alternatives

| What we chose | Why | What we rejected |
| --- | --- | --- |
| 403 for another student's profile, list or enrollment | The client can distinguish a permission failure from a missing record. The trade-off is possible disclosure that an enrollment exists. Draft lessons are explicitly hidden with 404. | Uniform 404 for ownership failures would conceal existence but make permission errors harder to diagnose. |
| A process-local, locked attempt history per normalized email | A single worker can enforce five failures in 15 minutes with a monotonic clock and return Retry-After. Unknown users still pay for a dummy hash check. | An external limiter adds a service. For multiple workers we would move limits to shared atomic storage. |
| A random 30-second single-use ticket for WebSocket | A browser can open the socket after the Next.js handler exchanges the cookie server-side. A leaked URL has limited value. | A JWT in the URL would expose a reusable credential in request logs or proxy diagnostics. |
| Publish after commit to per-client queues in one process | A rolled-back mutation cannot announce a new count. A slow reader cannot block the rest. | Sending from the transaction risks false events. Multiple workers require PostgreSQL LISTEN/NOTIFY or Redis for fan-out. |
| Store vectors as PostgreSQL `real[]` and rank with cosine similarity in Python | The small catalog is cheap to scan and uses the standard PostgreSQL image. The threshold is reproducible with the queries below. | pgvector would simplify indexed nearest-neighbor search for a much larger catalog but requires an extension. |
| Stream raw video through a same-origin Next.js Route Handler to a named volume | A player can seek with byte ranges while credentials stay on the server. The upload avoids the normal 1 MB Server Action body limit and the proxy's request buffering limit. | A Server Action upload would need higher limits and buffering. Static video URLs would bypass enrollment checks. |
| Keep progress keyed by student and lesson | Canceling enrollment stops access without erasing prior work. Re-enrollment restores it. | Progress tied to the enrollment row would disappear on cancellation. |
| Compute analytics in SQL over current records | The date index and grouping keep work in PostgreSQL. Empty days can be displayed as zeros. | An event warehouse would preserve historical cancellations but adds an extra write path. |

## Security and failure behavior

- [Login limits](../api/services.py) use an ordered dictionary guarded by a lock. Successful sign-in clears failures. Restart clears the counters and a second process would maintain separate limits. A malicious client could lock a known email or distribute attempts across addresses. At scale, add a shared limiter with an independent network-based limit.
- Next.js Server Actions compare the caller's Origin host with the forwarded host or Host. Keep trusted proxy headers consistent. The cookie-backed PUT video and POST ticket handlers explicitly reject a missing or mismatched Origin. Redirects accept only internal paths.
- The HTML proxy issues a fresh CSP nonce, disallows embedding and objects, confines media to the site and sets nosniff and the referrer policy. Production adds HSTS. React renders course data and assistant responses as text. ORM filters use bound parameters and allowlisted sort choices.
- [Problem Details](../api/problem.py) keeps internal errors out of responses. Refusal logs identify time and principal where available. Socket ticket strings and authorization values must stay out of logs, including at any future reverse proxy. The assistant records timing, model and token count.
- Dependency checks use `pip-audit -r api/requirements.txt` and `npm audit --omit=dev --prefix web`. No vulnerability exception was needed in the local review.

## Video and progress

[The Next.js handler](../web/app/api/lessons/%5Bid%5D/video/route.ts) passes a stream and selected headers. It is outside the HTML proxy matcher. The API counts bytes even without a Content-Length, checks the MP4 or WebM signature, writes a temporary file under a server-generated UUID and locks the course and lesson before replacement. A failed upload removes its temporary file. After commit the previous file can be deleted. The default limit is 50 MiB. Migration 0009 moves old QuickTime file references into private archive columns and returns the affected lessons to draft status. The original files and progress survive the migration. Replacing a draft video or deleting the lesson or course removes its archived file after commit.

[The video endpoint](../api/lessons.py) checks lesson access before opening the file. It returns 200 for the whole video, 206 for a single bounded, open-ended or suffix range and 416 with `Content-Range: bytes */size` for an invalid range. A missing file produces 404. The response includes a private cache policy and nosniff. The API never publishes a storage path.

Published lessons are sorted by position and ID. A student may mark or unmark a lesson repeatedly. The database pair prevents duplicates. The first incomplete lesson is the next destination. Drafts are absent from counts, duration and progress. The local volume survives container replacement. Two API hosts need shared storage or a single media service, otherwise an upload on one host may return 404 on the other.

## Real-time delivery

[CourseCounters](../web/components/CourseCounters.tsx) requests a new ticket from `/api/ws/ticket` and opens a socket. [The API](../api/realtime.py) validates Origin, consumes the ticket, limits each user to five sockets and accepts only a text ping of at most 1 KiB. A sixth socket closes with 4429 and an invalid message with 1008. A disconnect removes the client. Queues are bounded to 64 messages and a send times out after two seconds.

After a successful write, [events.py](../api/events.py) broadcasts `course.liked`, `enrollment.created`, `enrollment.deleted`, `course.updated` or `course.deleted` with a course ID and any relevant count. No student data travels in the event. The client reconnects after 1, 2, 4, 8, 16 and then 30 seconds and rereads the REST snapshot. A second worker would miss events and tickets issued elsewhere. A shared ticket store with atomic consumption and expiry, a shared connection limit and a broadcast channel are required before scaling.

## Search, recommendations and answers

[The indexer](../api/reindex.py) compares the SHA-256 digest of the title, description and level, the model name and the vector dimension. It computes only stale or missing rows. Course writes commit before indexing. A Gemini outage cannot roll back a course edit. Reindexing repairs stale entries and ignores unchanged rows. Similar courses reuse stored vectors without calling Gemini.

In mock mode, [embeddings.py](../api/embeddings.py) uses a signed hashed bag of words, stop words and a small explicit alias list. A token-overlap check after normalization excludes pure hash collisions. This is a reproducible offline approximation. Live mode uses Gemini for embeddings. The database keeps one active vector per course. Switching from mock to live requires running [reindex.py](../api/reindex.py) before live search. Mock mode reindexes on startup.

[The Gemini client](../api/ai_client.py) uses the [Google Gen AI SDK](https://ai.google.dev/gemini-api/docs/libraries). It calls `generateContent` for structured recommendations and answers and `batchEmbedContents` for embeddings. Only the API reads `GEMINI_API_KEY`. Authentication and model configuration are checked on the first live request, so the catalog can start without a key.

For [Gemini Embedding 2](https://ai.google.dev/gemini-api/docs/embeddings), documents include the title, description and level. Search and question answering use distinct task prefixes. The client requests `EMBEDDING_DIMENSIONS` values, validates the result and normalizes it to unit length. An unexpected dimension, a zero vector or a non-finite value results in 503.

### Offline calibration (mock)

| Query on the 12-course seed, 768 dimensions | Top result | Cosine score |
| --- | --- | ---: |
| `containerization` | Docker and Compose | 0.235702 |
| `versioning` | Teamwork with Git | 0.288675 |
| `optimization` | Operations Research | 0.226455 |
| `scripting` | Practical Python | 0.242536 |
| `qzxzzyy` | No match | — |

With `SEARCH_MIN_SCORE=0.15`, all four relevant results survive with room for extra words in a query. The unrelated term is excluded. This small calibration applies to the seeded mock index. Recheck it after changing the corpus, model or dimension.

### Live Gemini calibration (AI-06 and AI-07)

The local live stack uses `SEARCH_MIN_SCORE=0.64` for both routes. This was measured on 18 December 2026 with `gemini-embedding-2`, 768 dimensions and 12 current course vectors. The chat model was `gemini-3.1-flash-lite`. All 12 content hashes, model names and dimensions matched. The two routes use different embedding tasks, so each has its own five calibration examples.

For each query, embed the text with the indicated task and compute cosine similarity against every current course **before** filtering. In [embeddings.py](../api/embeddings.py), use `embed(text, kind="search")` or `embed(text, kind="question")` and call `ranked_courses(db, vector)` without a query to inspect all scores. The endpoints keep scores at or above the threshold, then round to six decimal places for display. For unrelated inputs the tables show the highest rejected score.

| AI-06 · Search | Expected first result | Top score |
| --- | --- | ---: |
| `containerization` | Docker and Compose | 0.726092 |
| `versioning` | Teamwork with Git | 0.644226 |
| `optimization` | Operations Research | 0.693395 |
| `violin tuning` | No result | 0.540691 |
| `Japanese traditional cooking` | No result | 0.553294 |

| AI-07 · Question | Expected source | Top score |
| --- | --- | ---: |
| Which course covers PostgreSQL indexes? | Advanced Database Theory | 0.787502 |
| Which course teaches Docker and persistent database volumes? | Docker and Compose | 0.803846 |
| Where can I learn how to resolve merge conflicts? | Teamwork with Git | 0.697947 |
| How do I tune a violin? | No source | 0.510300 |
| Which course teaches Japanese traditional cooking? | No source | 0.590703 |

**Selection rule.** Choose the highest cutoff in steps of 0.01 that keeps all six expected courses first and rejects all four unrelated inputs. The feasible interval on these examples was above 0.590703 and at most 0.644226 (rounded). At 0.64, all ten decisions matched the table. At 0.65, `versioning` lost its match. At the previous 0.80, only the Docker question retained its expected course. This tests the first result and rejection of unrelated queries. Lower-ranked results can still be less relevant. Repeat the measurements when changing the corpus, model, dimensions or task prefixes.

**HTTP verification.** Authenticated requests to the running Gemini stack confirmed the following.

- `GET /search` returned `courseId`, `title` and `score` in descending score order. The additional query `scripting` found Practical Python (0.646150), and `pottery glazing` returned an empty list. For `web development`, six matches survived. Limits 1, 5 (default) and 10 returned 1, 5 and 6 results respectively. The API logged nine embedding calls and zero chat calls for the first nine searches.
- `POST /ai/ask` returned an answer and linked course data in `sources` with the same three fields. The three positive questions above cited their expected courses. An additional question about session cookies and access tokens cited Web Security Essentials (0.802104). Both unrelated questions and `How do I bake sourdough bread?` returned exactly `There are no suitable courses in the catalog` and `sources: []`. Together these three questions made three embedding calls and zero chat calls.
- A broad question about web development initially produced an unsupported claim about the entire catalog. The [advisor instruction](../api/prompts/advisor.md) now limits claims to named courses in the retrieved selection. The repeat response described three specific courses. Asking for the Monday schedule and price of Docker and Compose returned the fixed no-answer response with no sources.

**Retrieval and citation checks.** For `Which courses cover web development?`, six courses scored at least 0.64. A separate test used that live vector and intercepted the generation request. The context contained only the first four courses (scores 0.736166, 0.715404, 0.699098 and 0.693713). A simulated reply cited the first course, the fifth course, a below-threshold course and an invented ID. Only the first survived. When all citations were invalid, the API returned the fixed no-answer response and no sources.

**Boundary checks.** The live API returned HTTP 422 for query lengths 1 and 201, limits 0 and 11, and question lengths 2 and 501. An isolated mock stack also accepted query lengths 2 and 200 and question lengths 3 and 500, rejected the adjacent invalid lengths, and passed all 367 acceptance checks. For offline checks restore both `AI_MODE=mock` and `SEARCH_MIN_SCORE=0.15` from `.env.example`. After switching back to Gemini, restore 0.64 and run `docker compose exec -T api python reindex.py` to replace the mock vectors.

### Generation and validation

[The assistant](../api/assistant.py) calls Gemini in live mode with an 18-second timeout, automatic retries disabled and a 900-token output limit. The [system instruction](../api/prompts/advisor.md) is separate from user text. A successful recommendation contains one to five unique eligible courses. An empty catalog or enrollment in every course returns 422 `no-eligible-courses` before generation. An invalid generated payload gets one more attempt before 502. Gemini errors return 503. Questions use up to four matching records and citations are intersected with retrieved IDs. With no results the server returns a fixed message and skips generation. Search never calls the chat model.

Gemini receives a JSON schema with the eligible course IDs. If the user provides no learning interests, the advisor suggests one starting course. For an invalid recommendation, the retry requests just one result. The server checks the IDs, uniqueness and field limits independently. It rejects six-word sequences copied from the system instruction in a reason or answer, except for the public no-match phrase. This check catches direct quotations but cannot detect every paraphrase. Validation logs include the task, attempt and error category without the input or generated text.

## Libraries and boundaries

Strawberry DataLoader batches related objects per request. The `websockets` package provides the Uvicorn transport and the test client. AnyIO handles file I/O without blocking the event loop. The web app uses local shadcn-style components, Tailwind, class-variance-authority, clsx and tailwind-merge for consistent variants. Native video controls and SVG charts keep the browser bundle small.

There is no email verification, password recovery, second factor, refresh token or immediate JWT revocation. Users sign in again after expiry. The design assumes one API process and local video storage. It does not transcode clips, provide adaptive streaming, use a CDN or accept other file uploads. Payments, mail delivery, translated interfaces and native mobile clients are out of scope. A public HTTPS deployment remains pending.
