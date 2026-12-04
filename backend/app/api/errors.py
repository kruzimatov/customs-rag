"""Every API error leaves as {code, message} (schemas.Error), the shape the UI reads."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.schemas import Error, ErrorCode

log = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, code: ErrorCode, message: str):
        self.status, self.error = status, Error(code=code, message=message)


def _api_error(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(exc.error.model_dump(), status_code=exc.status)


def _invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    log.info("invalid request %s %s: %s", request.method, request.url.path, [e["loc"] for e in errors])
    if any(e["type"] == "string_too_long" for e in errors):
        error = Error(code="too_long", message="Слишком длинный текст")
    elif any(e["loc"][-1] == "code" for e in errors):
        error = Error(code="code_invalid", message="Неверный код")
    else:
        error = Error(code="backend_error", message="Неверный запрос")
    return JSONResponse(error.model_dump(), status_code=400)


def install(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _invalid)
