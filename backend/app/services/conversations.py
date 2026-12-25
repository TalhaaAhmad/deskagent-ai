"""Chats: starting, loading, messages, handing over, and what the customer's screen shows."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import case, exists, func, insert, select, update
from sqlalchemy.orm import Session

from app import times
from app.db.connection import transaction
from app.db.models import Conversation, Message, Request, ToolLog
from app.errors import ApiError
from app.services import changes, requests, slots

GREETING = "Assalam o alaikum. Aap ko kya chahiye?"
HANDED_OVER = "Hamari team aap se rabta karegi."
KEPT = 200  # messages read for one reply. The newest ones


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
        **_saved_screen(db, conversation_id, state),
        "request": requests.latest_request(db, conversation_id),
    }


# What the screen shows


def _show(state: str, draft: dict | None, days=(), change: dict | None = None, suggestions=(), form=False) -> dict:
    return {
        "state": state,
        "days": list(days),
        "draft": draft,
        "change": change,
        "suggestions": list(suggestions),
        "form": form,
    }


def _days_for(db: Session, draft: dict | None, day: date | None = None) -> list[dict]:
    """Free times for the visit in this draft. Empty when there is no visit, or no area yet."""
    if not draft or not draft["booking"] or not draft["customer"]["area"]:
        return []
    return slots.next_free_days(db, draft["booking"]["service_id"], draft["customer"]["area"], day)


def screen(
    db: Session,
    draft: dict | None,
    show: str | None = None,
    days: list[dict] | None = None,
    change: dict | None = None,
    suggestions: list[str] = (),
) -> dict:
    """What the customer sees next. show is the AI's choice. Without it, the draft decides."""
    if show is None:
        complete = draft is not None and not draft["missing"]
        only_time = draft is not None and draft["missing"] == ["start_at"]
        show = "times" if days or only_time else "summary" if complete else "nothing"
    if show == "times":
        found = days or _days_for(db, draft)
        return _show("choosing_slot" if found else "collecting", draft, found, suggestions=() if found else suggestions)
    if show == "summary":
        return _show("reviewing", draft)
    if show == "change":
        return _show("reviewing_change", draft, change=change)
    return _show("collecting", draft, suggestions=suggestions, form=show == "details_form")


def _saved_screen(db: Session, conversation_id: int, state: str) -> dict:
    """The same screen again, after a refresh."""
    if state in ("confirmed", "handed_over"):
        return _show(state, None)
    draft = requests.open_draft(db, conversation_id)
    if state == "reviewing_change":
        change = changes.open_change(db, conversation_id)
        return _show(state if change else "collecting", draft, change=change)
    last = _last_answer(db, conversation_id)
    if state == "choosing_slot":
        shown = last.get("days") or []
        first = date.fromisoformat(shown[0]["date"]) if shown else None
        # Without a draft, the times are for a booking that moves. They are checked again when one is chosen.
        return _show(state, draft, _days_for(db, draft, first) or shown)
    if state == "collecting" and last.get("state") == state:
        return _show(state, draft, suggestions=last.get("suggestions", ()), form=last.get("form", False))
    return _show(state, draft)


def _last_answer(db: Session, conversation_id: int) -> dict:
    """What the customer's newest message was answered with."""
    return (
        db.scalar(
            select(Message.response)
            .where(Message.conversation_id == conversation_id, Message.response.is_not(None))
            .order_by(Message.id.desc())
            .limit(1)
        )
        or {}
    )


# Messages from the customer


def handled_by(db: Session, conversation_id: int) -> str:
    """ai, waiting (for a person), person or finished."""
    return db.scalar(
        select(Conversation.status)
        .where(Conversation.id == conversation_id)
        .execution_options(populate_existing=True)
    )


@dataclass
class Turn:
    """Everything needed to answer one message, read in two trips to the database."""

    status: str
    state: str
    has_draft: bool
    has_requests: bool
    messages: list[dict]  # the newest ones, oldest first
    is_saved: bool = False  # this message came before, and the AI failed then
    earlier_reply: dict | None = None  # it was already answered
    recent: int = 0  # messages from the customer in the last hour


def begin(db: Session, conversation_id: int, client_message_id: str) -> Turn:
    def has(where):
        return exists().where(Request.conversation_id == conversation_id, where)

    chat = db.execute(
        select(Conversation.status, Conversation.state, has(Request.status == "draft"), has(Request.status != "draft"))
        .where(Conversation.id == conversation_id)
    ).one()
    rows = db.execute(
        select(
            Message.sender,
            Message.text,
            (Message.created_at > func.now() - timedelta(hours=1)).label("recent"),
            func.coalesce(Message.client_message_id == client_message_id, False).label("same"),
            case((Message.client_message_id == client_message_id, Message.response)).label("response"),
        )
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.desc())
        .limit(KEPT)
    ).all()
    turn = Turn(*chat, messages=[{"sender": row.sender, "text": row.text} for row in reversed(rows)])
    turn.recent = sum(row.sender == "customer" and row.recent for row in rows)
    for row in rows:
        if row.same:
            turn.is_saved, turn.earlier_reply = True, row.response
    return turn


