"""What the owner does every day: Today, requests, chats and the assistant. See docs/API.md, sections 5 and 8.

The catalogue and the schedule are in owner_setup.py.
"""

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from app import times
from app.agent import owner
from app.config import settings
from app.db.connection import get_db
from app.llm import get_llm
from app.llm.base import LLM
from app.routes import live
from app.routes.auth import signed_in
from app.schemas import (
    AssistantReply,
    ChatList,
    ChatRow,
    Message,
    OwnerChat,
    Request,
    RequestList,
    TechnicianNames,
    Today,
)
from app.services import inbox, requests, slots, today

# Nobody gets past this line without signing in.
router = APIRouter(prefix="/api/owner", tags=["owner"], dependencies=[Depends(signed_in)])

Db = Annotated[Session, Depends(get_db)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/today")
def get_today(db: Db, day: Annotated[date | None, Query(alias="date")] = None) -> Today:
    return today.get(db, day)


@router.get("/requests")
def list_requests(
    db: Db,
    step: Literal["you", "assign", "pack", "finish", "done"] | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> RequestList:
    return requests.list_requests(db, step, search, limit, offset)


@router.get("/requests/{id}")
def get_request(id: int, db: Db) -> Request:
    return requests.get_request(db, id)


@router.get("/requests/{id}/technicians")
def free_technicians(id: int, db: Db) -> TechnicianNames:
    return {"items": slots.free_technicians(db, id)}


class Assign(BaseModel):
    technician_id: int | None
    version: int


@router.put("/requests/{id}/technician")
def assign(id: int, body: Assign, db: Db) -> Request:
    return requests.assign(db, id, body.technician_id, body.version)


class Version(BaseModel):
    version: int


class SetStatus(Version):
    status: Literal["completed", "cancelled"]


class Quantity(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=requests.MAX_QUANTITY)


class EditRequest(Version):
    """Only what is sent is changed. Any other field is refused, so nobody can send a price or a total."""

    model_config = ConfigDict(extra="forbid")

    start_at: datetime = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] = None
    phone: str = Field(None, max_length=30)
    problem: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = None
    order_items: list[Quantity] = Field(None, max_length=30)


@router.patch("/requests/{id}")
def edit_request(id: int, body: EditRequest, db: Db) -> Request:
    changes = body.model_dump(exclude_unset=True, exclude={"version"})
    if "start_at" in changes:
        changes["start_at"] = times.local(changes["start_at"])
    return requests.edit(db, id, body.version, changes)


@router.post("/requests/{id}/pack")
def pack(id: int, body: Version, db: Db) -> Request:
    return requests.pack(db, id, body.version)


@router.post("/requests/{id}/status")
def set_status(id: int, body: SetStatus, db: Db) -> Request:
    return requests.set_status(db, id, body.status, body.version)


@router.get("/conversations")
def list_chats(db: Db, limit: Limit = 50, offset: Offset = 0) -> ChatList:
    return inbox.list_chats(db, limit, offset)


@router.get("/conversations/{id}")
def get_chat(id: int, db: Db, after: Offset = 0) -> OwnerChat:
    return inbox.get_chat(db, id, after)


@router.post("/conversations/{id}/take-over")
def take_over(id: int, db: Db) -> ChatRow:
    return inbox.take_over(db, id)


@router.post("/conversations/{id}/give-back")
def give_back(id: int, db: Db) -> ChatRow:
    return inbox.give_back(db, id)


class Reply(BaseModel):
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=settings.max_message_chars)
    ]


@router.post("/conversations/{id}/messages", status_code=201)
def reply(id: int, body: Reply, db: Db) -> Message:
    return inbox.reply(db, id, body.text)


class AssistantMessage(BaseModel):
    sender: Literal["owner", "ai", "app"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class AskAssistant(BaseModel):
    """The conversation so far. The newest message comes last, and is the owner's."""

    messages: list[AssistantMessage] = Field(min_length=1, max_length=100)


@router.post("/assistant/live")
def ask_assistant(body: AskAssistant, db: Db, llm: Annotated[LLM, Depends(get_llm)]) -> StreamingResponse:
    messages = [message.model_dump() for message in body.messages]
    return live.stream(db.get_bind(), AssistantReply, lambda own, on_step: owner.reply(own, llm, messages, on_step))
