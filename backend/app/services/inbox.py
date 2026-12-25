"""The owner's side of the chats: the list, taking one over, replying, and giving it back to the AI."""

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app import times
from app.db.connection import transaction
from app.db.models import Conversation, Customer, Message
from app.errors import ApiError
from app.services import conversations, requests

# A booking was made and nobody wrote after it.
SHOWN_STATUS = case(
    ((Conversation.status == "ai") & (Conversation.state == "confirmed"), "finished"), else_=Conversation.status
).label("shown_status")


def _chats():
    """Chats in which the customer wrote something. Opening the website alone also starts a chat."""
    last = (
        select(Message.conversation_id, Message.text, Message.created_at)
        .where(Message.sender == "customer")
        .ext(distinct_on(Message.conversation_id))
        .order_by(Message.conversation_id, Message.id.desc())
        .subquery()
    )
    query = (
        select(Conversation, Customer, last.c.text, last.c.created_at, SHOWN_STATUS)
        .join(last, last.c.conversation_id == Conversation.id)
        .outerjoin(Customer, Customer.id == Conversation.customer_id)
    )
    return query, last


def _row(row) -> dict:
    waiting = row.Conversation.status == "waiting"
    return {
        "id": row.Conversation.id,
        "customer_name": row.Customer and row.Customer.name,
        "last_message": row.text,
        "last_message_at": times.to_api(row.created_at),
        "status": row.shown_status,
        "handover_reason": row.Conversation.handover_reason,
        "handover_summary": row.Conversation.handover_summary,
        "waiting_since": times.to_api(row.Conversation.handed_over_at) if waiting else None,
    }


def list_chats(db: Session, limit: int = 50, offset: int = 0) -> dict:
    """Waiting chats first, with danger at the top and then whoever waits longest. The rest by newest message."""
    query, last = _chats()
    waiting = Conversation.status == "waiting"
    order = [
        case((waiting, 0), (Conversation.status == "person", 1), else_=2),
        case((waiting & (Conversation.handover_reason == "danger"), 0), else_=1),
        case((waiting, Conversation.handed_over_at)),
        last.c.created_at.desc(),
        Conversation.id.desc(),
    ]
    total, waiting_now = db.execute(
        select(func.count(), func.count().filter(waiting))
        .select_from(Conversation)
        .join(last, last.c.conversation_id == Conversation.id)
    ).one()
    rows = db.execute(query.order_by(*order).limit(limit).offset(offset))
    return {"items": [_row(row) for row in rows], "total": total, "waiting": waiting_now}


def waiting(db: Session) -> list[dict]:
    """Chats that need a person, danger first. All of them come first in the list."""
    return [chat for chat in list_chats(db)["items"] if chat["status"] == "waiting"]


def _find(db: Session, conversation_id: int):
    query, _ = _chats()
    row = db.execute(
        query.where(Conversation.id == conversation_id), execution_options={"populate_existing": True}
    ).one_or_none()
    if row is None:
        raise ApiError("not_found", "This chat doesn't exist.")
    return row


def get_chat(db: Session, conversation_id: int, after: int = 0) -> dict:
    row = _find(db, conversation_id)
    customer = row.Customer
    return {
        **_row(row),
        "customer": {detail: getattr(customer, detail, None) for detail in requests.DETAILS},
        "messages": conversations.messages(db, conversation_id, after),
        "requests": requests.of_customer(db, conversation_id, customer and customer.phone),
    }


def keep_prepared(db: Session, conversation_id: int, prepared: dict | None) -> None:
    """What the owner's AI suggests for this chat, until the owner approves it, drops it or answers."""
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        if chat and (prepared is None or chat.status in ("waiting", "person")):
            chat.prepared = prepared


def list_prepared(db: Session) -> list[dict]:
    query, last = _chats()
    waits = Conversation.status.in_(["waiting", "person"]) & Conversation.prepared.is_not(None)
    rows = db.execute(query.where(waits).order_by(last.c.created_at.desc()).limit(20))
    return [
        {"conversation_id": row.Conversation.id, "customer_name": row.Customer and row.Customer.name}
        | {"last_message": row.text, **row.Conversation.prepared}
        for row in rows
    ]


def take_over(db: Session, conversation_id: int) -> dict:
    """The AI stays silent from now on, also if it was about to answer. Safe to call twice."""
    _find(db, conversation_id)
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        chat.status, chat.state = "person", "handed_over"
    return _row(_find(db, conversation_id))


def give_back(db: Session, conversation_id: int, note: str | None = None) -> dict:
    """The AI answers the customer's next message, and the customer's screen goes on where it was.
    note is what the owner wants it to do."""
    _find(db, conversation_id)
    state = conversations.screen(db, requests.open_draft(db, conversation_id))["state"]
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        if chat.status not in ("waiting", "person"):
            raise ApiError("not_allowed_now", "The AI already has this chat.")
        chat.status, chat.state = "ai", state
        chat.handover_reason = chat.handover_summary = chat.handed_over_at = chat.prepared = None
        chat.owner_note = note
    return _row(_find(db, conversation_id))


def reply(db: Session, conversation_id: int, text: str) -> dict:
    """Write to the customer as a person. Only after take_over, so the AI can't answer at the same time."""
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        if chat is None:
            raise ApiError("not_found", "This chat doesn't exist.")
        if chat.status != "person":
            raise ApiError("not_allowed_now", "Take over the chat before you reply.")
        chat.prepared = None  # it was for the message before
        message = Message(conversation_id=conversation_id, sender="person", text=text)
        db.add(message)
        db.flush()
        sent = conversations.message_shape(message)
    return sent
