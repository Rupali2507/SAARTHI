from fastapi import FastAPI
from api.app.models import Worker
from api.app.core.database import create_db_and_tables
from api.app.models import Worker, TaskPack,TaskSession,AuditLog
from api.app.api.worker import router as worker_router
from api.app.api.task_pack import router as task_pack_router
from api.app.api.task_session import router as task_session_router
app = FastAPI(
    title="SAARTHI API",
    description="AI-powered field task execution and verification system",
    version="1.0.0"
)
app.include_router(worker_router)
app.include_router(task_pack_router)
app.include_router(task_session_router)
@app.on_event("startup")
def on_startup():
    create_db_and_tables()

@app.get("/")
def root():
    return {
        "message": "Welcome to SAARTHI API"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.get("/version")
def version():
    return {
        "version": "1.0.0"
    }