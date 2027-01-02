from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from api.app.api.auth import router as auth_router
from api.app.api.chat import router as chat_router
from api.app.api.evidence import router as evidence_router
from api.app.api.extraction import router as extraction_router
from api.app.api.media import router as media_router
from api.app.api.reviewer import router as reviewer_router
from api.app.api.reviewer import shared as reviewer_shared_router
from api.app.api.task_pack import router as task_pack_router
from api.app.api.task_session import router as task_session_router
from api.app.api.worker import router as worker_router
from api.app.core.auth import authorize_request
from api.app.core.database import get_session
from api.app.core.metrics_middleware import time_every_request
from api.app.services.metrics_service import summarise


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tables come from Alembic migrations now: run `alembic upgrade head`.
    yield


app = FastAPI(title="SAARTHI API", version="1.0.0", lifespan=lifespan)

# The web app can run on another local port. The proxy is preferred so the
# browser session cookie remains same-origin.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=(
        r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+"
        r"|[\w-]+\.trycloudflare\.com|[\w-]+\.ngrok-free\.app)(:\d+)?"
    ),
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
    expose_headers=["X-Request-Duration-Ms"],
)

# Times every request (see core/metrics_middleware.py).
app.middleware("http")(time_every_request)

app.include_router(auth_router)
access_guard = [Depends(authorize_request)]
app.include_router(worker_router, dependencies=access_guard)
app.include_router(reviewer_router, dependencies=access_guard)
app.include_router(reviewer_shared_router, dependencies=access_guard)
app.include_router(task_pack_router, dependencies=access_guard)
app.include_router(task_session_router, dependencies=access_guard)
app.include_router(evidence_router, dependencies=access_guard)
app.include_router(chat_router, dependencies=access_guard)
app.include_router(media_router, dependencies=access_guard)
app.include_router(extraction_router, dependencies=access_guard)


@app.get("/")
def root():
    return {"message": "SAARTHI API is running"}


@app.get("/metrics", dependencies=access_guard)
def overall_metrics(session: Session = Depends(get_session)):
    """Latency and cost totals across every task session."""
    return summarise(session)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/version")
def version():
    return {"version": "1.0.0"}


@app.get("/public/metrics")
def public_metrics(session: Session = Depends(get_session)):
    """Totals by kind only, safe to show without a login."""
    totals = summarise(session)
    kinds: dict[str, dict] = {}
    for call in totals["calls"]:
        row = kinds.setdefault(call["kind"], {"count": 0, "total_ms": 0.0})
        row["count"] += call["count"]
        row["total_ms"] += call["avg_ms"] * call["count"]
    return {
        "total_calls": totals["total_calls"],
        "p95_ms": totals["p95_ms"],
        "total_cost_usd": totals["total_cost_usd"],
        "kinds": [
            {
                "kind": kind,
                "count": row["count"],
                "avg_ms": round(row["total_ms"] / row["count"]),
            }
            for kind, row in sorted(kinds.items())
        ],
    }
