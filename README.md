# Course Catalog

[![CI](https://github.com/iitu-university/final-web/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/iitu-university/final-web/actions/workflows/ci.yml)

Web application for browsing courses, watching video lessons, and tracking learning progress. Built with Next.js 16, FastAPI, Strawberry GraphQL, PostgreSQL 18, and WebSockets, with an AI assistant for semantic search, recommendations, and catalog Q&A.

## Public deployment

- **Web:** https://final-web-gray.vercel.app (Vercel)
- **API:** https://final-web-production.up.railway.app (Railway; `/docs` returns `404` in production)

Runs with `ENV=production`, `GRAPHQL_INTROSPECTION=false`, private PostgreSQL, and a persistent `/data/videos` volume. Demo accounts below are disabled in production.

## Local setup

Requires Docker with Compose v2.

```sh
git clone https://github.com/iitu-university/final-web.git && cd final-web
cp .env.example .env
docker compose up --build --wait
```

Migrations, seed data, and mock embeddings run automatically on startup. Use `docker compose down` to keep data, or `docker compose down -v` to reset the database and uploaded videos.

- Web app: http://localhost:3000
- OpenAPI docs: http://localhost:8000/docs
- GraphQL (dev): http://localhost:8000/graphql
- Health check: http://localhost:8000/health

## Demo accounts (local only)

| Email | Password | Role / initial state |
| --- | --- | --- |
| `artem@example.test` | `artem` | Student — enrolled in *Advanced Web Technology* (1/3 lessons done) |
| `ilya@example.test` | `ilya` | Student — enrolled in *Full Stack Development* (0/3 lessons done) |
| `yaroslav@example.test` | `yaroslav` | Student — no enrollments |
| `dilshat@example.test` | `dilshat` | Student — no enrollments |
| `admin@example.test` | `admin` | Admin — `/admin/courses`, `/admin/analytics` |

New registrations require passwords of 15–128 characters. A short sample clip for testing uploads is in [api/seed/sample.mp4](api/seed/sample.mp4).

## Verification

With the local stack running in default `AI_MODE=mock` (Python 3.13):

```sh
python3.13 -m venv .venv && source .venv/bin/activate
pip install httpx==0.29.0 websockets==15.0.1
python check_all.py
```

Additional checks:

```sh
docker compose exec -T api python start.py alembic check
docker compose exec -T api python -m unittest discover -s tests
ruff check api check_all.py
npm run lint --prefix web && npm run build --prefix web
```

## Live AI mode (optional)

By default, the assistant runs offline (`AI_MODE=mock`, `SEARCH_MIN_SCORE=0.15`). To use Gemini instead, set in `.env`:

```dotenv
AI_MODE=live
GEMINI_API_KEY=<your-key>
SEARCH_MIN_SCORE=0.64
```

Then recreate the API container and rebuild embeddings:

```sh
docker compose up -d --build --wait api
docker compose exec -T api python reindex.py
```

## Docs

- [Architecture, schema and permissions](docs/ARCHITECTURE.md)
- [Demo script](docs/DEMO.md)
- [Project proposal](docs/PROPOSAL.md)
- [Team roles](docs/TEAM.md)
- [AI usage notes](docs/AI_USE.md)
