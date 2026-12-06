# VoxGuard AI

VoxGuard AI is a voice-agent safety auditing prototype for the Yubi Engineering Campus Challenge. It checks conversation transcripts against configurable policies, saves findings with evidence, and gives reviewers a dashboard to investigate and record decisions.

The project includes a **FastAPI backend** and a responsive **React dashboard** built with Vite and Tailwind CSS. The dashboard and API run from the same service. Dashboard sign-in uses a server-validated session cookie; the API key remains on the server and is never included in the browser bundle.

## Live Demo

- **App:** `[Add your Render service URL]`
- **Reviewer username:** `[Add a temporary demo username]`
- **Reviewer password:** `[Add a temporary demo password]`

This shared demo account is provided for evaluation. Use synthetic data only and do not publish your `VOXGUARD_API_KEY` here. Replace these placeholders before submitting the repository link.

> **Scale note:** The assignment describes a target of 100,000 calls per day. This project is a prototype and has not been validated at that production scale. Historical local API measurements are documented in [BENCHMARKS.md](BENCHMARKS.md) and are not a capacity guarantee for the current version.

## Features

- Audits a single conversation, a JSON batch, or a CSV upload.
- Applies configurable deterministic policies for every audit.
- Supports optional evidence-checked LLM suggestions. Suggested findings are accepted only for enabled policies and when their evidence appears literally in the transcript.
- Saves audit findings, transcript fingerprints, policy snapshots, and human review decisions in SQLite.
- Provides filters, analytics, evidence details, policy management, and reviewer actions in the React dashboard.
- Uses a signed, HTTP-only dashboard session when authentication is configured. The API supports shared-key authentication for external clients.

## One-command run with sample data

Install and start Docker Desktop with the Compose plugin, then run this single command from the repository root:

```bash
docker compose up --build
```

This builds the React frontend and starts it with the FastAPI backend. Open the dashboard at <http://localhost:8000>. The API health endpoint is <http://localhost:8000/health>, and interactive API documentation is at <http://localhost:8000/docs>.

On first startup, the backend creates the SQLite schema and seeds three synthetic example audits so the dashboard has sample data to review. Docker Compose stores the local database in a named volume. Build time depends on dependency downloads and network speed; the under-three-minute startup target has not been measured in this environment because Docker is unavailable here.

### Configure local dashboard sign-in

The Compose port is bound to localhost. For a protected local demo, copy `.env.example` to `.env` and set:

```dotenv
VOXGUARD_API_KEY=your-random-api-key
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD=choose-a-strong-password
SESSION_SECRET=your-random-secret-at-least-32-characters
SESSION_COOKIE_SECURE=false
```

Keep `.env` private and out of Git. Set `SESSION_COOKIE_SECURE=true` when serving the app over HTTPS.

## Develop the frontend and API separately

Requirements: Python 3.11–3.14, Node.js 20.19+ or 22.12+, npm, and uv.

Install dependencies:

```bash
uv sync --locked --no-install-project --extra dev --extra perf
npm --prefix frontend ci
```

Start the API in one terminal:

```bash
uv run --locked --no-sync uvicorn voxguard.api:app --app-dir src --reload
```

Start the Vite development server in another terminal:

```bash
npm --prefix frontend run dev
```

Open <http://localhost:5173>. Vite proxies frontend API requests to FastAPI at <http://localhost:8000>.

## API examples

If `VOXGUARD_API_KEY` is configured, send it in the `X-API-Key` header:

```bash
curl http://localhost:8000/health

curl -X POST http://localhost:8000/conversations \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $VOXGUARD_API_KEY" \
  -d '{"conversation_id":"demo-1","agent_id":"agent-1","transcript":"I guarantee you will earn a profit."}'
```

Available routes include `/conversations`, `/conversations/batch`, `/conversations/csv`, `/audits`, `/analytics`, `/policies`, and `/audits/{id}/review`.

## Safety score and review status

The safety score is a bounded demo heuristic, not a calibrated probability. A critical finding forces the score to 0; otherwise severity weights are subtracted from 100. An audit is **clear** when no findings are detected and **flagged** when findings exist. Saving a human review changes the status to **reviewed** while preserving the original findings.

## Configuration

Set `VOXGUARD_API_KEY`, `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and a random `SESSION_SECRET` of at least 32 characters in the server environment. Never put secret values in frontend code or commit them to Git.

Optional `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` configure an OpenAI-compatible chat-completions provider. The deterministic rules engine works without an LLM key. Common emails, phone numbers, SSNs, card-like digit strings, and key/token patterns are masked before an optional provider call. This filtering is best-effort; the local audit database retains original transcripts for evidence and must be protected under an explicit privacy and retention policy.

## Deploy on Render

The included [Render Blueprint](render.yaml) defines one Free Docker web service for both the dashboard and API. See [DEPLOY_RENDER.md](DEPLOY_RENDER.md) for setup steps and required environment variables.

Render Free services use ephemeral filesystems. SQLite audit data may be lost when the service sleeps, restarts, or redeploys. Free service instances may also sleep after inactivity. This deployment is for demos, not durable production use. See [Render's Free instance limits](https://render.com/docs/free).

## Tests and load measurements

Run the automated tests with:

```bash
uv run --locked --no-sync pytest
```

Run Locust workloads with `make perf` or `make perf-burst` while the API is running. Previous local API measurements are listed in [BENCHMARKS.md](BENCHMARKS.md); they predate the React/session migration and do not establish capacity for the current version.

