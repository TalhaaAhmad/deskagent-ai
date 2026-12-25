"""Endpoints the customer's chat and the backup form use. See docs/API.md, section 4."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.agent import chat
from app.config import settings
from app.db.connection import get_db
from app.llm import get_llm
from app.llm.base import LLM
from app.routes import live
from app.schemas import Catalogue, ChatReply, Confirmed, Conversation, Days, Draft, HandedOver, NewConversation
from app.services import catalogue, conversations, slots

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


class FormItem(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=50)


class ChooseProducts(BaseModel):
    type: Literal["choose_products"]
    items: list[FormItem] = Field(min_length=1, max_length=30)


class Tap(BaseModel):
    """change_...: show that part again. keep: leave the booking as it is."""

    type: Literal["change_time", "change_details", "change_products", "keep", "to_person"]


class SendMessage(BaseModel):
    client_message_id: str = Field(min_length=8, max_length=64)
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=settings.max_message_chars)
    ]
    action: Annotated[ChooseSlot | Details | ChooseProducts | SetQuantity | Tap, Field(discriminator="type")] | None = None


class FormBooking(BaseModel):
    service_id: int
    start_at: str = Field(min_length=1, max_length=40)
    problem: str = Field("", max_length=200)


class Form(BaseModel):
    customer: CustomerDetails
    booking: FormBooking | None = None
    order_items: list[FormItem] = Field([], max_length=30)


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


@router.post("/conversations/{id}/messages/live")
def send_message_live(
    chat_id: ChatId, body: SendMessage, db: Db, llm: Annotated[LLM, Depends(get_llm)]
) -> StreamingResponse:
    """The same as sending a message, but it also says what the AI is doing meanwhile."""
    action = body.action and body.action.model_dump()

    def work(own: Session, on_step) -> dict:
        return chat.reply(own, llm, chat_id, body.client_message_id, body.text, action, on_step)

    return live.stream(db.get_bind(), ChatReply, work)


@router.post("/conversations/{id}/handover")
def ask_for_person(chat_id: ChatId, db: Db) -> HandedOver:
    return conversations.ask_for_person(db, chat_id)


@router.get("/slots")
def list_slots(
    db: Db,
    service_id: int,
    area: Annotated[str | None, Query(min_length=1, max_length=60)] = None,
    day: Annotated[date | None, Query(alias="date")] = None,
) -> Days:
    return {"days": slots.next_free_days(db, service_id, area, day)}


@router.post("/conversations/{id}/drafts", status_code=201)
def fill_form(chat_id: ChatId, body: Form, db: Db) -> Draft:
    return conversations.fill_form(db, chat_id, body.model_dump(), settings.rate_limit_per_hour)


@router.post("/drafts/{id}/confirm")
def confirm_draft(id: int, body: ConfirmDraft, db: Db, token: Token = None) -> Confirmed:
    return conversations.confirm_draft(db, id, body.version, token)


class ConfirmChange(BaseModel):
    """The new time, when the customer chooses it with the same button."""

    start_at: str | None = Field(None, max_length=40)


@router.post("/changes/{id}/confirm")
def confirm_change(id: int, db: Db, body: ConfirmChange | None = None, token: Token = None) -> Confirmed:
    return conversations.confirm_change(db, id, token, body and body.start_at)
