# Course Catalog

[![CI](https://github.com/iitu-university/final-web/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/iitu-university/final-web/actions/workflows/ci.yml)

Students can compare courses, save favorites, enroll, watch lessons and track their progress. The catalog assistant searches course descriptions, suggests courses and answers questions with links to its sources. Administrators manage courses and videos and can see enrollment and completion statistics.

## Start locally

Install Docker with Compose v2 and start the Docker engine. On macOS you can use OrbStack. Run these three commands from the directory where you keep projects. For an extracted archive, open its root and start with the second line. Keep your existing `.env` if you already have one.

```sh
git clone https://github.com/iitu-university/final-web.git && cd final-web
cp .env.example .env
docker compose up --build --wait
```

| Local address | Purpose |
| --- | --- |
| [localhost:3000](http://localhost:3000) | Web application |
| [Course catalog](http://localhost:3000/courses) | Start the demonstration here |
| [localhost:8000/docs](http://localhost:8000/docs) | REST and OpenAPI |
| [localhost:8000/graphql](http://localhost:8000/graphql) | GraphiQL in development |
| [localhost:8000/health](http://localhost:8000/health) | API and database readiness |

Compose starts PostgreSQL 18, applies Alembic migrations, loads the demo once, indexes courses in mock mode and starts the API and web app. Local bootstrap generates a database password and a signing key in the private Compose volume. Use `docker compose ps` to check all three services. `docker compose down` preserves the data for the next `docker compose up --wait`. Adding `-v` deletes the database, credentials and uploaded videos.

## Local demo accounts

| E-mail | Password | Starting state on a fresh database |
| --- | --- | --- |
| `artem@example.test` | `artem` | Advanced Web Technology, one of three lessons completed |
| `ilya@example.test` | `ilya` | Full Stack Development, no completed lessons |
| `yaroslav@example.test` | `yaroslav` | Empty library |
| `dilshat@example.test` | `dilshat` | Empty library |
| `admin@example.test` | `admin` | [Manage courses](http://localhost:3000/admin/courses) and [Analytics](http://localhost:3000/admin/analytics) |

Registration requires 15–128 characters for the password. Short passwords belong only to the local demo accounts. The seed contains 12 courses, 8 student profiles and 9 video lessons in three courses. The short test clip in [api/seed/sample.mp4](api/seed/sample.mp4) is also useful for demonstrating an upload. The first lesson in each of the three courses is available as a preview after sign-in.

In **Manage courses**, choose **Lessons**, save a draft and upload an MP4 or WebM file. The default limit is 50 MiB. Older lessons with QuickTime videos become drafts during upgrade. Upload an MP4 or WebM to publish them again. The migration preserves the original files and progress. Playback depends on the browser's codecs.

## Verify the stack

Use Python 3.13 from the project root with the development stack running in mock mode.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install httpx==0.29.0 websockets==15.0.1
python check_all.py
docker compose exec -T api python start.py alembic check
docker compose exec -T api python -m unittest discover -s tests
```

The test runner defaults to `API_URL=http://localhost:8000`, `WEB_URL=http://localhost:3000` and `MAX_VIDEO_MB=50`. If a shell variable overrides these defaults, use the addresses reachable from the host and the same file limit as the API. In particular, `http://api:8000` is for containers only. The script uses unique test accounts, cleans up test courses and videos and leaves the demo accounts intact. Successful runs print `N of N as expected` and exit with code 0.

For Pylance, select `.venv/bin/python` in VS Code and install the API packages into the same environment. The following checks also need Node.js 22.

```sh
python -m pip install -r api/requirements.txt ruff==0.17.6
ruff check api check_all.py
npm ci --prefix web
npm run lint --prefix web
npm run build --prefix web
```

## Pagination

REST lists use `page` and `page_size` with `X-Total-Count`. Try [the second page of courses](http://localhost:8000/courses?page=2&page_size=5). GraphQL lists use `page` and `limit`. The [architecture notes](docs/ARCHITECTURE.md#pagination) describe the smaller search limits and how the player finds neighboring lessons.

## Assistant

Sign in and open [Assistant](http://localhost:3000/assistant). The default `AI_MODE=mock` and `SEARCH_MIN_SCORE=0.15` run locally without a key. Use these settings for the offline demo and `check_all.py`.

For live requests, create a [Gemini API key](https://aistudio.google.com/apikey). Edit the existing entries in the root `.env` and put the key in `GEMINI_API_KEY`. Keep it out of Git and the browser. Only the API container needs it.

```dotenv
AI_MODE=live
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_EMBEDDING_MODEL=gemini-embedding-2
EMBEDDING_DIMENSIONS=768
SEARCH_MIN_SCORE=0.64
```

Live mode uses the Google Gen AI SDK. With a missing key, assistant requests return 503 and the rest of the catalog remains available.

After editing `.env`, apply the changes with Compose. A plain container restart keeps the previous environment.

```sh
docker compose up -d --build --wait api
```

**For live mode**, run the indexer after switching from mock to live, changing the embedding model or changing `EMBEDDING_DIMENSIONS`. It sends public course text to Gemini, skips current vectors and replaces stale ones. This consumes API quota and can incur charges. Check [Gemini quotas](https://aistudio.google.com/rate-limit) before a demo. If the quota runs out, retry the same command when available.

```sh
docker compose exec -T api python reindex.py
```

Search, catalog answers and similar courses use only matching vectors. Test search with `containerization` and ask `Which course covers PostgreSQL indexes?`. The [Gemini calibration](docs/ARCHITECTURE.md#live-gemini-calibration-ai-06-and-ai-07) describes how the threshold was chosen for the demo catalog.

To return to offline operation, set `AI_MODE=mock` and `SEARCH_MIN_SCORE=0.15`, then apply the Compose command again. Startup rebuilds the local index automatically. The Gemini unit tests run with simulated HTTP responses and use no external quota.

## Deployment

A public HTTPS address has not been assigned. Use the local addresses above for assessment until hosting is arranged.

For production, use fresh persistent volumes, `ENV=production`, `LOCAL_BOOTSTRAP=false` and `GRAPHQL_INTROSPECTION=false`. Supply `DATABASE_URL`, the matching `POSTGRES_PASSWORD`, a random `SECRET_KEY` of at least 32 characters, `ADMIN_EMAIL` and `ADMIN_PASSWORD` through the server's secret configuration. Use a new admin password of 15–128 characters. Production disables demo accounts and interactive API documentation.

Set `FRONTEND_ORIGIN` to the exact HTTPS origin. Set `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_WS_URL` to the public HTTPS and WSS endpoints before building the web image. Keep `API_URL` internal. The Compose web and API ports bind to loopback for a host reverse proxy. Forward WebSocket upgrades and Range requests, preserve the host, allow uploads up to the configured limit and persist both database and video storage. PostgreSQL has no published port. Never commit a populated environment file.

## Submission materials

- [Seven-minute demonstration and fallback screenshots](docs/DEMO.md)
- [Architecture, database, permissions and design decisions](docs/ARCHITECTURE.md)
- [Proposal and weekly plan](docs/PROPOSAL.md)
- [Team responsibilities](docs/TEAM.md)
- [AI use and verification](docs/AI_USE.md)
