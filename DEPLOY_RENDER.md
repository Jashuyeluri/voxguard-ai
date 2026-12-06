# Deploy VoxGuard on Render Free

The project now runs its FastAPI API and React dashboard from one Docker web service. `render.yaml` declares one Free service and generates server-side API/session secrets. No separate Streamlit or dashboard service is needed.

## Create the service

1. Push the updated repository to GitHub.
2. In Render, choose **New → Blueprint** and connect `Jashuyeluri/voxguard-ai`.
3. Confirm the Blueprint creates one web service named `voxguard-app` with plan **Free**. The Dockerfile builds the React app and starts FastAPI.
4. Enter values for `DASHBOARD_USERNAME` and `DASHBOARD_PASSWORD` when prompted. Leave the optional `LLM_API_KEY` blank for deterministic rules only.
5. Create the Blueprint and wait for the build/deploy to complete.
6. Open the service URL and sign in. `/health` checks API health and `/docs` contains the API documentation.
7. If you want LLM suggestions, add `LLM_API_KEY` later in the service's Environment settings. Otherwise the deterministic rules engine works without it.

## If you already created the API service manually

Push the updated repository and let the existing service redeploy, or use **Manual Deploy → Deploy latest commit**. In its **Environment** settings, keep `VOXGUARD_API_KEY` and add:

- `DASHBOARD_USERNAME` — your chosen sign-in name
- `DASHBOARD_PASSWORD` — a strong password
- `SESSION_SECRET` — a random secret at least 32 characters long
- `SESSION_COOKIE_SECURE` — `true`

Save changes and redeploy. The same service URL will serve both the dashboard at `/` and API at `/docs`. Do not add the API key to frontend environment variables or source files.

## Free-tier storage note

This Free configuration has no persistent disk. Render's Free service filesystem is ephemeral, so SQLite audit data can be lost when the service sleeps, restarts, or redeploys. Free web services may sleep after 15 minutes idle and take about a minute to wake. The SQLite database is suitable here for a demo, not durable long-term storage. [Render Free instance limits](https://render.com/docs/free)
