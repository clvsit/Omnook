"""Register Booklight routes on the Omnook FastAPI app."""

from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from booklight.database import close_database, initialize_database
from booklight.routes import achievements_router, ai_router, books_router, notes_router, reading_router, shelves_router
from booklight.study import router as study_router
from booklight.topics import router as topics_router
from booklight.sources import router as sources_router

logger = logging.getLogger(__name__)

_PREFIXES = (
    "/api/v1/books",
    "/api/v1/shelves",
    "/api/v1/reading",
    "/api/v1/notes",
    "/api/v1/achievements",
    "/api/v1/ai/status",
    "/api/v1/ai/books",
    "/api/v1/study",
    "/api/v1/topics",
    "/api/v1/sources",
)


def _is_booklight_path(path: str) -> bool:
    return path.startswith(_PREFIXES)


def _error_payload(request: Request, code: str, message: str, details: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "error": {"code": code, "message": message},
        "request_id": getattr(request.state, "request_id", None),
    }
    if details is not None:
        payload["error"]["details"] = details
    return payload


async def start_booklight() -> None:
    logger.info("Starting Booklight inside Omnook")
    await initialize_database()


async def stop_booklight() -> None:
    await close_database()
    logger.info("Stopping Booklight")


def register_booklight_routes(app: FastAPI) -> None:
    app.include_router(books_router, prefix="/api/v1/books", tags=["Books"])
    app.include_router(shelves_router, prefix="/api/v1/shelves", tags=["Shelves"])
    app.include_router(reading_router, prefix="/api/v1/reading", tags=["Reading"])
    app.include_router(notes_router, prefix="/api/v1/notes", tags=["Notes"])
    app.include_router(ai_router, prefix="/api/v1/ai", tags=["AI"])
    app.include_router(achievements_router, prefix="/api/v1/achievements", tags=["Achievements"])
    app.include_router(study_router, prefix="/api/v1/study", tags=["Study"])
    app.include_router(topics_router, prefix="/api/v1/topics", tags=["Topics"])
    app.include_router(sources_router, prefix="/api/v1/sources", tags=["Sources"])

    @app.middleware("http")
    async def add_booklight_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if _is_booklight_path(request.url.path):
            return JSONResponse(
                status_code=exc.status_code,
                content=_error_payload(request, "http_error", str(exc.detail)),
                headers=exc.headers,
            )
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(request: Request, exc: RequestValidationError) -> JSONResponse:
        if _is_booklight_path(request.url.path):
            return JSONResponse(
                status_code=422,
                content=_error_payload(request, "validation_error", "The request data is invalid.", exc.errors()),
            )
        return JSONResponse(status_code=422, content={"detail": exc.errors()})
