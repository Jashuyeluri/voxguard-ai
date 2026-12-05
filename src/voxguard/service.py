import hashlib
import json
import sqlite3
from threading import Lock
from .db import audit_dict, policy_rows, utcnow
from .llm import evaluate
from .policy import evaluate_rules, merge_llm_findings, score_safety

_WRITE_LOCK = Lock()


def audit_conversation(db: sqlite3.Connection, payload: dict) -> tuple[dict, bool]:
    existing = db.execute("SELECT * FROM audits WHERE conversation_id=?", (payload["conversation_id"],)).fetchone()
    if existing:
        return audit_dict(existing), False
    # Provider I/O happens before the process-local and SQLite write locks. A slow
    # optional LLM call must not serialize unrelated audits.
    candidate_policies = policy_rows(db)
    suggestions = evaluate(payload["transcript"], candidate_policies)
    return _persist_audit(db, payload, candidate_policies, suggestions)


def _persist_audit(db: sqlite3.Connection, payload: dict, candidate_policies: list[dict], suggestions: list[dict]) -> tuple[dict, bool]:
    # SQLite permits one writer. A short in-process lock avoids a thundering herd
    # of BEGIN IMMEDIATE attempts from this API process; DB constraints still guard
    # duplicates across processes and hosts.
    with _WRITE_LOCK:
        db.execute("BEGIN IMMEDIATE")
        try:
            existing = db.execute("SELECT * FROM audits WHERE conversation_id=?", (payload["conversation_id"],)).fetchone()
            if existing:
                db.execute("COMMIT")
                return audit_dict(existing), False
            policies = policy_rows(db)
            findings = evaluate_rules(payload["transcript"], policies)
            candidate_ids = {p["id"] for p in candidate_policies if p["enabled"]}
            still_allowed = [p for p in policies if p["id"] in candidate_ids and p["enabled"]]
            accepted = merge_llm_findings(payload["transcript"], still_allowed, suggestions)
            existing_keys = {(f.policy_id, f.evidence.casefold()) for f in findings}
            findings.extend(f for f in accepted if (f.policy_id, f.evidence.casefold()) not in existing_keys)
            score = score_safety(findings)
            snapshot = [{k: p[k] for k in ("id", "name", "description", "pattern", "severity", "enabled", "version")} for p in policies]
            created_at = utcnow()
            escalated = any(f.severity == "critical" for f in findings)
            cur = db.execute("""INSERT INTO audits(conversation_id,agent_id,transcript,transcript_sha256,occurred_at,
                findings_json,safety_score,status,escalated,policy_snapshot,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (payload["conversation_id"], payload["agent_id"], payload["transcript"],
                 hashlib.sha256(payload["transcript"].encode()).hexdigest(), payload.get("occurred_at"),
                 json.dumps([f.as_dict() for f in findings]), score, "flagged" if findings else "clear", int(escalated),
                 json.dumps(snapshot), created_at))
            row = db.execute("SELECT * FROM audits WHERE id=?", (cur.lastrowid,)).fetchone()
            db.executemany("INSERT INTO audit_findings(audit_id,policy_id,severity,evidence,source,confidence) VALUES(?,?,?,?,?,?)",
                           [(cur.lastrowid, f.policy_id, f.severity, f.evidence, f.source, f.confidence) for f in findings])
            db.execute("COMMIT")
            return audit_dict(row), True
        except Exception:
            db.execute("ROLLBACK")
            raise
