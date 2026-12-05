# VoxGuard AI

Voice-agent policy auditing demo for Yubi Engineering Campus Challenge Problem 4.

## Run the full application

Requirements: Docker Engine with Docker Compose plugin. From this folder:

```bash
docker compose up --build
```

On Windows, run `run.bat`. Open the dashboard at http://localhost:8501 and API docs at http://localhost:8000/docs. The backend initializes the database, seeds three synthetic examples on an empty database, and is health-checked before the dashboard starts. The first build requires internet access and may take longer than three minutes on a slow connection.

For local development, install Python 3.11–3.14 and uv, then run:

```bash
uv sync --locked --no-install-project --extra dev --extra perf
uv run --locked --no-sync uvicorn voxguard.api:app --app-dir src --reload
```

In another terminal, run `uv run --locked --no-sync streamlit run dashboard.py`.

## Deploy to Render

See [DEPLOY_RENDER.md](DEPLOY_RENDER.md) for the Render Blueprint setup, dashboard credentials, and current paid-service requirements. Set both `DASHBOARD_USERNAME` and `DASHBOARD_PASSWORD` to enable the dashboard sign-in screen.

## Configuration

Copy `.env.example` to `.env` and set a strong random `VOXGUARD_API_KEY` before exposing the app beyond a trusted local demo. When set, it protects API requests and all policy edits and reviews. Without the key, the demo runs unauthenticated for ease of local evaluation; Compose binds its ports to localhost only. Optional `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` enable an OpenAI-compatible chat-completions endpoint. No transcript or provider response is logged by the app. Set `VOXGUARD_DB_PATH`, `MAX_TRANSCRIPT_CHARS`, `MAX_CSV_BYTES`, `MAX_CSV_ROWS`, or `LLM_TIMEOUT_SECONDS` as needed.

## Architecture and safety decisions

- Deterministic regex policies run on every transcript. The optional LLM only proposes candidates; strict JSON parsing, enabled policy ID validation, confidence threshold, and literal evidence verification reject unsupported claims. Provider errors abstain and do not block a deterministic audit.
- Safety score is a transparent demo heuristic (100 less severity weights), not a calibrated risk probability.
- SQLite WAL and a unique conversation ID provide durable idempotency for a single-node demo. Audit rows include transcript SHA-256 and the policy configuration snapshot used at evaluation time.
- Review decisions are upserted so one audit has one current review. Reviews do not rewrite the original findings.
- Transcript text sent to an optional provider has common emails, phone numbers, SSNs, card-like digit strings, and key/token patterns masked first. This is best-effort PII filtering, not a guarantee; the local SQLite audit store retains the original transcript to preserve evidence and should be protected and retained under an explicit privacy policy. The API key is shared-secret authentication, not user identity or fine-grained RBAC. Production requires managed identity, rate limits, audit access controls, encryption/key management, privacy retention policy, queue-backed processing, and PostgreSQL or equivalent.

## API quick start

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/conversations -H "Content-Type: application/json" \
  -d '{"conversation_id":"demo-1","agent_id":"agent-1","transcript":"I guarantee a profit."}'
curl -F "file=@data/sample_conversations.csv" http://localhost:8000/conversations/csv
```

Send `X-API-Key: $VOXGUARD_API_KEY` when a key is configured. Endpoints include `/conversations`, `/conversations/batch`, `/conversations/csv`, `/audits`, `/analytics`, `/policies`, and `/audits/{id}/review`.

## Tests and load testing

```bash
uv run --locked --no-sync pytest
make perf
make perf-burst
```

Locust outputs per-request latency percentiles, request throughput, and failures as CSV. Use a fresh database and a documented host; do not present local demo numbers as production capacity. No Locust result is included until actually measured.

## Submission

Update the candidate, institution/roll, repository URL, and commit fields in `SUBMISSION.md` from your actual details. Freeze the repo at the submission deadline and record the exact SHA. Do not claim unmeasured benchmarks or a production 100,000-call capacity guarantee.
