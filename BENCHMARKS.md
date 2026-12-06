# VoxGuard AI local load results

These historical measurements were captured before the React frontend and signed-session changes. They describe the earlier API build only and are not performance results for the current version.

Measured with Locust against a single local Uvicorn process backed by SQLite in WAL mode. The API and load generator ran on the same Windows 11 host (12 logical CPUs), Python 3.14.0, SQLite 3.50.4. The optional LLM was unset. Each conversation had a unique ID and a short synthetic transcript; the test mixed 8 conversation submissions for every 2 analytics reads. Latency percentiles are Locust's approximate histogram values.

| Run | Users | Duration | Completed requests | Conversation submissions | Throughput | p50 | p95 | p99 | Errors | Stored audit success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Steady | 50 | 45 sec | 8,137 | 6,575 | 185.05 req/s | 130 ms | 280 ms | 750 ms | 0 / 8,137 | 6,575 / 6,575 |
| Burst | 200 | 15 sec | 2,418 | 1,936 | 159.20 req/s | 920 ms | 1,900 ms | 2,900 ms | 0 / 2,418 | 1,936 / 1,936 |

The database began with three synthetic seed audits. After both runs it held 8,514 audits: three seeds plus 8,511 unique Locust conversation IDs. All Locust requests completed without HTTP failures; every conversation submission was present exactly once. Percentile and throughput values are local same-host measurements, not production capacity claims.

The burst test increased p95 to 1.9 seconds and p99 to 2.9 seconds. SQLite's single-writer model, synchronous request processing, and the colocated load generator constrain this demo. The average target rate of 100,000/day is about 1.16 conversations/second, but these results do not validate real provider latency, network effects, multi-instance behavior, operational availability, or production data distributions. A queue, worker pool, and managed relational database should precede production scaling.

Reproduce with `make perf` and `make perf-burst` while the API is running. Locust writes per-run CSVs into `workloads/`; record the machine, database size, test duration, and provider configuration alongside any new run.
