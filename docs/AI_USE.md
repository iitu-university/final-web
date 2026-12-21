# AI Usage

## During development

We used AI coding assistants to help with:
- reviewing the specification and checking edge cases (HTTP Range, RFC 9457 error formatting, CSP headers, SQLAlchemy constraints);
- writing boilerplate for Alembic migrations, Pydantic schemas, Next.js forms, and test cases in `check_all.py`;
- debugging Docker Compose networking, Railway/Vercel deployment settings, and TypeScript/ruff lint issues;
- drafting seed course descriptions and documentation.

All generated code was reviewed, tested with `check_all.py`, `alembic check`, `ruff`, `eslint`, and `next build`, and adjusted by the team.

## At runtime

- **Default (`AI_MODE=mock`):** fully offline deterministic embeddings (hashed bag-of-words) and mock responses — no external API calls.
- **Live (`AI_MODE=live`):** calls Google Gemini (`google-genai` SDK) for `gemini-embedding-2` vectors and `gemini-3.1-flash-lite` structured JSON responses using the system prompt in [api/prompts/advisor.md](../api/prompts/advisor.md).
- Only public course fields (`id`, `title`, `description`, `level`, `credits`) and the user's query are sent to the model — no emails, tokens, or account data.
