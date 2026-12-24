from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.app.api.task_pack import router as task_pack_router
from api.app.api.task_session import router as task_session_router
from api.app.api.worker import router as worker_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tables come from Alembic migrations now: run `alembic upgrade head`.
    yield


app = FastAPI(title="SAARTHI API", version="1.0.0", lifespan=lifespan)

app.include_router(worker_router)
app.include_router(task_pack_router)
app.include_router(task_session_router)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=(
        r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+"
        r"|[\w-]+\.trycloudflare\.com|[\w-]+\.ngrok-free\.app)(:\d+)?"
    ),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "SAARTHI API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/version")
def version():
    return {"version": "1.0.0"}
