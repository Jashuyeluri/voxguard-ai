# Validation record

## Checks completed

- Dependency lock resolved and passed `uv lock --check` with 75 locked packages.
- Pytest: 21 passed. The suite covers JSON, batch and CSV ingestion; input validation; deterministic and mocked LLM evaluation; evidence validation; scoring and critical escalation; policy versions and disabling; review persistence; database uniqueness; concurrent duplicates; PII prompt masking; timeouts and malformed provider output.
- Python bytecode compilation completed for `src/`, `dashboard.py`, and `locustfile.py`.
- FastAPI startup initialized SQLite and inserted three synthetic sample audits. `/health`, `/analytics`, `/audits`, and a critical-violation submission were exercised over HTTP. The submission returned a stored finding with transcript evidence and critical escalation.
- Streamlit root and `/_stcore/health` endpoints returned HTTP 200.
- Locust steady and burst tests completed with zero HTTP failures. The environment and measured percentiles are documented in [BENCHMARKS.md](BENCHMARKS.md).
- `SUBMISSION.md` has the required eight numbered sections and is below the 800-word limit.

## Not verified here

Docker Engine and the Docker CLI are unavailable in this environment, so `docker compose up --build` and the container startup path could not be executed. The compose file, Dockerfile, health check, ports, database volume, and single-command startup are included for verification on a machine with Docker. No external LLM provider credentials were available; the provider protocol was exercised with mocked valid, malformed, and timeout responses.

## Known limits

The local SQLite benchmark is a demo measurement, not a capacity certification. The application intentionally uses synchronous request handlers and one process. Use a queue, worker pool, and managed database before production-scale multi-instance deployment. The API key is a shared secret; unset-key mode is for localhost demos only. Common sensitive patterns are redacted before external provider calls, but the local database retains original transcripts for evidence and requires access controls, encryption, and a retention policy in production.
