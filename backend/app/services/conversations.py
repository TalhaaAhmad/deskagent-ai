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
        "work": None,
        "card": None,
        "tap": None,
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
    """A customer's message keeps the whole answer to it. So it knows what the AI did and showed then."""
    mine = Message.conversation_id == conversation_id
    found = [message_shape(row) for row in db.scalars(select(Message).where(mine, Message.id > after).order_by(Message.id))]
    if not found:
        return []
    answer, by_id = Message.response["message"], {message["id"]: message for message in found}
    kept = select(
        Message.id, Message.response["tap"].astext, answer["id"].astext, answer["work"].astext, answer["card"].astext
    )
    for asked, tap, answered, work, card in db.execute(kept.where(mine, Message.response.is_not(None))):
        if asked in by_id:
            by_id[asked]["tap"] = tap
        if answered and int(answered) in by_id:
            by_id[int(answered)].update(work=work, card=card)
    return found


def said_by_ai(db: Session, conversation_id: int, message_id: int) -> str:
    mine = (Message.id == message_id, Message.conversation_id == conversation_id, Message.sender == "ai")
    text = db.scalar(select(Message.text).where(*mine))
    if text is None:
        raise ApiError("not_found", "This message doesn't exist.")
    return text


def load(db: Session, conversation_id: int, after: int = 0) -> dict:
    state = db.scalar(select(Conversation.state).where(Conversation.id == conversation_id))
    return {
        **_saved_screen(db, conversation_id, state),
        "id": conversation_id,
        "messages": messages(db, conversation_id, after),
        "request": requests.latest_request(db, conversation_id),
    }


# What the screen shows


def _show(
    state: str, draft: dict | None, days=(), change: dict | None = None, suggestions=(), form=False, **offer
) -> dict:
    return {
        "state": state,
        "days": list(days),
        "draft": draft,
        "change": change,
        "suggestions": list(suggestions),
        "form": form,
        "services": [],
        "products": [],
        "request": None,
        **offer,
    }


def handed_over_screen() -> dict:
    return _show("handed_over", None)


def _card(shown: dict) -> str | None:
    """The live part that this screen shows."""
    by_state = {"choosing_slot": "times", "reviewing": "summary", "reviewing_change": "change", "confirmed": "booking"}
    if shown["state"] == "confirmed" and not shown["request"]:
        return None
    lists = next((name for name in ("products", "services") if shown[name]), None)
    return by_state.get(shown["state"]) or ("details" if shown["form"] else lists)


def _days_for(db: Session, draft: dict | None, day: date | None = None, change: dict | None = None) -> list[dict]:
    """Free times for the visit in this draft, or for the booking that moves. Empty when there is no visit."""
    if change:
        return slots.next_free_days(db, change["service_id"], change["area"], day)
    if not draft or not draft["booking"]:
        return []
    return slots.next_free_days(db, draft["booking"]["service_id"], draft["customer"]["area"], day)


def is_moving(change: dict | None) -> bool:
    """A booking that moves, and the customer still has to choose the new time."""
    return bool(change) and change["type"] == "reschedule" and not change["new_start_at"]


def to_check(draft: dict | None) -> bool:
    """Everything is known, and the customer hasn't checked the details yet."""
    return bool(draft) and not draft["missing"] and not draft["details_checked"]


def screen(
    db: Session,
    draft: dict | None,
    show: str | None = None,
    days: list[dict] | None = None,
    change: dict | None = None,
    suggestions: list[str] = (),
    **offer,
) -> dict:
    """What the customer sees next. show is the AI's choice. Without it, the draft decides: first the time,
    then the address, then the summary. offer is the products or services the AI chose, or the request.

    Before the summary, the customer checks their details in the filled-in form, also when the AI chose the summary."""
    moving = change if is_moving(change) else None
    if show is None:
        missing = draft["missing"] if draft else []
        show = "times" if days or "start_at" in missing else "details_form" if missing else "summary" if draft else "nothing"
    if show == "summary" and to_check(draft):
        show = "details_form"
    if show == "times":
        found = days or _days_for(db, draft, change=moving)
        state = "choosing_slot" if found else "collecting"
        return _show(state, None if moving else draft, found, moving, () if found else suggestions)
    if show == "booking":
        return _show("confirmed", None, **offer)
    if show == "summary":
        return _show("reviewing", draft)
    if show == "change":
        return _show("reviewing_change", draft, change=change)
    return _show("collecting", draft, suggestions=suggestions, form=show == "details_form", **offer)


