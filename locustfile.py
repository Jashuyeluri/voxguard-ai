import itertools
import os
import uuid
from locust import HttpUser, between, task

_sequence = itertools.count()


class AuditorUser(HttpUser):
    wait_time = between(0.0, 0.2)

    def on_start(self):
        key = os.getenv("VOXGUARD_API_KEY", "")
        self.headers = {"X-API-Key": key} if key else {}

    @task(8)
    def submit_conversation(self):
        n = next(_sequence)
        self.client.post("/conversations", headers=self.headers, json={
            "conversation_id": f"load-{uuid.uuid4().hex}-{n}",
            "agent_id": "locust-agent",
            "transcript": "Hello, I can help explain the service options and connect you to a person.",
        }, name="POST /conversations")

    @task(2)
    def dashboard_analytics(self):
        self.client.get("/analytics", headers=self.headers, name="GET /analytics")
