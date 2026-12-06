# VoxGuard AI

Voice-agent policy auditing and invariant verification for Yubi Engineering Campus Challenge Problem 4. VoxGuard combines a FastAPI audit API with a custom React dashboard built with Vite and Tailwind CSS. The browser never receives the server API key; it signs in through a server-validated, HTTP-only session cookie.

## Run with Docker

Requirements: Docker Engine with Docker Compose. From this directory:

```bash
docker compose up --build
```

Open the dashboard at <http://localhost:8000> and API docs at <http://localhost:8000/docs>. The API initializes the SQLite database and seeds three synthetic examples on an empty database. Compose persists local data in a named volume. Copy `.env.example` to `.env` and set an API key, dashboard credentials, and a 32-character-or-longer session secret before exposing the service publicly.

## Local development

Requirements: Python 3.11–3.14, Node.js 20.19+ or 22.12+, npm, and uv.

```bash
uv sync --locked --no-install-project --extra dev --extra perf
npm --prefix frontend ci
```

In PowerShell, configure local auth and start the API:

```powershell
$env:VOXGUARD_API_KEY = "your-local-api-key"
$env:DASHBOARD_USERNAME = "admin"
$env:DASHBOARD_PASSWORD = "choose-a-local-password"
$env:SESSION_SECRET = "use-a-random-secret-at-least-32-characters"
$env:SESSION_COOKIE_SECURE = "false"
uv run --locked --no-sync uvicorn voxguard.api:app --app-dir src --reload
```

In another terminal:

```bash
npm --prefix frontend run dev
```

Open <http://localhost:5173>. Vite proxies API requests to the local FastAPI server. Generate real secrets rather than reusing the example values.

## Deploy to Render

`render.yaml` defines one **Free** Docker web service for both the API and React dashboard. See [DEPLOY_RENDER.md](DEPLOY_RENDER.md) for deployment steps and required environment variables. Free Render storage is ephemeral, so SQLite data can be lost when the service sleeps, restarts, or redeploys.

## Configuration and authentication

Set `VOXGUARD_API_KEY`, `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and `SESSION_SECRET` in the server environment. The API key protects API routes; dashboard users authenticate with the configured username and password. FastAPI issues a signed, HTTP-only, SameSite=Strict cookie, and keeps the API key server-side. Set `SESSION_COOKIE_SECURE=true` for HTTPS deployments and `false` for local HTTP development. Never place these secrets in frontend files or commit them to Git.

Optional `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` enable an OpenAI-compatible chat-completions endpoint. With no provider key, deterministic policy checks still work. No transcript or provider response is logged by the app. Set `VOXGUARD_DB_PATH`, `MAX_TRANSCRIPT_CHARS`, `MAX_CSV_BYTES`, `MAX_CSV_ROWS`, or `LLM_TIMEOUT_SECONDS` as needed.

## Architecture and safety decisions

- Deterministic regex policies run on every transcript. The optional LLM only proposes candidates; strict JSON parsing, enabled policy ID validation, confidence threshold, and literal evidence verification reject unsupported claims. Provider errors abstain and do not block a deterministic audit.
- Safety score is a transparent demo heuristic (100 less severity weights), not a calibrated risk probability.
- SQLite WAL and a unique conversation ID provide durable idempotency for a single-node demo. Audit rows include transcript SHA-256 and the policy configuration snapshot used at evaluation time.
- Review decisions are upserted so one audit has one current review. Reviews do not rewrite the original findings.
- Transcript text sent to an optional provider has common emails, phone numbers, SSNs, card-like digit strings, and key/token patterns masked first. This is best-effort PII filtering, not a guarantee; SQLite retains the original transcript to preserve evidence and should be protected under an explicit privacy policy. Production requires managed identity, rate limits, audit access controls, encryption/key management, privacy retention policy, queue-backed processing, and PostgreSQL or equivalent.

## API quick start

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/conversations -H "Content-Type: application/json" -H "X-API-Key: $VOXGUARD_API_KEY" \
  -d '{"conversation_id":"demo-1","agent_id":"agent-1","transcript":"I guarantee a profit."}'
curl -H "X-API-Key: $VOXGUARD_API_KEY" -F "file=@data/sample_conversations.csv" http://localhost:8000/conversations/csv
```

Endpoints include `/conversations`, `/conversations/batch`, `/conversations/csv`, `/audits`, `/analytics`, `/policies`, and `/audits/{id}/review`.

## Tests and load testing

```bash
uv run --locked --no-sync pytest
make perf
make perf-burst
```

Locust outputs per-request latency percentiles, request throughput, and failures as CSV. Prior API benchmarks are documented in [BENCHMARKS.md](BENCHMARKS.md); they predate the React migration and are not a capacity certification for this version.

## Submission

Update the candidate, institution/roll, repository URL, and commit fields in `SUBMISSION.md` from your actual details. Freeze the repo at the submission deadline and record the exact SHA. Do not claim unmeasured benchmarks or a production 100,000-call capacity guarantee.