def _saved_screen(db: Session, conversation_id: int, state: str) -> dict:
    """The same screen again, after a refresh."""
    if state in ("confirmed", "handed_over"):
        return _show(state, None)
    draft = requests.open_draft(db, conversation_id)
    if state == "reviewing_change":
        change = changes.open_change(db, conversation_id)
        return _show(state if change else "collecting", draft, change=change)
    last = last_answer(db, conversation_id)
    shown = last.get("days") or []
    first = date.fromisoformat(shown[0]["date"]) if shown else None  # the day the customer was looking at
    if state == "choosing_slot" and is_moving(last.get("change")):
        change = changes.open_change(db, conversation_id)
        days = change and _days_for(db, None, first, change)
        return screen(db, draft, "times" if change else None, days, change)
    if state == "choosing_slot":
        # Without a draft, the times are for a booking that moves. They are checked again when one is chosen.
        return _show(state, draft, _days_for(db, draft, first) or shown)
    if state == "collecting" and last.get("state") == state:
        offer = {name: last.get(name, []) for name in ("services", "products")}
        return _show(state, draft, suggestions=last.get("suggestions", ()), form=last.get("form", False), **offer)
    return _show(state, draft, form=state == "collecting" and to_check(draft))


def last_answer(db: Session, conversation_id: int) -> dict:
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
    owner_note: str | None  # what the owner wants the AI to do in this chat
    messages: list[dict]  # the newest ones, oldest first
    is_saved: bool = False  # this message came before, and the AI failed then
    earlier_reply: dict | None = None  # it was already answered
    recent: int = 0  # messages from the customer in the last hour


