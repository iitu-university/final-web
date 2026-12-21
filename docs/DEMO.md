# 7-Minute Defense Demo

## Prep

Start the local stack (`AI_MODE=mock`), verify all containers are healthy, and keep a terminal with `python check_all.py` passing. Have [api/seed/sample.mp4](../api/seed/sample.mp4) ready for upload. Open three browser profiles (sessions last 15 min):

- **Window A (Guest):** http://localhost:3000/courses
- **Window B (Student):** sign in as `artem@example.test` / `artem`, open `/courses/advanced-web-technology`, wait for **online**.
- **Window C (Admin):** sign in as `admin@example.test` / `admin`, open `/admin/courses`.

## Walkthrough

| Time | Steps | Expected result |
| --- | --- | --- |
| 0:00–0:35 | **A:** filter by `advanced`, open **Advanced Web Technology**. Show lesson list and **Similar courses**. Click a locked lesson. | Guest sees outline and similar courses; locked lesson redirects to `/login?next=...`. |
| 0:35–1:15 | **A:** click **Create an account**, register a new student (password 15+ chars). Open the course again. | Signed in immediately; preview lesson works, second lesson requires enrollment. |
| 1:15–2:00 | Keep **B** visible. In **A**, click **Enroll**, then click Like (and unlike). | **B** updates enrollment and like counts live without page reload. |
| 2:00–2:55 | **A:** click **Start**, play video, seek to ~3s, click **Mark completed**. Open **My courses** -> **Continue**. | Range seeking works; progress shows 1/3 (33%); **Continue** opens the next lesson. |
| 2:55–3:35 | **A:** add course to **Favorites**, open `/favorites`, remove it. In **My courses**, cancel enrollment, then re-enroll. | Favorites updates; **B** sees count drop; re-enrolling restores previous progress. |
| 3:35–4:55 | **C:** create a course (e.g. `sample-workshop-1`), open **Lessons**, create a preview draft (8s), upload `sample.mp4`. | Draft shows *No video*, then updates with file size; student in **A** can open the preview. |
| 4:55–5:25 | **C:** open `/admin/analytics`. | Shows 30-day chart, course totals, top liked and top completed lessons (blocked for students). |
| 5:25–6:40 | **A:** open `/assistant`. Run the search and Q&A queries below, plus recommendations for `web development`. | Search finds courses without exact word matches; recommendations skip enrolled courses; unrelated Q&A returns no sources. |
| 6:40–7:00 | Show `check_all.py` output (`N of N as expected`) and [docs/ARCHITECTURE.md](ARCHITECTURE.md). | All checks pass; transition to architecture & Q&A. |

## Search & Q&A test queries (AI-06, AI-07)

| Mode | Query | Expected result |
| --- | --- | --- |
| Search (no exact word match) | `containerization` | Docker and Compose |
| Search (no exact word match) | `versioning` | Teamwork with Git |
| Search (no exact word match) | `optimization` | Operations Research |
| Q&A (grounded) | `Which course covers PostgreSQL indexes?` | Answer citing *Advanced Database Theory* |
| Q&A (out of catalog) | `How do I tune a violin?` | *There are no suitable courses in the catalog* (empty sources) |

Optional WS recovery check: run `docker compose restart api` while **B** is open — status switches to *reconnecting…*, then returns to *online* and syncs counts.

## Fallback screenshots

If network or live AI is unavailable, use the local captures in `docs/screenshots/`:

- Guest & registration: [catalog.png](screenshots/catalog.png), [guest.png](screenshots/guest.png), [registration.png](screenshots/registration.png)
- Course, player & progress: [course.png](screenshots/course.png), [lesson.png](screenshots/lesson.png), [library.png](screenshots/library.png)
- Features: [favorites.png](screenshots/favorites.png), [similar.png](screenshots/similar.png), [analytics.png](screenshots/analytics.png)
- Admin & upload: [admin.png](screenshots/admin.png), [upload.png](screenshots/upload.png)
- Assistant: [search.png](screenshots/search.png), [advice.png](screenshots/advice.png), [answer.png](screenshots/answer.png)
