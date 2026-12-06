.PHONY: install run stop test perf perf-burst

install:
	uv sync --locked --no-install-project --extra dev --extra perf
	npm --prefix frontend ci

run:
	docker compose up --build

stop:
	docker compose down

test:
	uv run --locked pytest

perf:
	uv run --locked locust -f locustfile.py --headless --print-stats --csv-full-history -u 50 -r 10 --stop-timeout 10 --run-time 45s --host http://localhost:8000 --csv=workloads/steady

perf-burst:
	uv run --locked locust -f locustfile.py --headless --print-stats --csv-full-history -u 200 -r 200 --stop-timeout 10 --run-time 15s --host http://localhost:8000 --csv=workloads/burst
