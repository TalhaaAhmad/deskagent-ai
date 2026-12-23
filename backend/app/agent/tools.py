"""The functions the AI may call. See docs/API.md, section 9.

Every tool checks its own input and returns {"ok": true, "data": ...}
or {"ok": false, "error": {"code": ..., "message": ...}}.
"""

import time

from sqlalchemy.orm import Session

from app.db.connection import transaction
from app.db.models import ToolLog
from app.services import catalogue


def _fail(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def search_catalog(db: Session, conversation_id: int | None, args: dict) -> dict:
    query, kind = args.get("query"), args.get("kind", "any")
    if not isinstance(query, str) or not query.strip():
        return _fail("invalid_input", "query must be the customer's words")
    if kind not in ("service", "product", "any"):
        return _fail("invalid_input", "kind must be service, product or any")
    return {"ok": True, "data": catalogue.search(db, query, kind)}


# name: (function, what the AI is told about it)
TOOLS = {
    "search_catalog": (
        search_catalog,
        {
            "name": "search_catalog",
            "description": "Find services and products from the customer's words, including local names.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "kind": {"type": "string", "enum": ["service", "product", "any"]},
                },
                "required": ["query"],
            },
        },
    ),
}


def descriptions() -> list[dict]:
    return [description for _, description in TOOLS.values()]


def run(db: Session, conversation_id: int | None, name: str, args: dict) -> dict:
    """Run one tool and log it. An unknown tool is an error the AI can read, not a crash."""
    started = time.perf_counter()
    if name in TOOLS:
        result = TOOLS[name][0](db, conversation_id, args)
    else:
        result = _fail("not_found", f"There is no tool called {name}")
    duration_ms = round((time.perf_counter() - started) * 1000)
    with transaction(db):
        db.add(ToolLog(conversation_id=conversation_id, tool=name, input=args, result=result, duration_ms=duration_ms))
    return result