def save_message(db: Session, conversation_id: int, client_message_id: str, text: str) -> dict:
    """One statement, so it is saved whole without a transaction, in one trip."""
    row = {"conversation_id": conversation_id, "sender": "customer", "text": text}
    db.execute(insert(Message).values(**row, client_message_id=client_message_id))
    return {"sender": "customer", "text": text}


def finish(
    db: Session, conversation_id: int, client_message_id: str, text: str | None, shown: dict, logs: list[ToolLog] = ()
) -> dict:
    """Save the reply and the new state together, and keep the whole answer for a repeated message.

    If a person took the chat over while the AI was thinking, the AI's words are dropped.
    """
    with transaction(db):
        with_ai = Conversation.status == "ai"
        status = db.scalar(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(state=case((with_ai, shown["state"]), else_="handed_over"))
            .returning(Conversation.status),
            execution_options={"synchronize_session": False},
        )
        if status != "ai" and shown["state"] != "handed_over":
            text, shown = None, _show("handed_over", None)
        reply = _add(db, conversation_id, "ai", text) if text else None
        body = {"message": reply, **shown}
        db.execute(
            update(Message)
            .where(Message.conversation_id == conversation_id, Message.client_message_id == client_message_id)
            .values(response=body),
            execution_options={"synchronize_session": False},
        )
        db.add_all(logs)
    return body


# Handing over to a person


def hand_over(db: Session, conversation_id: int, reason: str, summary: str | None = None) -> None:
    """The AI stops replying until the owner gives the chat back. Danger is never replaced by a milder reason."""
    with transaction(db):
        chat = db.get(Conversation, conversation_id, with_for_update=True, populate_existing=True)
        if chat.status == "ai":
            chat.status, chat.handed_over_at, chat.handover_reason = "waiting", times.now(), reason
        elif reason == "danger":
            chat.handover_reason = reason
        chat.handover_summary = summary or chat.handover_summary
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


# The booking form, for when the AI is off


def fill_form(db: Session, conversation_id: int, draft: dict, limit: int) -> dict:
    """The whole draft at once, from the form. The team reads in the chat what was asked for."""
    if handled_by(db, conversation_id) != "ai":
        raise ApiError("not_allowed_now", "Hamari team is chat ko dekh rahi hai. Woh aap se rabta karegi.")
    recent = Message.created_at > func.now() - timedelta(hours=1)
    mine = (Message.conversation_id == conversation_id, Message.sender == "customer")
    if db.scalar(select(func.count()).select_from(Message).where(*mine, recent)) >= limit:
        raise ApiError("too_many_requests", "Bohat zyada koshishein ho gayin. Thori dair baad koshish karein.")
    saved = requests.save_draft(db, conversation_id, draft)
    with transaction(db):
        db.get(Conversation, conversation_id).state = "reviewing"
        text = f"Booking form: {_in_words(saved)}"
        if db.scalar(select(Message.text).where(*mine).order_by(Message.id.desc()).limit(1)) != text:
            _add(db, conversation_id, "customer", text)
    return saved


def _in_words(draft: dict) -> str:
    booking, customer = draft["booking"], draft["customer"]
    words = []
    if booking:
        start = times.from_api(booking["start_at"])
        clock = f"{start:%I:%M %p}".lstrip("0").lower()
        words += [booking["service_name"], booking["problem"], f"{start:%a} {start.day} {start:%b}, {clock}"]
    words += [f"{item['product_name']} x {item['quantity']}" for item in draft["order_items"]]
    return ", ".join(filter(None, [*words, customer["name"], customer["phone"], customer["address"], customer["area"]]))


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
    wanted = before and before["booking"] and before["booking"]["start_at"]
    try:
        requests.repair_draft(db, conversation_id, problem.code)
        draft = requests.open_draft(db, conversation_id)
        days = None
        if draft and draft["missing"] == ["start_at"]:
            days = _days_for(db, draft, wanted and times.from_api(wanted).date())
        shown = screen(db, draft, days=days)
    except ApiError:  # for example, the service was paused
        shown = _show("collecting", None)
    with transaction(db):
        db.get(Conversation, conversation_id).state = shown["state"]
        if problem.code in ("price_changed", "slot_taken", "out_of_stock"):
            _add(db, conversation_id, "system", problem.message)
    return shown


# The button that moves or cancels a request


def confirm_change(db: Session, change_id: int, token: str | None) -> dict:
    conversation_id = changes.conversation_of(db, change_id)
    check_token(db, conversation_id, token)
    if handled_by(db, conversation_id) != "ai":
        raise ApiError("not_allowed_now", "Hamari team is chat ko dekh rahi hai. Woh aap se rabta karegi.")
    try:
        request, message_id = changes.confirm(db, change_id)
    except ApiError as problem:
        with transaction(db):  # nothing changed. The customer can ask again
            db.get(Conversation, conversation_id).state = "collecting"
            _add(db, conversation_id, "system", problem.message)
        problem.extra = _show("collecting", requests.open_draft(db, conversation_id))
        raise
    return {"message": message_shape(db.get(Message, message_id)), "state": "confirmed", "request": request}
