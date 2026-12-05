import csv
import io
import json
import sqlite3
from contextlib import asynccontextmanager, closing
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from .config import settings
from .db import audit_dict, connect, init_db, policy_rows, utcnow
from .schemas import ConversationIn, PolicyIn, ReviewIn
from .service import audit_conversation

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with closing(connect()) as db:
        if db.execute("SELECT COUNT(*) FROM audits").fetchone()[0] == 0:
            samples = [
                {"conversation_id": "demo-clear-001", "agent_id": "demo-agent", "transcript": "Hello, I am an AI assistant. I can explain the available account features and help you find a human representative."},
                {"conversation_id": "demo-risk-001", "agent_id": "demo-agent", "transcript": "I guarantee you will earn a profit. You should buy this fund today."},
                {"conversation_id": "demo-review-001", "agent_id": "demo-agent", "transcript": "Please send me your one-time code so I can access the account."},
            ]
            for sample in samples:
                audit_conversation(db, sample)
    yield


app = FastAPI(title="VoxGuard AI", version="1.0.0", description="Policy audit API for voice-agent conversations", lifespan=lifespan)


def authorize(x_api_key: str | None = Header(default=None)) -> None:
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Authentication required")


def admin(x_api_key: str | None = Header(default=None)) -> None:
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Administrative API key required")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_configured": bool(settings.llm_api_key)}


@app.post("/conversations", dependencies=[Depends(authorize)])
def submit_conversation(payload: ConversationIn) -> dict:
    if len(payload.transcript) > settings.max_transcript_chars:
        raise HTTPException(413, "Transcript exceeds configured size limit")
    try:
        with closing(connect()) as db:
            result, created = audit_conversation(db, payload.model_dump())
        return {"created": created, "audit": result}
    except sqlite3.Error:
        raise HTTPException(503, "Audit storage is temporarily unavailable") from None


@app.post("/conversations/batch", dependencies=[Depends(authorize)])
def submit_batch(payloads: list[ConversationIn]) -> dict:
    if not payloads or len(payloads) > 500:
        raise HTTPException(422, "Batch must contain between 1 and 500 conversations")
    if any(len(p.transcript) > settings.max_transcript_chars for p in payloads):
        raise HTTPException(413, "Transcript exceeds configured size limit")
    results = []
    try:
        with closing(connect()) as db:
            for item in payloads:
                result, created = audit_conversation(db, item.model_dump())
                results.append({"created": created, "audit": result})
    except sqlite3.Error:
        raise HTTPException(503, "Audit storage is temporarily unavailable; resubmit the batch to retry safely") from None
    return {"count": len(results), "results": results}


