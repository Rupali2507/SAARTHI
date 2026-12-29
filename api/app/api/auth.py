from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session, select

from api.app.core.auth import (
    COOKIE_SECURE,
    SESSION_COOKIE,
    SESSION_LIFETIME,
    create_login_session,
    current_worker,
    hash_password,
    normalize_phone,
    revoke_login_session,
    verify_password,
)
from api.app.core.database import get_session
from api.app.models import Worker
from api.app.schemas.auth import AccountRead, Credentials, RegisterAccount

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _account(worker: Worker) -> AccountRead:
    return AccountRead(
        id=worker.id,
        name=worker.name,
        phone=worker.phone,
        role=worker.role,
        is_demo=worker.is_demo,
    )


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


@router.post("/register", response_model=AccountRead, status_code=201)
def register(
    data: RegisterAccount,
    response: Response,
    db: Session = Depends(get_session),
):
    phone = normalize_phone(data.phone)
    if not 10 <= len(phone) <= 15:
        raise HTTPException(status_code=422, detail="Enter a valid phone number")
    if not data.name.strip():
        raise HTTPException(status_code=422, detail="Enter your name")
    if db.exec(
        select(Worker).where(Worker.phone == phone, Worker.is_active.is_(True))
    ).first():
        raise HTTPException(
            status_code=409, detail="An account already uses this phone number"
        )

    worker = Worker(
        name=data.name.strip(),
        phone=phone,
        role="worker",
        is_active=True,
        is_demo=False,
        password_hash=hash_password(data.password),
    )
    db.add(worker)
    db.commit()
    db.refresh(worker)
    _set_session_cookie(response, create_login_session(worker, db))
    return _account(worker)


@router.post("/login", response_model=AccountRead)
def login(
    data: Credentials,
    response: Response,
    db: Session = Depends(get_session),
):
    phone = normalize_phone(data.phone)
    worker = db.exec(
        select(Worker).where(Worker.phone == phone, Worker.is_active.is_(True))
    ).first()
    if (
        not worker
        or not worker.is_active
        or not verify_password(data.password, worker.password_hash)
    ):
        raise HTTPException(
            status_code=401, detail="Phone number or password is incorrect"
        )
    _set_session_cookie(response, create_login_session(worker, db))
    return _account(worker)


@router.post("/demo", response_model=AccountRead)
def demo_login(response: Response, db: Session = Depends(get_session)):
    worker = db.exec(
        select(Worker).where(Worker.is_demo == True, Worker.is_active == True)
    ).first()
    if not worker:
        raise HTTPException(status_code=404, detail="The demo account is unavailable")
    _set_session_cookie(response, create_login_session(worker, db))
    return _account(worker)


@router.get("/me", response_model=AccountRead)
def me(worker: Worker = Depends(current_worker)):
    return _account(worker)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_session)):
    revoke_login_session(request.cookies.get(SESSION_COOKIE), db)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax"
    )
    return {"message": "Signed out"}


@router.post("/reviewers", response_model=AccountRead, status_code=201)
def create_reviewer(
    data: RegisterAccount,
    actor: Worker = Depends(current_worker),
    db: Session = Depends(get_session),
):
    """A reviewer adds another reviewer. The caller stays signed in as before."""
    if actor.role != "reviewer":
        raise HTTPException(
            status_code=403, detail="Only reviewers can add a reviewer account"
        )
    phone = normalize_phone(data.phone)
    if not 10 <= len(phone) <= 15:
        raise HTTPException(status_code=422, detail="Enter a valid phone number")
    if not data.name.strip():
        raise HTTPException(status_code=422, detail="Enter a name")
    if db.exec(select(Worker).where(Worker.phone == phone)).first():
        raise HTTPException(
            status_code=409, detail="An account already uses this phone number"
        )
    reviewer = Worker(
        name=data.name.strip(),
        phone=phone,
        role="reviewer",
        is_active=True,
        is_demo=False,
        password_hash=hash_password(data.password),
    )
    db.add(reviewer)
    db.commit()
    db.refresh(reviewer)
    return _account(reviewer)
