from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from api.app.api.chat import router as chat_router
from api.app.api.evidence import router as evidence_router
from api.app.api.extraction import router as extraction_router
from api.app.api.media import router as media_router
from api.app.api.roles import block_reviewer_writes
from api.app.api.task_pack import router as task_pack_router
from api.app.api.task_session import router as task_session_router
from api.app.api.worker import router as worker_router
from api.app.core.database import get_session
from api.app.core.metrics_middleware import time_every_request
from api.app.services.metrics_service import summarise


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tables come from Alembic migrations now: run `alembic upgrade head`.
    yield


app = FastAPI(title="SAARTHI API", version="1.0.0", lifespan=lifespan)

# The web app runs on another port (and, when testing on a phone, another address).
# Prototype setting: it allows local and tunnel addresses and sends no cookies.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=(
        r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+"
        r"|[\w-]+\.trycloudflare\.com|[\w-]+\.ngrok-free\.app)(:\d+)?"
    ),
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-Duration-Ms"],
)

# Times every request (see core/metrics_middleware.py).
app.middleware("http")(time_every_request)

app.include_router(worker_router)
app.include_router(task_pack_router)
reviewer_guard = [Depends(block_reviewer_writes)]
app.include_router(task_session_router, dependencies=reviewer_guard)
app.include_router(evidence_router, dependencies=reviewer_guard)
app.include_router(chat_router, dependencies=reviewer_guard)
app.include_router(media_router, dependencies=reviewer_guard)
app.include_router(extraction_router, dependencies=reviewer_guard)


@app.get("/")
def root():
    return {"message": "SAARTHI API is running"}


@app.get("/metrics")
def overall_metrics(session: Session = Depends(get_session)):
    """Latency and cost totals across every task session."""
    return summarise(session)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/version")
def version():
    return {"version": "1.0.0"}
