# AI use

## Development

An AI assistant helped interpret the specification, review the existing application and implement changes in Python and TypeScript. This included migrations, forms, pagination, video handling, WebSocket updates, the catalog assistant, SQL analytics and acceptance tests. It also helped troubleshoot errors and draft course descriptions, documentation and the demo script. The team supplied the names and allocation used to prepare the responsibility matrix.

The test clip was generated with FFmpeg. The [screenshots](DEMO.md#offline-fallback) were captured from the local application with a browser. They show demonstration data.

## Runtime

The default assistant uses local deterministic code. In live mode the API calls Gemini through the Google Gen AI SDK. Gemini receives public course text for indexing and the queries used to search it. The system instruction is in [advisor.md](../api/prompts/advisor.md). Recommendations and catalog answers use public course fields and the user's submitted text. It does not add account details or credentials to the model input. Users should avoid putting personal information in questions.

## Verification and limits

The local checks include Docker builds, an Alembic comparison, Python and TypeScript checks, repeatable HTTP and WebSocket tests, browser interactions at two widths, Lighthouse accessibility checks and dependency audits. The acceptance suite uses mock mode. A live configuration without credentials exercises the unavailable-service response. [Gemini tests](../api/tests/test_gemini.py) use the real SDK with simulated HTTP responses. They verify request routing, the selected key, embedding sizes, citations and error handling without sending requests to Google. A separate live Gemini check returned valid recommendations for four prompt injection attempts and a Docker query. The PostgreSQL index question cited Advanced Database Theory at the calibrated live threshold of 0.64. A public deployment remains unverified.

Before presenting, each member should trace their changes, run the checks and be ready to modify the code. AI assistance and test results cannot establish authorship, peer approval or the history of a stage.