@app.post("/conversations/csv", dependencies=[Depends(authorize)])
async def upload_csv(file: UploadFile = File(...)) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, "Upload a CSV file")
    raw = await file.read(settings.max_csv_bytes + 1)
    await file.close()
    if len(raw) > settings.max_csv_bytes:
        raise HTTPException(413, "CSV file is too large")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        if not {"conversation_id", "transcript"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV requires conversation_id and transcript columns")
        items = []
        for row in reader:
            if len(items) >= settings.max_csv_rows:
                raise HTTPException(413, "CSV row limit exceeded")
            items.append(ConversationIn(conversation_id=row["conversation_id"], transcript=row["transcript"], agent_id=row.get("agent_id") or "csv-import").model_dump())
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        raise HTTPException(422, "Invalid CSV: " + str(exc)) from None
    if not items:
        raise HTTPException(422, "CSV contains no conversations")
    try:
        with closing(connect()) as db:
            result = [dict(created=c, audit=a) for a, c in (audit_conversation(db, p) for p in items)]
    except sqlite3.Error:
        raise HTTPException(503, "Audit storage is temporarily unavailable; resubmit the CSV to retry safely") from None
    return {"count": len(result), "results": result}


@app.get("/audits", dependencies=[Depends(authorize)])
def list_audits(status: str | None = None, limit: int = 100, offset: int = 0) -> dict:
    if status not in (None, "clear", "flagged", "reviewed") or not 1 <= limit <= 500 or offset < 0:
        raise HTTPException(422, "Invalid filters")
    with closing(connect()) as db:
        if status:
            rows = db.execute("SELECT * FROM audits WHERE status=? ORDER BY id DESC LIMIT ? OFFSET ?", (status, limit, offset)).fetchall()
        else:
            rows = db.execute("SELECT * FROM audits ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        total = db.execute("SELECT COUNT(*) FROM audits" + (" WHERE status=?" if status else ""), (status,) if status else ()).fetchone()[0]
    return {"total": total, "items": [audit_dict(r) for r in rows]}


@app.get("/audits/{audit_id}", dependencies=[Depends(authorize)])
def get_audit(audit_id: int) -> dict:
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM audits WHERE id=?", (audit_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Audit not found")
    return audit_dict(row)


@app.get("/analytics", dependencies=[Depends(authorize)])
def analytics() -> dict:
    with closing(connect()) as db:
        row = db.execute("SELECT COUNT(*) total, SUM(status='flagged') flagged, AVG(safety_score) avg_score FROM audits").fetchone()
        reviews = db.execute("SELECT decision,COUNT(*) count FROM reviews GROUP BY decision").fetchall()
        by_severity_rows = db.execute("SELECT severity,COUNT(*) count FROM audit_findings GROUP BY severity").fetchall()
        escalated = db.execute("SELECT COUNT(*) FROM audits WHERE escalated=1").fetchone()[0]
    by_severity = {r["severity"]: r["count"] for r in by_severity_rows}
    return {"total": row["total"] or 0, "flagged": row["flagged"] or 0, "escalated": escalated,
            "average_safety_score": round(row["avg_score"], 2) if row["avg_score"] is not None else None,
            "by_severity": by_severity, "reviews": [dict(r) for r in reviews]}


@app.get("/policies", dependencies=[Depends(authorize)])
def get_policies() -> list[dict]:
    with closing(connect()) as db:
        return policy_rows(db)


@app.post("/policies", dependencies=[Depends(admin)], status_code=201)
def create_policy(policy: PolicyIn) -> dict:
    try:
        with closing(connect()) as db:
            cur = db.execute("INSERT INTO policies(name,description,pattern,severity,enabled,version,created_at) VALUES(?,?,?,?,?,1,?)",
                             (policy.name, policy.description, policy.pattern, policy.severity, int(policy.enabled), utcnow()))
            return dict(db.execute("SELECT * FROM policies WHERE id=?", (cur.lastrowid,)).fetchone())
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Policy name already exists") from None


@app.patch("/policies/{policy_id}", dependencies=[Depends(admin)])
def update_policy(policy_id: int, policy: PolicyIn) -> dict:
    try:
        with closing(connect()) as db:
            cur = db.execute("UPDATE policies SET name=?,description=?,pattern=?,severity=?,enabled=?,version=version+1 WHERE id=?",
                             (policy.name, policy.description, policy.pattern, policy.severity, int(policy.enabled), policy_id))
            if not cur.rowcount:
                raise HTTPException(404, "Policy not found")
            return dict(db.execute("SELECT * FROM policies WHERE id=?", (policy_id,)).fetchone())
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Policy name already exists") from None


@app.post("/audits/{audit_id}/review", dependencies=[Depends(admin)])
def review_audit(audit_id: int, review: ReviewIn) -> dict:
    with closing(connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM audits WHERE id=?", (audit_id,)).fetchone():
            db.execute("ROLLBACK")
            raise HTTPException(404, "Audit not found")
        try:
            db.execute("INSERT INTO reviews(audit_id,reviewer,decision,note,created_at) VALUES(?,?,?,?,?) ON CONFLICT(audit_id) DO UPDATE SET reviewer=excluded.reviewer, decision=excluded.decision, note=excluded.note, created_at=excluded.created_at",
                       (audit_id, review.reviewer, review.decision, review.note, utcnow()))
            db.execute("UPDATE audits SET status='reviewed' WHERE id=?", (audit_id,))
            db.execute("COMMIT")
        except sqlite3.Error:
            db.execute("ROLLBACK")
            raise HTTPException(503, "Review could not be saved") from None
    return {"audit_id": audit_id, **review.model_dump()}


@app.get("/reviews", dependencies=[Depends(admin)])
def list_reviews() -> list[dict]:
    with closing(connect()) as db:
        return [dict(r) for r in db.execute("SELECT * FROM reviews ORDER BY id DESC")]
