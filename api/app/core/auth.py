"""Server-managed browser sessions and password helpers."""

import hashlib
import hmac
import os
import re
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session, select

from api.app.core.database import get_session
from api.app.models import AuthSession, Evidence, TaskSession, Worker

SESSION_COOKIE = "saarthi_session"
SESSION_LIFETIME = timedelta(hours=12)
COOKIE_SECURE = os.getenv("SAARTHI_COOKIE_SECURE", "").lower() in {"1", "true", "yes"}
if not os.getenv("SAARTHI_COOKIE_SECURE"):
    COOKIE_SECURE = os.getenv("APP_ENV", "development").lower() == "production"


def normalize_phone(value: str) -> str:
    return "".join(character for character in value if character.isdigit())


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**15,
        r=8,
        p=3,
        dklen=64,
        maxmem=64 * 1024 * 1024,
    )
    return f"scrypt$32768$8$3${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str | None) -> bool:
    if not encoded:
        return False
    try:
        algorithm, n, r, p, salt_hex, digest_hex = encoded.split("$")
        if algorithm != "scrypt":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_login_session(worker: Worker, db: Session) -> str:
    token = secrets.token_urlsafe(32)
    row = AuthSession(
        worker_id=worker.id,
        token_hash=_token_digest(token),
        expires_at=datetime.now(UTC) + SESSION_LIFETIME,
    )
    db.add(row)
    db.commit()
    return token


def revoke_login_session(token: str | None, db: Session) -> None:
    if not token:
        return
    row = db.exec(
        select(AuthSession).where(AuthSession.token_hash == _token_digest(token))
    ).first()
    if row and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        db.add(row)
        db.commit()


def current_worker(request: Request, db: Session = Depends(get_session)) -> Worker:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in to continue")

    auth_session = db.exec(
        select(AuthSession).where(AuthSession.token_hash == _token_digest(token))
    ).first()
    now = datetime.now(UTC)
    if not auth_session or auth_session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Your sign-in has expired")
    expires_at = auth_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise HTTPException(status_code=401, detail="Your sign-in has expired")

    worker = db.get(Worker, auth_session.worker_id)
    if not worker or not worker.is_active:
        raise HTTPException(status_code=401, detail="This account is unavailable")
    return worker


def authorize_request(
    request: Request,
    worker: Worker = Depends(current_worker),
    db: Session = Depends(get_session),
) -> Worker:
    """Apply role and per-worker ownership rules to protected API routes."""
    path = request.url.path.rstrip("/")

    if worker.role == "reviewer":
        reviewer_write_paths = {
            "/task-packs/load",
        }
        answering = re.fullmatch(r"/task-sessions/\d+/escalations/\d+/reply", path)
        if (
            request.method != "GET"
            and path not in reviewer_write_paths
            and not answering
            and not path.startswith("/reviewer/")  # each checks the role itself
        ):
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "forbidden_role",
                    "message": "Reviewers have read-only access to task work.",
                    "details": {},
                },
            )
        return worker

    if worker.role != "worker":
        raise HTTPException(
            status_code=403, detail="This account role is not supported"
        )

    if path.startswith("/workers") and request.method != "GET":
        raise HTTPException(
            status_code=403,
            detail="Worker profiles can only be changed by an administrator",
        )

    worker_id = request.path_params.get("worker_id")
    if worker_id is not None and int(worker_id) != worker.id:
        raise HTTPException(status_code=404, detail="Worker not found")

    task_session_id = request.path_params.get("session_id")
    if task_session_id is not None:
        task_session = db.get(TaskSession, int(task_session_id))
        if not task_session or task_session.worker_id != worker.id:
            raise HTTPException(status_code=404, detail="Task session not found")

    evidence_id = request.path_params.get("evidence_id")
    if evidence_id is not None:
        evidence = db.get(Evidence, int(evidence_id))
        owner_session = (
            db.get(TaskSession, evidence.task_session_id) if evidence else None
        )
        if not owner_session or owner_session.worker_id != worker.id:
            raise HTTPException(status_code=404, detail="Evidence not found")

    return worker
