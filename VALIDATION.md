# Validation record

## Current UI migration

- `npm install` completed and generated `frontend/package-lock.json`.
- `npm run build` completed for the React/Vite/Tailwind frontend.
- `uv lock --python "C:\Program Files\Python314\python.exe"` resolved the updated backend dependency lock after removing Streamlit.
- Automated Python tests and the Docker image build were not run after this migration. The prior test results and load measurements in the history refer to the previous Streamlit version; historical load results are labeled in [BENCHMARKS.md](BENCHMARKS.md).

## Deployment notes

- The Render Blueprint now defines one Free Docker web service that serves the React dashboard and FastAPI API on the same origin.
- Free Render storage is ephemeral. SQLite audit data can be lost when the service sleeps, restarts, or redeploys.
- Set `VOXGUARD_API_KEY`, `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and a long random `SESSION_SECRET` in Render. Keep all secret values out of Git.
- Docker Engine was unavailable in the earlier build environment, so the Docker image and Render deployment still need to be confirmed in the user's Render workspace.
