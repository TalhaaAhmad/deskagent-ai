"""Endpoints the customer's chat uses. See docs/API.md, section 4."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app import voice
from app.agent import chat, owner
from app.config import settings
from app.db.connection import get_db
from app.llm import get_llm
from app.llm.base import LLM
from app.routes import live, recording as sounds
from app.routes.recording import Speaker
from app.schemas import Catalogue, ChatReply, Confirmed, Conversation, Days, HandedOver, NewConversation, Recorded
from app.services import catalogue, conversations, recordings, reference, slots

router = APIRouter(prefix="/api", tags=["customer"])

Db = Annotated[Session, Depends(get_db)]
Token = Annotated[str | None, Header(alias="X-Chat-Token")]


def open_chat(id: int, db: Db, token: Token = None) -> int:
    """The chat's id, once the token is right."""
    return conversations.check_token(db, id, token)


ChatId = Annotated[int, Depends(open_chat)]


class StartChat(BaseModel):
    """form: the chat was opened to book without the AI."""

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


class Item(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=50)


class ChooseProducts(BaseModel):
    type: Literal["choose_products"]
    items: list[Item] = Field(min_length=1, max_length=30)


class ChooseService(BaseModel):
    type: Literal["choose_service"]
    service_id: int


class Tap(BaseModel):
    """show_...: what we do and sell, also while the AI is down. change_...: show that part again.
    keep: leave the booking as it is."""

    type: Literal[
        "show_services", "show_products", "change_time", "change_details", "change_products", "keep", "to_person"
    ]


class SendMessage(BaseModel):
    client_message_id: str = Field(min_length=8, max_length=64)
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=settings.max_message_chars)
    ]
    action: Annotated[
        ChooseSlot | Details | ChooseProducts | ChooseService | SetQuantity | Tap, Field(discriminator="type")] | None = None
    recording_id: int | None = None  # a voice message. Its words then come from the recording, not from text


class ConfirmDraft(BaseModel):
    version: int


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "ai_mode": settings.ai_mode, "voice": voice.available()}


@router.get("/catalogue")
def list_catalogue(db: Db) -> Catalogue:
    return catalogue.for_customers(db)


@router.post("/conversations", status_code=201)
def start_chat(body: StartChat, db: Db) -> NewConversation:
    return conversations.start(db, body.channel)


@router.get("/conversations/{id}")
def load_chat(chat_id: ChatId, db: Db, after: Annotated[int, Query(ge=0)] = 0) -> Conversation:
    return conversations.load(db, chat_id, after)


def _prepare_for_owner(db: Session, llm: LLM, conversation_id: int, answered: dict) -> None:
    """When a person has to look at the chat, the owner's AI already works out the next step for them to check."""
    if answered["state"] == "handed_over" and settings.ai_mode == "live":
        owner.prepare_later(db.get_bind(), llm, conversation_id)


def _words(db: Session, chat_id: int, body: SendMessage) -> dict:
    """What chat.reply needs to know about the message itself."""
    if body.recording_id is None:
        return {"text": body.text, "action": body.action and body.action.model_dump()}
    said = recordings.words(db, chat_id, body.recording_id, body.client_message_id)
    return {"text": said, "recording_id": body.recording_id}


@router.post("/conversations/{id}/messages")
def send_message(chat_id: ChatId, body: SendMessage, db: Db, llm: Annotated[LLM, Depends(get_llm)]) -> ChatReply:
    answered = chat.reply(db, llm, chat_id, body.client_message_id, **_words(db, chat_id, body))
    _prepare_for_owner(db, llm, chat_id, answered)
    return answered


@router.post("/conversations/{id}/messages/live")
def send_message_live(
    chat_id: ChatId, body: SendMessage, db: Db, llm: Annotated[LLM, Depends(get_llm)]
) -> StreamingResponse:
    """The same as sending a message, but it also says what the AI is doing meanwhile."""
    words = _words(db, chat_id, body)

    def work(own: Session, on_step) -> dict:
        answered = chat.reply(own, llm, chat_id, body.client_message_id, on_step=on_step, **words)
        _prepare_for_owner(own, llm, chat_id, answered)
        return answered

    return live.stream(db.get_bind(), ChatReply, work)


@router.post("/conversations/{id}/voice")
def record(
    chat_id: ChatId, recording: sounds.Recorded, speaker: Speaker, db: Db, llm: Annotated[LLM, Depends(get_llm)]
) -> Recorded:
    """Keep a recording and write down what was said. It is in the chat once a message sends its recording_id."""
    heard = voice.listen(speaker, llm, reference.get(db), recording, "customer", f"chat {chat_id}")
    return {**heard, "recording_id": recordings.keep(db, chat_id, recording.sound, recording.kind, heard["text"])}


@router.get("/conversations/{id}/messages/{message_id}/sound")
def play(chat_id: ChatId, message_id: int, db: Db, speaker: Speaker) -> Response:
    return sounds.of_message(db, speaker, chat_id, message_id, "customer")


@router.post("/conversations/{id}/handover")
def ask_for_person(chat_id: ChatId, db: Db, llm: Annotated[LLM, Depends(get_llm)]) -> HandedOver:
    handed_over = conversations.ask_for_person(db, chat_id)
    _prepare_for_owner(db, llm, chat_id, handed_over)
    return handed_over


@router.get("/slots")
def list_slots(
    db: Db,
    service_id: int,
    area: Annotated[str | None, Query(min_length=1, max_length=60)] = None,
    day: Annotated[date | None, Query(alias="date")] = None,
) -> Days:
    return {"days": slots.next_free_days(db, service_id, area, day)}


@router.post("/drafts/{id}/confirm")
def confirm_draft(id: int, body: ConfirmDraft, db: Db, token: Token = None) -> Confirmed:
    return conversations.confirm_draft(db, id, body.version, token)


class ConfirmChange(BaseModel):
    """The new time, when the customer chooses it with the same button."""

    start_at: str | None = Field(None, max_length=40)


@router.post("/changes/{id}/confirm")
def confirm_change(id: int, db: Db, body: ConfirmChange | None = None, token: Token = None) -> Confirmed:
    return conversations.confirm_change(db, id, token, body and body.start_at)
