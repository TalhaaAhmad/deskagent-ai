"""Answers that take a while: one JSON object on each line, sent as it happens."""

import json
import logging
from collections.abc import Callable, Iterator
from queue import SimpleQueue
from threading import Thread

from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.errors import ApiError, body_of

log = logging.getLogger("deskagent")

# no-transform: nothing on the way may hold the lines back to compress them
HEADERS = {"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"}


def stream(engine: Engine, shape: type[BaseModel], work: Callable[[Session, Callable[[str], None]], dict]):
    """{"step": ...} while the AI works, then {"reply": ...} or {"error": ...}. work gets a session and on_step."""
    return StreamingResponse(_lines(engine, shape, work), media_type="application/x-ndjson", headers=HEADERS)


def _lines(engine: Engine, shape: type[BaseModel], work: Callable) -> Iterator[str]:
    """The work goes on when the reader closes the page, so a customer's answer is saved for when they come back."""
    lines = SimpleQueue()

    def failed(problem: ApiError) -> None:
        lines.put({"status": problem.status, **body_of(problem)})

    def run() -> None:
        try:
            with Session(engine) as db:
                reply = work(db, lambda step: lines.put({"step": step}))
            lines.put({"reply": shape.model_validate(reply).model_dump()})
        except ApiError as problem:
            failed(problem)
        except Exception:
            log.exception("Unexpected error while the AI answered")
            failed(ApiError("server_error", "Something went wrong. Please try again."))
        lines.put(None)

    Thread(target=run, daemon=True).start()
    while (line := lines.get()) is not None:
        yield json.dumps(line, ensure_ascii=False) + "\n"
