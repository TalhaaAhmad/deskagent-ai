"""What every agent here is made of: its tools, its way to reply, and the check of that reply."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.orm import Session

from app.db.models import ToolLog
from app.errors import ApiError


class Input(BaseModel):
    """What the AI sends to a tool. Its docstring and fields are all the AI knows about the tool."""

    model_config = ConfigDict(extra="forbid")


def fail(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def explain(problem: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in problem.errors())


@dataclass(frozen=True)
class Kit:
    tools: dict[str, tuple[Callable[[Session, Any, Any], Any], type[Input]]]
    steps: dict[str, str]  # what the reader sees while a tool runs
    reply_name: str  # the tool that ends a turn
    reply: type[Input]  # has text
    with_reply: tuple[str, ...]  # tools that may run in the same step as the reply
    check: Callable[[Any, Any, set[int]], list[str]]  # (state, reply, allowed amounts) -> what is wrong with it
    sorry: str  # when the reply stays wrong

    def descriptions(self) -> list[dict]:
        """What the AI is told about each tool."""
        models = {**{name: model for name, (_, model) in self.tools.items()}, self.reply_name: self.reply}
        return [
            {"name": name, "description": model.__doc__, "parameters": model.model_json_schema()}
            for name, model in models.items()
        ]

    def run(self, db: Session, state: Any, name: str, args: dict) -> tuple[dict, ToolLog]:
        """Run one tool. A mistake by the AI is an error it can read, not a crash. The caller saves the log."""
        started = time.perf_counter()
        try:
            if name not in self.tools:
                result = fail("not_found", f"There is no tool called {name}.")
            else:
                function, model = self.tools[name]
                result = {"ok": True, "data": function(db, state, model.model_validate(args))}
        except ValidationError as problem:
            result = fail("invalid_input", explain(problem))
        except ApiError as problem:
            result = fail(problem.code, problem.message) | ({"data": problem.extra} if problem.extra else {})
        duration_ms = round((time.perf_counter() - started) * 1000)
        return result, ToolLog(conversation_id=state.id, tool=name, input=args, result=result, duration_ms=duration_ms)
