import logging
import time

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from api.app.core.database import get_session
from api.app.services.metrics_service import record_call

logger = logging.getLogger(__name__)

# Calls that would only add noise to the numbers.
SKIPPED_PATHS = ("/health", "/version", "/docs", "/redoc", "/openapi.json")


def _save(
    request: Request, name: str, duration_ms: float, status_code: int, task_session_id
):
    # Use whichever database the app is using right now (tests swap it out).
    provider = request.app.dependency_overrides.get(get_session, get_session)
    generator = provider()
    session = next(generator)
    try:
        record_call(
            session,
            kind="api",
            name=name,
            duration_ms=duration_ms,
            task_session_id=task_session_id,
            input_size=int(request.headers.get("content-length") or 0),
            status_code=status_code,
        )
    finally:
        generator.close()


async def time_every_request(request: Request, call_next):
    """Time each request, add X-Request-Duration-Ms to the response, and save the numbers."""
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-Duration-Ms"] = f"{duration_ms:.1f}"

    path = request.url.path
    if path.startswith(SKIPPED_PATHS) or path.endswith("/metrics"):
        return response

    route = request.scope.get("route")
    template = route.path if route is not None else path
    session_id = request.path_params.get("session_id")

    try:
        await run_in_threadpool(
            _save,
            request,
            f"{request.method} {template}",
            duration_ms,
            response.status_code,
            int(session_id) if session_id is not None else None,
        )
    except Exception:
        logger.exception("Could not save request metrics")

    return response
