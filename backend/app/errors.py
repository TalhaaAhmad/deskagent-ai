"""One error format for every endpoint. See docs/API.md, section 2."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("deskagent")

STATUS = {
    "not_signed_in": 401,
    "wrong_login": 401,
    "not_found": 404,
    "draft_changed": 409,
    "draft_incomplete": 409,
    "price_changed": 409,
    "slot_taken": 409,
    "out_of_stock": 409,
    "technician_busy": 409,
    "request_changed": 409,
    "not_allowed_now": 409,
    "invalid_input": 422,
    "too_many_requests": 429,
    "server_error": 500,
    "ai_unavailable": 503,
    "voice_unavailable": 503,
}


class ApiError(Exception):
    """Raise this anywhere: raise ApiError("slot_taken", "Ye waqt abhi book ho gaya hai.")

    extra holds keys sent beside "error", such as state, slots and draft.
    """

    def __init__(self, code: str, message: str, fields: dict | None = None, extra: dict | None = None):
        super().__init__(message)
        self.status = STATUS[code]
        self.code = code
        self.message = message
        self.fields = fields or {}
        self.extra = extra or {}


def body_of(error: ApiError) -> dict:
    return {"error": {"code": error.code, "message": error.message, "fields": error.fields}, **error.extra}


def _response(error: ApiError) -> JSONResponse:
    return JSONResponse(body_of(error), status_code=error.status)


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        return _response(exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # The name of the field, also when one entry of its list is wrong.
        names = [next((part for part in reversed(e["loc"]) if isinstance(part, str)), "body") for e in exc.errors()]
        fields = {name: e["msg"].removeprefix("Value error, ") for name, e in zip(names, exc.errors())}
        return _response(ApiError("invalid_input", "Some details are missing or wrong.", fields))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        if exc.status_code in (404, 405):
            return _response(ApiError("not_found", "Not found."))
        return _response(ApiError("invalid_input", "This request can't be handled."))

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        log.exception("Unexpected error on %s %s", request.method, request.url.path)
        return _response(ApiError("server_error", "Something went wrong. Please try again."))
