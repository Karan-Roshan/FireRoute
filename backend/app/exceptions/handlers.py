"""Exception handlers that give every failure one consistent shape.

Registered on the app in `app.main`, so routes never format errors themselves.
"""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.exceptions.api_exceptions import ApiError
from app.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)


def _render(
    status_code: int,
    message: str,
    request: Request,
    field_errors=None,
    code: str = "INTERNAL_ERROR",
    details: dict | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        status=status_code,
        error=HTTPStatus(status_code).phrase,
        code=code,
        message=message,
        path=request.url.path,
        field_errors=field_errors,
        details=details,
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json", by_alias=True, exclude_none=True),
    )


class InternalErrorMiddleware(BaseHTTPMiddleware):
    """Renders an unhandled exception from inside the middleware stack.

    The `Exception` handler below is hoisted by Starlette into its outermost
    layer, which sits *above* CORS - so the 500 it renders carries no
    `Access-Control-Allow-Origin`, and a browser discards the body rather than
    reading it. The caller is then told only "Network Error", which points at
    the network instead of at the bug that actually fired.

    Catching the same exception here, below CORS, means a failure leaves through
    the same headers as a success and the message survives the trip.
    """

    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except Exception:
            logger.exception("Unhandled exception on %s", request.url.path)
            return _render(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "An unexpected error occurred",
                request,
                code="INTERNAL_ERROR",
            )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach every handler to the application."""

    @app.exception_handler(ApiError)
    async def handle_api_exception(request: Request, exc: ApiError) -> JSONResponse:
        logger.warning("%s %s on %s: %s", exc.status_code, exc.code, request.url.path, exc.message)
        return _render(exc.status_code, exc.message, request, code=exc.code, details=exc.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Flatten Pydantic's error list into `{field: message}`.

        The location tuple starts with the source ("body", "query"...), which is
        dropped so the frontend can match keys straight to its form fields.
        """
        field_errors: dict[str, str] = {}
        for error in exc.errors():
            location = [str(part) for part in error["loc"][1:]] or [
                str(part) for part in error["loc"]
            ]
            field_errors.setdefault(".".join(location), error["msg"])

        return _render(
            HTTPStatus.UNPROCESSABLE_CONTENT,
            "Validation failed",
            request,
            field_errors,
            code="VALIDATION_FAILED",
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Covers 404 for unknown paths and 405 for the wrong method, which
        Starlette raises before any route runs.
        """
        detail = exc.detail if isinstance(exc.detail, str) else HTTPStatus(exc.status_code).phrase
        if exc.status_code == HTTPStatus.NOT_FOUND:
            detail = f"No endpoint {request.method} {request.url.path}"
        return _render(exc.status_code, detail, request, code="HTTP_ERROR")

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        """Last resort. The real cause is logged with its traceback but is never
        echoed back to the caller.
        """
        logger.exception("Unhandled exception on %s", request.url.path)
        return _render(
            HTTPStatus.INTERNAL_SERVER_ERROR,
            "An unexpected error occurred",
            request,
            code="INTERNAL_ERROR",
        )