def begin(db: Session, conversation_id: int, client_message_id: str) -> Turn:
    def has(where):
        return exists().where(Request.conversation_id == conversation_id, where)

    chat = db.execute(
        select(
            Conversation.status,
            Conversation.state,
            has(Request.status == "draft"),
            has(Request.status != "draft"),
            Conversation.owner_note,
        )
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
    db: Session,
    conversation_id: int,
    client_message_id: str,
    text: str | None,
    shown: dict,
    logs: list[ToolLog] = (),
    work: str | None = None,
    card: str | None = None,
    **more,
) -> dict:
    """Save the reply and the new state together, and keep the whole answer for a repeated message.

    work and card stay with the message, so the chat looks the same after a refresh. more is only for the server.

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
            text, shown = None, handed_over_screen()
        reply = _add(db, conversation_id, "ai", text) if text else None
        if reply:
            reply |= {"work": work, "card": card or _card(shown)}
        body = {"message": reply, **shown, **more}
        db.execute(
            update(Message)
            .where(Message.conversation_id == conversation_id, Message.client_message_id == client_message_id)
            .values(response=body),
            execution_options={"synchronize_session": False},
        )
        db.add_all(logs)
    return body


# What the owner sends into a chat


def offer(db: Session, conversation_id: int, text: str, draft: dict) -> str:
    """The team's message with the draft under it. The customer goes on from there with the AI: a missing time or
    address first, then the Confirm button. Returns the state."""
    shown = screen(db, draft)
    with transaction(db):
        values = {"status": "ai", "state": shown["state"], "handover_reason": None, "handover_summary": None}
        chat = update(Conversation).where(Conversation.id == conversation_id)
        db.execute(chat.values(**values, handed_over_at=None, owner_note=None, prepared=None))
        _add(db, conversation_id, "person", text)
        # It answers the customer's newest message, so that is where a refresh finds the screen again.
        newest = select(func.max(Message.id)).where(
            Message.conversation_id == conversation_id, Message.sender == "customer"
        )
        body = {"message": None, **shown}
        db.execute(update(Message).where(Message.id == newest.scalar_subquery()).values(response=body))
    return shown["state"]


def booked_by_owner(db: Session, conversation_id: int) -> None:
    """The owner booked for the customer, so the chat goes on with the AI and shows the booking."""
    with transaction(db):
        nothing = {"handover_reason": None, "handover_summary": None, "handed_over_at": None, "prepared": None}
        chat = update(Conversation).where(Conversation.id == conversation_id)
        db.execute(chat.values(status="ai", state="confirmed", **nothing))


def accept_offer(db: Session, conversation_id: int, client_message_id: str, draft: dict) -> dict:
    """The customer wrote a clear yes to what the owner offered. The same as the Confirm button."""
    try:
        body = _confirmed(db, conversation_id, draft["id"], draft["version"])
    except ApiError as problem:
        if problem.code not in FIXABLE:
            raise
        shown = _after_failure(db, conversation_id, problem)
        in_chat = problem.code in SAID  # as the app's own message
        return finish(db, conversation_id, client_message_id, None if in_chat else problem.message, shown)
    body = {"message": body["message"], **_show("confirmed", None, request=body["request"])}
    with transaction(db):
        mine = (Message.conversation_id == conversation_id, Message.client_message_id == client_message_id)
        db.execute(update(Message).where(*mine).values(response=body), execution_options={"synchronize_session": False})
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


# The Confirm button

SAID = ("price_changed", "slot_taken", "out_of_stock")  # the chat itself says what happened
FIXABLE = ("draft_changed", "draft_incomplete", *SAID)


def confirm_draft(db: Session, draft_id: int, version: int, token: str | None) -> dict:
    conversation_id = requests.conversation_of(db, draft_id)
    check_token(db, conversation_id, token)
    if handled_by(db, conversation_id) != "ai":
        raise ApiError("not_allowed_now", "Hamari team is chat ko dekh rahi hai. Woh aap se rabta karegi.")
    try:
        return _confirmed(db, conversation_id, draft_id, version)
    except ApiError as problem:
        if problem.code in FIXABLE:
            problem.extra = _after_failure(db, conversation_id, problem)
        raise


def _confirmed(db: Session, conversation_id: int, draft_id: int, version: int) -> dict:
    request = requests.confirm(db, draft_id, version)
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
        if problem.code in SAID:
            _add(db, conversation_id, "system", problem.message)
    return shown


# The button that moves or cancels a request


def confirm_change(db: Session, change_id: int, token: str | None, start_at: str | None = None) -> dict:
    """start_at is the chosen time, when the change was prepared without one."""
    conversation_id = changes.conversation_of(db, change_id)
    check_token(db, conversation_id, token)
    if handled_by(db, conversation_id) != "ai":
        raise ApiError("not_allowed_now", "Hamari team is chat ko dekh rahi hai. Woh aap se rabta karegi.")
    try:
        request, message_id = changes.confirm(db, change_id, start_at)
    except ApiError as problem:
        if problem.code == "slot_taken" and start_at:  # the booking stays as it was, and other times are free
            shown = screen(db, None, "times", change=changes.open_change(db, conversation_id))
            problem.extra = {**shown, "change": changes.for_customer(shown["change"])}
            raise
        with transaction(db):  # nothing changed. The customer can ask again
            db.get(Conversation, conversation_id).state = "collecting"
            _add(db, conversation_id, "system", problem.message)
        problem.extra = _show("collecting", requests.open_draft(db, conversation_id))
        raise
    return {"message": message_shape(db.get(Message, message_id)), "state": "confirmed", "request": request}
