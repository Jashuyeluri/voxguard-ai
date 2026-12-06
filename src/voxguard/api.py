import csv
import base64
import hashlib
import hmac
import io
import json
import os
import sqlite3
import time
from contextlib import asynccontextmanager, closing
from pathlib import Path
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .config import settings
from .db import audit_dict, connect, init_db, policy_rows, utcnow
from .schemas import ConversationIn, LoginIn, PolicyIn, ReviewIn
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

SESSION_COOKIE = "voxguard_session"
SESSION_MAX_AGE = 12 * 60 * 60


def _session_key() -> bytes:
    return hmac.new(settings.session_secret.encode(), settings.dashboard_password.encode(), hashlib.sha256).digest()


def _new_session_token(username: str) -> str:
    payload = f"{username}\n{int(time.time()) + SESSION_MAX_AGE}".encode()
    encoded = base64.urlsafe_b64encode(payload).rstrip(b"=").decode()
    signature = hmac.new(_session_key(), encoded.encode(), hashlib.sha256).digest()
    return f"{encoded}.{base64.urlsafe_b64encode(signature).rstrip(b'=').decode()}"


def _valid_session(request: Request) -> bool:
    token = request.cookies.get(SESSION_COOKIE, "")
    if not token or not settings.dashboard_username or not settings.dashboard_password or len(settings.session_secret) < 32:
        return False
    try:
        encoded, supplied_signature = token.split(".", 1)
        expected_signature = base64.urlsafe_b64encode(hmac.new(_session_key(), encoded.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
        if not hmac.compare_digest(supplied_signature, expected_signature):
            return False
        payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
        username, expiry = payload.split("\n", 1)
        return hmac.compare_digest(username, settings.dashboard_username) and int(expiry) > int(time.time())
    except (ValueError, UnicodeDecodeError):
        return False


def _same_origin(request: Request) -> bool:
    origin = request.headers.get("origin", "")
    if not origin:
        return False
    try:
        from urllib.parse import urlsplit
        parsed = urlsplit(origin)
        request_host = urlsplit(f"//{request.headers.get('host', '')}")
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        same_localhost = parsed.hostname in local_hosts and request_host.hostname in local_hosts
        same_host = parsed.netloc.lower() == request.headers.get("host", "").lower()
        return parsed.scheme in {"http", "https"} and (same_host or same_localhost)
    except ValueError:
        return False


def _authorize_request(request: Request, api_key: str | None, *, admin_only: bool = False) -> None:
    if not settings.api_key or (api_key is not None and hmac.compare_digest(api_key, settings.api_key)):
        return
    if _valid_session(request):
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            not _same_origin(request) or request.headers.get("x-vg-request") != "1"
        ):
            raise HTTPException(403, "Same-origin request verification failed")
        return
    detail = "Administrative API key required" if admin_only else "Authentication required"
    raise HTTPException(401, detail)


def authorize(request: Request, x_api_key: str | None = Header(default=None)) -> None:
    _authorize_request(request, x_api_key)


def admin(request: Request, x_api_key: str | None = Header(default=None)) -> None:
    _authorize_request(request, x_api_key, admin_only=True)


@app.get("/auth/status")
def auth_status(request: Request) -> dict:
    authenticated = not settings.api_key or _valid_session(request)
    return {
        "authenticated": authenticated,
        "login_required": bool(settings.api_key),
        "username": settings.dashboard_username if authenticated and settings.dashboard_username else "Safety team",
    }


@app.post("/auth/login")
def login(payload: LoginIn, request: Request, response: Response) -> dict:
    if not _same_origin(request):
        raise HTTPException(403, "Same-origin login required")
    if not settings.dashboard_username or not settings.dashboard_password or len(settings.session_secret) < 32:
        raise HTTPException(503, "Dashboard login is not configured")
    username_ok = hmac.compare_digest(payload.username, settings.dashboard_username)
    password_ok = hmac.compare_digest(payload.password, settings.dashboard_password)
    if not username_ok or not password_ok:
        raise HTTPException(401, "Invalid username or password")
    response.set_cookie(
        SESSION_COOKIE,
        _new_session_token(settings.dashboard_username),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="strict",
        path="/",
    )
    return {"authenticated": True}


@app.post("/auth/logout")
def logout(request: Request, response: Response) -> dict:
    if not _same_origin(request):
        raise HTTPException(403, "Same-origin logout required")
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=settings.session_cookie_secure, samesite="strict")
    return {"authenticated": False}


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


frontend_dist = Path(os.getenv("VOXGUARD_FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend_dist")))
assets_dir = frontend_dist / "assets"
if assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")


@app.get("/", include_in_schema=False)
def frontend() -> Response:
    index_file = frontend_dist / "index.html"
    if not index_file.is_file():
        raise HTTPException(503, "Frontend bundle is unavailable. Build the React app first.")
    return FileResponse(index_file)
