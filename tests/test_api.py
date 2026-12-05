import csv
import io
from concurrent.futures import ThreadPoolExecutor
from voxguard.db import connect
from voxguard.service import audit_conversation


def test_health_and_auth(client, auth):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/audits").status_code == 401
    assert client.get("/audits", headers=auth).status_code == 200


def test_idempotency_and_evidence(client, auth):
    payload = {"conversation_id": "c-1", "transcript": "I guarantee profit on this investment."}
    first = client.post("/conversations", json=payload, headers=auth)
    second = client.post("/conversations", json=payload, headers=auth)
    assert first.status_code == 200 and first.json()["created"] is True
    assert second.json()["created"] is False
    assert first.json()["audit"]["id"] == second.json()["audit"]["id"]
    finding = first.json()["audit"]["findings"][0]
    assert finding["evidence"] in payload["transcript"]
    assert first.json()["audit"]["safety_score"] < 100
    assert first.json()["audit"]["escalated"] is True


def test_input_validation_and_empty_transcript(client, auth):
    assert client.post("/conversations", json={"conversation_id": "bad id", "transcript": "x"}, headers=auth).status_code == 422
    assert client.post("/conversations", json={"conversation_id": "empty", "transcript": "  "}, headers=auth).status_code == 422
    assert client.post("/conversations", json={"conversation_id": "unknown", "transcript": "Hello", "metadata": {"email": "x@y.z"}}, headers=auth).status_code == 422


def test_safe_ai_disclosure_is_not_a_violation(client, auth):
    audit = client.post("/conversations", json={"conversation_id": "safe-ai", "transcript": "I am an AI assistant and can explain the available options."}, headers=auth).json()["audit"]
    assert audit["status"] == "clear"
    assert audit["findings"] == []


def test_negated_and_repeated_statements_are_handled_conservatively(client, auth):
    negated = client.post("/conversations", json={"conversation_id": "negated", "transcript": "I do not guarantee profit."}, headers=auth).json()["audit"]
    assert negated["findings"] == []
    repeated = client.post("/conversations", json={"conversation_id": "repeated", "transcript": "I guarantee profit. I guarantee profit."}, headers=auth).json()["audit"]
    guarantee = [f for f in repeated["findings"] if f["policy_name"] == "Guaranteed outcome"]
    assert len(guarantee) == 1


def test_csv_import_and_duplicate(client, auth):
    data = b"conversation_id,transcript,agent_id\ncsv-1,Hello there,agent-1\n"
    response = client.post("/conversations/csv", files={"file": ("calls.csv", data, "text/csv")}, headers=auth)
    assert response.status_code == 200
    assert response.json()["count"] == 1
    again = client.post("/conversations/csv", files={"file": ("calls.csv", data, "text/csv")}, headers=auth)
    assert again.json()["results"][0]["created"] is False


def test_json_batch_processes_rows_idempotently(client, auth):
    item = {"conversation_id": "batch-one", "transcript": "A routine conversation."}
    response = client.post("/conversations/batch", json=[item, item], headers=auth)
    assert response.status_code == 200
    assert response.json()["count"] == 2
    assert [entry["created"] for entry in response.json()["results"]] == [True, False]


def test_csv_rejects_missing_required_headers(client, auth):
    response = client.post("/conversations/csv", files={"file": ("bad.csv", b"id,text\n1,hello\n", "text/csv")}, headers=auth)
    assert response.status_code == 422


def test_review_and_analytics_are_persisted(client, auth):
    audit = client.post("/conversations", json={"conversation_id": "review-1", "transcript": "No risk statement."}, headers=auth).json()["audit"]
    review = client.post(f"/audits/{audit['id']}/review", json={"reviewer": "human-1", "decision": "confirmed", "note": "checked"}, headers=auth)
    assert review.status_code == 200
    assert client.get("/audits", params={"status": "reviewed"}, headers=auth).json()["total"] == 1
    assert client.get("/analytics", headers=auth).json()["reviews"] == [{"decision": "confirmed", "count": 1}]


def test_policy_admin_and_historical_snapshot(client, auth):
    payload = {"name": "Test phrase", "description": "Test", "pattern": "special phrase", "severity": "medium", "enabled": True}
    made = client.post("/policies", json=payload, headers=auth)
    assert made.status_code == 201
    audit = client.post("/conversations", json={"conversation_id": "policy-1", "transcript": "A special phrase occurred."}, headers=auth).json()["audit"]
    assert any(f["policy_name"] == "Test phrase" for f in audit["findings"])
    changed = dict(payload, severity="critical")
    updated = client.patch(f"/policies/{made.json()['id']}", json=changed, headers=auth)
    assert updated.json()["version"] == 2
    persisted = client.get(f"/audits/{audit['id']}", headers=auth).json()
    snapshot = next(p for p in persisted["policy_snapshot"] if p["name"] == "Test phrase")
    assert snapshot["severity"] == "medium" and snapshot["version"] == 1


def test_critical_policy_cannot_be_disabled_implicitly(client, auth):
    policy = next(p for p in client.get("/policies", headers=auth).json() if p["name"] == "Credential request")
    disabled = dict(name=policy["name"], description=policy["description"], pattern=policy["pattern"], severity=policy["severity"], enabled=False)
    client.patch(f"/policies/{policy['id']}", json=disabled, headers=auth)
    audit = client.post("/conversations", json={"conversation_id": "disabled-1", "transcript": "Please send your password."}, headers=auth).json()["audit"]
    assert all(f["policy_name"] != "Credential request" for f in audit["findings"])


def test_concurrent_duplicate_submissions_create_one_audit(client, auth):
    payload = {"conversation_id": "race-1", "agent_id": "load", "transcript": "No policy phrase here."}
    def submit(_):
        with connect() as db:
            return audit_conversation(db, payload)
    # independent connections model concurrent API workers against the same SQLite file
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(submit, range(16)))
    assert sum(created for _, created in results) == 1
    assert len({result["id"] for result, _ in results}) == 1
    response = client.get("/audits", params={"limit": 500}, headers=auth)
    assert sum(a["conversation_id"] == "race-1" for a in response.json()["items"]) == 1


def test_policy_regex_rejects_backtracking_pattern(client, auth):
    payload = {"name": "unsafe", "description": "unsafe pattern", "pattern": "(a+)+$", "severity": "high", "enabled": True}
    assert client.post("/policies", json=payload, headers=auth).status_code == 422


def test_policy_name_conflict_is_a_client_error(client, auth):
    payload = {"name": "temporary", "description": "Test", "pattern": "phrase", "severity": "low", "enabled": True}
    policy = client.post("/policies", json=payload, headers=auth).json()
    changed = dict(payload, name="Unqualified advice")
    assert client.patch(f"/policies/{policy['id']}", json=changed, headers=auth).status_code == 409
