"""Chats: starting, loading, messages, handing over, and what the customer's screen shows."""

import hashlib
import hmac
import secrets
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import times
from app.db.connection import transaction
from app.db.models import Conversation, Message
from app.errors import ApiError
from app.services import requests, slots

GREETING = "Assalam o alaikum. Aap ko kya chahiye?"
HANDED_OVER = "Hamari team aap se rabta karegi."


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def message_shape(message: Message) -> dict:
    return {
        "id": message.id,
        "sender": message.sender,
        "text": message.text,
        "created_at": times.to_api(message.created_at),
    }


def _add(db: Session, conversation_id: int, sender: str, text: str) -> dict:
    message = Message(conversation_id=conversation_id, sender=sender, text=text)
    db.add(message)
    db.flush()
    return message_shape(message)


# Opening a chat


def start(db: Session, channel: str) -> dict:
    """The token is returned once. Only its hash is stored."""
    token = secrets.token_urlsafe(32)
    with transaction(db):
        chat = Conversation(channel=channel, token_hash=_hash(token))
        db.add(chat)
        db.flush()
        greeting = _add(db, chat.id, "ai", GREETING)
        started = {"id": chat.id, "token": token, "state": "collecting", "messages": [greeting]}
    return started


def check_token(db: Session, conversation_id: int, token: str | None) -> int:
    """A wrong token looks the same as a chat that doesn't exist."""
    saved = db.scalar(select(Conversation.token_hash).where(Conversation.id == conversation_id))
    if saved is None or not hmac.compare_digest(saved, _hash(token or "")):
        raise ApiError("not_found", "This chat doesn't exist.")
    return conversation_id


def messages(db: Session, conversation_id: int, after: int = 0) -> list[dict]:
    rows = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id, Message.id > after).order_by(Message.id)
    )
    return [message_shape(row) for row in rows]


def load(db: Session, conversation_id: int, after: int = 0) -> dict:
    state = db.scalar(select(Conversation.state).where(Conversation.id == conversation_id))
    return {
        "id": conversation_id,
        "messages": messages(db, conversation_id, after),
        **_screen(db, conversation_id, state, _offered_day(db, conversation_id)),
        "request": requests.latest_request(db, conversation_id),
    }


# What the screen shows

WITHOUT_DRAFT = ("confirmed", "handed_over")


def _screen(db: Session, conversation_id: int, state: str, day: date | None = None) -> dict:
    """Fill in what this state needs."""
    draft = None if state in WITHOUT_DRAFT else requests.open_draft(db, conversation_id)
    days = []
    if state == "choosing_slot" and draft and draft["booking"]:
        days = slots.next_free_days(db, draft["booking"]["service_id"], draft["customer"]["area"], day)
    return {"state": state, "days": days, "draft": draft, "change": None}


def _offered_day(db: Session, conversation_id: int) -> date | None:
    """The first day the customer saw last, so a refresh shows the same days."""
    seen = db.scalar(
        select(Message.response)
        .where(Message.conversation_id == conversation_id, Message.response.is_not(None))
        .order_by(Message.id.desc())
        .limit(1)
    )
    offered = (seen or {}).get("days")
    return date.fromisoformat(offered[0]["date"]) if offered else None


def next_screen(db: Session, conversation_id: int, day: date | None = None, asked_times: bool = False) -> dict:
    """Work out the new state from the draft. asked_times: the customer wants to see free times."""
    draft = requests.open_draft(db, conversation_id)
    if draft and draft["booking"] and draft["customer"]["area"]:
        if asked_times or draft["missing"] == ["start_at"]:
            days = slots.next_free_days(db, draft["booking"]["service_id"], draft["customer"]["area"], day)
            if days:
                return {"state": "choosing_slot", "days": days, "draft": draft, "change": None}
    ready = draft is not None and not draft["missing"]
    return {"state": "reviewing" if ready else "collecting", "days": [], "draft": draft, "change": None}


# Messages from the customer


def handled_by(db: Session, conversation_id: int) -> str:
    """ai, waiting (for a person), person or finished."""
    return db.scalar(
        select(Conversation.status)
        .where(Conversation.id == conversation_id)
        .execution_options(populate_existing=True)
    )


def last_reply_asks(db: Session, conversation_id: int) -> bool:
    """Does the AI's last message contain a question?"""
    last = db.scalar(
        select(Message.text)
        .where(Message.conversation_id == conversation_id, Message.sender == "ai")
        .order_by(Message.id.desc())
        .limit(1)
    )
    return bool(last) and ("?" in last or "؟" in last)


