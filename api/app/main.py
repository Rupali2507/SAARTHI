from fastapi import FastAPI
from api.app.models import Worker
from api.app.core.database import create_db_and_tables
from api.app.models import Worker, TaskPack,TaskSession,AuditLog
app = FastAPI(
    title="SAARTHI API",
    description="AI-powered field task execution and verification system",
    version="1.0.0"
)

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