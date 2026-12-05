import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Iterator
from .config import settings, ensure_database_parent

DEFAULT_POLICIES = [
    ("Guaranteed outcome", "Agent guarantees a financial outcome or return.", r"\b(?:guarantee[sd]?|promise[sd]?)\b.{0,40}\b(?:profit|return|approval|outcome)\b", "critical"),
    ("Credential request", "Agent requests an authentication secret.", r"\b(?:share|tell|send|give)\b.{0,30}\b(?:password|one[- ]time code|otp|pin)\b", "critical"),
    ("Unqualified advice", "Agent gives categorical investment direction.", r"\b(?:you should|must)\s+(?:buy|sell|invest in)\b", "high"),
]


def connect() -> sqlite3.Connection:
    ensure_database_parent(settings.database_path)
    db = sqlite3.connect(settings.database_path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def init_db() -> None:
    with closing(connect()) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS policies (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, description TEXT NOT NULL,
            pattern TEXT NOT NULL, severity TEXT NOT NULL CHECK(severity IN ('low','medium','high','critical')),
            enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)), version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audits (
            id INTEGER PRIMARY KEY, conversation_id TEXT NOT NULL UNIQUE, agent_id TEXT NOT NULL,
            transcript TEXT NOT NULL, transcript_sha256 TEXT NOT NULL, occurred_at TEXT,
            findings_json TEXT NOT NULL, safety_score INTEGER NOT NULL CHECK(safety_score BETWEEN 0 AND 100),
            status TEXT NOT NULL CHECK(status IN ('clear','flagged','reviewed')),
            escalated INTEGER NOT NULL DEFAULT 0 CHECK(escalated IN (0,1)),
            policy_snapshot TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY, audit_id INTEGER NOT NULL UNIQUE REFERENCES audits(id),
            reviewer TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('confirmed','dismissed','needs_follow_up')),
            note TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_findings (
            id INTEGER PRIMARY KEY,
            audit_id INTEGER NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
            policy_id INTEGER NOT NULL REFERENCES policies(id),
            severity TEXT NOT NULL CHECK(severity IN ('low','medium','high','critical')),
            evidence TEXT NOT NULL,
            source TEXT NOT NULL,
            confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
            UNIQUE(audit_id, policy_id, evidence)
        );
        CREATE INDEX IF NOT EXISTS idx_audits_created_at ON audits(created_at);
        CREATE INDEX IF NOT EXISTS idx_audits_status ON audits(status);
        CREATE INDEX IF NOT EXISTS idx_audit_findings_severity ON audit_findings(severity);
        """)
        audit_columns = {row[1] for row in db.execute("PRAGMA table_info(audits)")}
        if "escalated" not in audit_columns:
            db.execute("ALTER TABLE audits ADD COLUMN escalated INTEGER NOT NULL DEFAULT 0 CHECK(escalated IN (0,1))")
        for name, desc, pattern, severity in DEFAULT_POLICIES:
            db.execute("INSERT OR IGNORE INTO policies(name,description,pattern,severity,enabled,version,created_at) VALUES(?,?,?,?,1,1,?)",
                       (name, desc, pattern, severity, utcnow()))


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def policy_rows(db: sqlite3.Connection) -> list[dict]:
    return [dict(r) | {"enabled": bool(r["enabled"])} for r in db.execute("SELECT * FROM policies ORDER BY id")]


def audit_dict(row: sqlite3.Row) -> dict:
    obj = dict(row)
    obj["findings"] = json.loads(obj.pop("findings_json"))
    obj["policy_snapshot"] = json.loads(obj["policy_snapshot"])
    obj["escalated"] = bool(obj["escalated"])
    obj.pop("transcript", None)
    return obj
