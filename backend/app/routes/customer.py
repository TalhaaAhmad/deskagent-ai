"""Endpoints the customer's chat and the backup form use. See docs/API.md, section 4."""

import json
import logging
from collections.abc import Callable, Iterator
from queue import SimpleQueue
from threading import Thread
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.agent import chat
from app.config import settings
from app.db.connection import get_db
from app.errors import ApiError, body_of
from app.llm import get_llm
from app.llm.base import LLM
from app.schemas import Catalogue, ChatReply, Confirmed, Conversation, HandedOver, NewConversation
from app.services import catalogue, conversations

log = logging.getLogger("deskagent")
router = APIRouter(prefix="/api", tags=["customer"])

Db = Annotated[Session, Depends(get_db)]
Token = Annotated[str | None, Header(alias="X-Chat-Token")]


def open_chat(id: int, db: Db, token: Token = None) -> int:
    """The chat's id, once the token is right."""
    return conversations.check_token(db, id, token)


ChatId = Annotated[int, Depends(open_chat)]


class StartChat(BaseModel):
    channel: Literal["web", "form"] = "web"


class ChooseSlot(BaseModel):
    type: Literal["choose_slot"]
    start_at: str


Detail = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CustomerDetails(BaseModel):
    name: Detail
    phone: Detail
    area: Detail
    address: Detail


class Details(BaseModel):
    type: Literal["details"]
    customer: CustomerDetails
    problem: str = Field("", max_length=200)


class SetQuantity(BaseModel):
    type: Literal["set_quantity"]
    product_id: int
    quantity: int = Field(ge=0, le=50)


class Tap(BaseModel):
    type: Literal["change_time", "to_person"]


class SendMessage(BaseModel):
    client_message_id: str = Field(min_length=8, max_length=64)
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=settings.max_message_chars)
    ]
    action: Annotated[ChooseSlot | Details | SetQuantity | Tap, Field(discriminator="type")] | None = None


class ConfirmDraft(BaseModel):
    version: int


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "ai_mode": settings.ai_mode}


@router.get("/catalogue")
def list_catalogue(db: Db) -> Catalogue:
    return catalogue.for_customers(db)


@router.post("/conversations", status_code=201)
def start_chat(body: StartChat, db: Db) -> NewConversation:
    return conversations.start(db, body.channel)


@router.get("/conversations/{id}")
def load_chat(chat_id: ChatId, db: Db, after: Annotated[int, Query(ge=0)] = 0) -> Conversation:
    return conversations.load(db, chat_id, after)


@router.post("/conversations/{id}/messages")
def send_message(chat_id: ChatId, body: SendMessage, db: Db, llm: Annotated[LLM, Depends(get_llm)]) -> ChatReply:
    return chat.reply(
        db, llm, chat_id, body.client_message_id, body.text, body.action and body.action.model_dump()
    )


def _lines(work: Callable[[Callable[[str], None]], dict]) -> Iterator[str]:
    """One JSON object on each line: {"step": ...} while the AI works, then {"reply": ...} or {"error": ...}.

    The work goes on when the customer closes the page, so its answer is saved for when they come back.
    """
    lines = SimpleQueue()

    def run():
        try:
            reply = work(lambda step: lines.put({"step": step}))
            lines.put({"reply": ChatReply.model_validate(reply).model_dump()})
        except ApiError as problem:
            lines.put({"status": problem.status, **body_of(problem)})
        except Exception:
            log.exception("Unexpected error while answering a message")
            problem = ApiError("server_error", "Something went wrong. Please try again.")
            lines.put({"status": problem.status, **body_of(problem)})
        lines.put(None)

    Thread(target=run, daemon=True).start()
    while (line := lines.get()) is not None:
        yield json.dumps(line, ensure_ascii=False) + "\n"


@router.post("/conversations/{id}/messages/live")
def send_message_live(
    chat_id: ChatId, body: SendMessage, db: Db, llm: Annotated[LLM, Depends(get_llm)]
) -> StreamingResponse:
    """The same as sending a message, but it also says what the AI is doing meanwhile."""
    engine = db.get_bind()

    def work(on_step):
        with Session(engine) as own:
            action = body.action and body.action.model_dump()
            return chat.reply(own, llm, chat_id, body.client_message_id, body.text, action, on_step)

    # no-transform: nothing on the way may hold the lines back to compress them
    headers = {"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"}
    return StreamingResponse(_lines(work), media_type="application/x-ndjson", headers=headers)


@router.post("/conversations/{id}/handover")
def ask_for_person(chat_id: ChatId, db: Db) -> HandedOver:
    return conversations.ask_for_person(db, chat_id)


@router.post("/drafts/{id}/confirm")
def confirm_draft(id: int, body: ConfirmDraft, db: Db, token: Token = None) -> Confirmed:
    return conversations.confirm_draft(db, id, body.version, token)


@router.post("/changes/{id}/confirm")
def confirm_change(id: int, db: Db, token: Token = None) -> Confirmed:
    return conversations.confirm_change(db, id, token)
