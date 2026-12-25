"""The functions the AI may call. See docs/API.md, section 9.

Every tool returns {"ok": true, "data": ...} or {"ok": false, "error": {"code": ..., "message": ...}}.
There is no tool to confirm, and no tool accepts a price, a discount or a total.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app import times
from app.agent import checks
from app.db.models import ToolLog
from app.errors import ApiError
from app.services import catalogue, conversations, requests, slots, stock


@dataclass
class Chat:
    """What the server knows about this chat. None of it comes from the AI."""

    id: int
    said: list[str]  # everything the customer wrote


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchCatalog(Input):
    """Find services and products from the customer's words, including local names and small spelling mistakes. \
One search with the whole message finds everything in it. exact is false for an item that only shares a word with the \
message: it may be what the customer means, so ask if you aren't sure."""

    query: str = Field(min_length=1, description="The customer's own words")
    kind: Literal["service", "product", "any"] = "any"


class GetPrice(Input):
    """The current price of one item, and the visit fee for a service."""

    kind: Literal["service", "product"]
    id: int


class CheckSlots(Input):
    """Free times on a day. If that day is full, it returns the next day that has free times. \
The app shows them to the customer as buttons."""

    service_id: int
    area: str
    date: date


class CheckStock(Input):
    """Is there enough stock of a product?"""

    product_id: int
    quantity: int = Field(ge=1)


class DraftCustomer(Input):
    name: str | None = None
    phone: str | None = Field(None, description="Exactly as the customer wrote it")
    area: str | None = Field(None, description="One of the areas we visit, if the address is in one")
    address: str | None = Field(None, description="The full address")


class DraftBooking(Input):
    service_id: int
    start_at: str | None = Field(None, description="Such as 2026-12-24T15:00:00+05:00. Null until a time is chosen")
    problem: str = Field("", description="Brand, size and fault, in a few words")


class DraftItem(Input):
    product_id: int
    quantity: int = 1


class CreateDraft(Input):
    """Save the whole request so far. Replaces the open draft. Returns it with the total and what is still missing. \
It does not confirm anything."""

    customer: DraftCustomer
    booking: DraftBooking | None = Field(None, description="Null for an order without a visit")
    order_items: list[DraftItem] = []


class HandToPerson(Input):
    """Give the chat to a person. You stop replying after this."""

    reason: Literal["unclear", "customer_asked", "unusual_request"]


def _search_catalog(db: Session, chat: Chat, args: SearchCatalog):
    return catalogue.search(db, args.query, args.kind)


def _get_price(db: Session, chat: Chat, args: GetPrice):
    return catalogue.get_price(db, args.kind, args.id)


def _check_slots(db: Session, chat: Chat, args: CheckSlots):
    return slots.next_free_slots(db, args.service_id, args.area, args.date)


def _check_stock(db: Session, chat: Chat, args: CheckStock):
    return stock.check(db, args.product_id, args.quantity)


def _create_draft(db: Session, chat: Chat, args: CreateDraft):
    draft = args.model_dump()
    problems = checks.draft_problems(draft, requests.open_draft(db, chat.id), chat.said, times.now().date())
    if problems:
        raise ApiError("invalid_input", " ".join([*problems, "Nothing was saved. Correct it, or ask the customer."]))
    return requests.save_draft(db, chat.id, draft)


def _hand_to_person(db: Session, chat: Chat, args: HandToPerson):
    conversations.hand_over(db, chat.id, args.reason)
    return {"state": "handed_over"}


TOOLS: dict[str, tuple[Callable, type[Input]]] = {
    "search_catalog": (_search_catalog, SearchCatalog),
    "get_price": (_get_price, GetPrice),
    "check_slots": (_check_slots, CheckSlots),
    "check_stock": (_check_stock, CheckStock),
    "create_draft": (_create_draft, CreateDraft),
    "hand_to_person": (_hand_to_person, HandToPerson),
}


def descriptions() -> list[dict]:
    """What the AI is told about each tool."""
    return [
        {"name": name, "description": model.__doc__, "parameters": model.model_json_schema()}
        for name, (_, model) in TOOLS.items()
    ]


def _fail(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def run(db: Session, chat: Chat, name: str, args: dict) -> tuple[dict, ToolLog]:
    """Run one tool. A mistake by the AI is an error it can read, not a crash. The caller saves the log."""
    started = time.perf_counter()
    try:
        if name not in TOOLS:
            result = _fail("not_found", f"There is no tool called {name}.")
        else:
            function, model = TOOLS[name]
            result = {"ok": True, "data": function(db, chat, model.model_validate(args))}
    except ValidationError as problem:
        wrong = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in problem.errors())
        result = _fail("invalid_input", wrong)
    except ApiError as problem:
        result = _fail(problem.code, problem.message)
    duration_ms = round((time.perf_counter() - started) * 1000)
    return result, ToolLog(conversation_id=chat.id, tool=name, input=args, result=result, duration_ms=duration_ms)
