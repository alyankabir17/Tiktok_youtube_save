import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

import app.models  # noqa: F401  registers every table
from app.config import settings
from app.database import DatabaseUnavailable, init_db
from app.routers import auth, download, health, history, remix
from app.tasks import bucket_cleanup, remix_worker, temp_cleanup

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    await remix_worker.start()
    cleanups = [asyncio.create_task(task.run()) for task in (temp_cleanup, bucket_cleanup)]
    yield
    for cleanup in cleanups:
        cleanup.cancel()
    await remix_worker.stop()


app = FastAPI(title="VideoSave API", version="1.0.0", lifespan=lifespan)

# Logins travel in the Authorization header, never in a cookie, so other sites can't use them
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
    max_age=3600,
)


@app.middleware("http")
async def no_guessing_types(request: Request, call_next):
    """A browser must not run a file as something other than what it is sent as."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = next(iter(exc.errors()), {})
    message = str(first.get("msg") or "Invalid request").removeprefix("Value error, ")
    return JSONResponse(status_code=422, content={"message": message})


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    # The frontend shows "message"; "detail" is kept for existing callers
    return JSONResponse(
        status_code=exc.status_code, content={"message": exc.detail, "detail": exc.detail}, headers=exc.headers
    )


@app.exception_handler(DatabaseUnavailable)
async def database_unavailable_handler(_: Request, exc: DatabaseUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"message": str(exc)})


@app.exception_handler(Exception)
async def general_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    # The details can hold database queries or file paths, so they only go to the log
    logger.error("Unhandled server error", exc_info=exc)
    return JSONResponse(status_code=500, content={"message": "Something went wrong on the server. Try again."})


for module in (health, auth, download, history, remix):
    app.include_router(module.router)
