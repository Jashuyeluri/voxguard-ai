# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Yeluri Venkata Jaswanth Kumar  
**Institution & Roll Identifier:** [VIT - AP University | 23BCE9772]  
**GitHub Repository Link:** https://github.com/Jashuyeluri/voxguard-ai
**Target Commit Hash:** 8a5d2ed2f1c457f5a0c630122c2318dd33d47f5f

## 1. Problem Definition
Audit autonomous voice-agent conversations for policy breaches, preserve evidence and audit history, and route findings for human review. The target is 100,000 calls/day; this prototype has not been benchmarked at that production scale.

## 2. Solution Approach with Use Case
The API accepts JSON, batches, or CSV. A rules engine scans configured policy patterns and stores evidence quotes. An optional LLM proposes additional findings; proposals require a known enabled policy, confidence >= 0.75, and an exact transcript substring. Reviewers confirm, dismiss, or request follow-up. Rules remain active without a provider.

## 3. User Interface Design
The React dashboard presents database-backed analytics, audit filters, evidence, CSV import, review actions, and policy management with a responsive custom interface. FastAPI serves the built frontend and API from the same origin. Signed HTTP-only sessions authenticate dashboard users while the API key remains server-side.

## 4. System Architecture & Technical Approach
FastAPI validates requests and serves the React/Vite frontend; SQLite stores audits, reviews, and policy versions. WAL mode, foreign keys, parameterized SQL, a unique conversation key, and `BEGIN IMMEDIATE` protect write integrity. Each audit stores a transcript hash, findings, and policy snapshot. Signed HTTP-only sessions protect dashboard access, and the API key stays on the server. Safety score is a bounded 0–100 severity-weighted heuristic, not a calibrated probability.

## 5. Invariants, Concurrency & Edge Conditions
Unique IDs make resubmissions idempotent. Audit insertion rechecks under a write transaction. Severity is a database enum; policy IDs are checked before LLM findings are accepted; evidence must occur literally in the transcript. CSV upload has byte and row limits. Common identifiers and keys are masked in provider prompts; timeouts and malformed LLM responses abstain. Tests cover idempotency, concurrency, policy disabling/versioning, review persistence, input validation, batch and CSV ingestion, evidence integrity, LLM JSON parsing, and auth.

## 6. Empirical Benchmarks & Performance Metrics
Locust baseline measurements were made before the React UI and signed-session migration on Windows 11, Python 3.14.0, SQLite 3.50.4, one local Uvicorn process, no LLM, synthetic short transcripts. The 50-user / 45-second run completed 8,137 requests at 185.05 RPS (p50 130 ms, p95 280 ms, p99 750 ms, zero failures); the 200-user / 15-second burst completed 2,418 requests at 159.20 RPS (p50 920 ms, p95 1,900 ms, p99 2,900 ms, zero failures). These historical same-host measurements are not benchmarks for this version and do not establish production capacity.

## 7. Trade-Off Analysis & Scalability Limits
SQLite is low-ops and adequate for a single-node demo, but its single-writer behavior and synchronous provider call path limit burst throughput. Production scale needs a durable queue, worker pool, managed PostgreSQL, connection pooling, retention controls, service-level auth, rate limits, and load tests with representative transcripts. LLM calls add latency and provider cost; deterministic checks do not depend on them.

## 8. AI Assistance Audit Log
OpenAI Codex (GPT-6) assisted with code generation, review, and test creation; no external LLM provider was configured for evaluation. A generated starter regex named “Missing identity disclosure” actually matched a positive AI disclosure and flagged a safe sample. Smoke testing exposed the inverted semantics; the misleading rule was removed and a regression test added. A generated score also returned 30 for a critical finding despite the critical-stop rule; the test exposed the mismatch, and the score now falls to 0. Test setup was corrected to inject an isolated settings object instead of mutating frozen configuration.