def receive(db: Session, conversation_id: int, client_message_id: str, text: str, limit: int | None) -> dict | None:
    """Save the customer's message. Returns the first reply when this message was already answered.

    limit is how many messages a customer may send in an hour. None means no limit.
    """
    row = db.execute(
        select(Message.id, Message.response).where(
            Message.conversation_id == conversation_id, Message.client_message_id == client_message_id
        )
    ).one_or_none()
    if row:
        return row.response
    if limit is not None:
        recent = db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.conversation_id == conversation_id, Message.sender == "customer")
            .where(Message.created_at > func.now() - timedelta(hours=1))
        )
        if recent >= limit:
            raise ApiError("too_many_requests", "Bohat zyada messages. Thori der baad dobara koshish karein.")
    with transaction(db):
        db.add(
            Message(
                conversation_id=conversation_id, sender="customer", text=text, client_message_id=client_message_id
            )
        )
    return None


def answer(db: Session, conversation_id: int, client_message_id: str, text: str | None, screen: dict) -> dict:
    """Save the reply and the new state together, and keep the whole answer for a repeated message.

    If a person took the chat over while the AI was thinking, the AI's words are dropped.
    """
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        if chat.status != "ai" and screen["state"] != "handed_over":
            text, screen = None, _screen(db, conversation_id, "handed_over")
        reply = _add(db, conversation_id, "ai", text) if text else None
        chat.state = screen["state"]
        body = {"message": reply, **screen}
        sent = db.scalar(
            select(Message).where(
                Message.conversation_id == conversation_id, Message.client_message_id == client_message_id
            )
        )
        sent.response = body
    return body


# Handing over to a person


def hand_over(db: Session, conversation_id: int, reason: str) -> None:
    """The AI stops replying until the owner gives the chat back. Danger is never replaced by a milder reason."""
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        if chat.status == "ai":
            chat.status, chat.handed_over_at, chat.handover_reason = "waiting", times.now(), reason
        elif reason == "danger":
            chat.handover_reason = reason
        chat.state = "handed_over"


def ask_for_person(db: Session, conversation_id: int) -> dict:
    """The Talk to a person button. Pressing it twice does nothing extra."""
    last = db.scalar(
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.sender == "system", Message.text == HANDED_OVER)
        .order_by(Message.id.desc())
        .limit(1)
    )
    if last is None or handled_by(db, conversation_id) == "ai":
        hand_over(db, conversation_id, "customer_asked")
        with transaction(db):
            shape = _add(db, conversation_id, "system", HANDED_OVER)
    else:
        shape = message_shape(last)
    return {"message": shape, "state": "handed_over"}


# The Confirm button

FIXABLE = ("draft_changed", "draft_incomplete", "price_changed", "slot_taken", "out_of_stock")


def confirm_draft(db: Session, draft_id: int, version: int, token: str | None) -> dict:
    conversation_id = requests.conversation_of(db, draft_id)
    check_token(db, conversation_id, token)
    if handled_by(db, conversation_id) != "ai":
        raise ApiError("not_allowed_now", "Hamari team is chat ko dekh rahi hai. Woh aap se rabta karegi.")
    try:
        request = requests.confirm(db, draft_id, version)
    except ApiError as problem:
        if problem.code in FIXABLE:
            problem.extra = _after_failure(db, conversation_id, problem)
        raise
    message = db.scalar(
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.sender == "system")
        .where(Message.text.contains(f" {request['reference']} "))
        .order_by(Message.id)
        .limit(1)
    )
    return {"message": message_shape(message), "state": "confirmed", "request": request}


def _after_failure(db: Session, conversation_id: int, problem: ApiError) -> dict:
    """Nothing was confirmed. Fix the draft and tell the customer, and the AI, what happened."""
    before = requests.open_draft(db, conversation_id)
    day = None
    if before and before["booking"] and before["booking"]["start_at"]:
        day = times.from_api(before["booking"]["start_at"]).date()
    try:
        requests.repair_draft(db, conversation_id, problem.code)
        screen = next_screen(db, conversation_id, day)
    except ApiError:  # for example, the service was paused
        screen = {"state": "collecting", "days": [], "draft": None}
    with transaction(db):
        db.get(Conversation, conversation_id).state = screen["state"]
        if problem.code in ("price_changed", "slot_taken", "out_of_stock"):
            _add(db, conversation_id, "system", problem.message)
    return {"state": screen["state"], "days": screen["days"], "draft": screen["draft"]}
