from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.health import router as health_router
from app.api.routes import router as bills_router
from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import bind_request_log_extra, configure_logging
from app.schemas.api import RootResponse
from app.schemas.errors import ErrorDetail, ErrorResponse, ErrorStage
from app.utils.timing import current_timer, elapsed_seconds


logger = logging.getLogger(__name__)


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid4().hex
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = current_timer()
        response = await call_next(request)
        request_id = getattr(request.state, "request_id", "")

        logger.info(
            "request_completed",
            extra=bind_request_log_extra(
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_seconds=elapsed_seconds(start_time),
            ),
        )
        return response


def error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    stage: ErrorStage = "system",
    filename_hash: str | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        request_id=getattr(request.state, "request_id", None),
        error=ErrorDetail(
            code=code,
            message=message,
            stage=stage,
            filename_hash=filename_hash,
        ),
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(mode="json"),
    )


def create_app() -> FastAPI:
    configure_logging(
        level=settings.log_level,
        json_logs=settings.log_format.lower() == "json",
    )

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health_router)
    app.include_router(bills_router)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            stage=exc.stage,
            filename_hash=exc.filename_hash,
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return error_response(
            request=request,
            status_code=422,
            code="request_validation_failed",
            message="Request validation failed.",
            stage="upload",
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return error_response(
            request=request,
            status_code=exc.status_code,
            code="http_error",
            message=str(exc.detail),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        return error_response(
            request=request,
            status_code=500,
            code="internal_server_error",
            message="An unexpected error occurred.",
        )

    @app.get("/", response_model=RootResponse)
    async def root() -> RootResponse:
        return RootResponse(
            name=settings.app_name,
            version=settings.app_version,
            status="running",
        )

    return app


app = create_app()
