"""Looking up a confirmed request in the chat, and moving or cancelling it with the customer's Confirm button."""

import re
from datetime import timedelta
from difflib import SequenceMatcher

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import times
from app.config import settings
from app.db.connection import transaction
from app.db.models import Change, Conversation, Customer, Message, Request, ToolLog
from app.errors import ApiError
from app.services import requests

WRONG_LOOKUPS = 5  # in an hour
LOOKUPS = ("find_requests", "propose_change")  # the tools that look for a booking
# So common in front of a name that they say nothing about who it is.
TITLES = set("muhammad mohammad mohammed muhammed mohamed md syed sayed haji mr mrs ms miss dr".split())


def find(
    db: Session,
    conversation_id: int,
    reference: str | None = None,
    phone: str | None = None,
    wrong: int = 0,
    name: str | None = None,
) -> list[dict]:
    """Requests this customer may see: the ones from this chat, or others by their phone AND the number or the name.

    Booking numbers follow each other, and names are common, so both are easy to guess. A wrong pair never says which
    part is wrong, and after a few of them even a right one is refused. wrong is how many there were in this turn.
    """
    if not reference and not phone and not name:
        return requests.of_chat(db, conversation_id)
    same_number = Request.reference == "".join(filter(str.isdigit, reference or ""))
    if reference and (mine := requests.matching(db, same_number, Request.conversation_id == conversation_id)):
        return mine
    if not reference and not (phone and name):
        raise ApiError("invalid_input", "Without the request number, both the phone number and the name are needed.")
    clean = requests.clean_phone(phone or "")
    if wrong + _wrong_lookups(db, conversation_id, clean) >= WRONG_LOOKUPS:
        raise ApiError("too_many_requests", "Too many wrong tries. Hand the chat to a person.")
    same = same_number if reference else Request.customer_id.in_(_called(db, clean, name) if clean else [])
    found = clean and requests.matching(db, same, Customer.phone == clean)
    if not found:
        pair = "number and phone" if reference else "phone and name"
        raise ApiError("not_found", f"No request with this {pair}. Ask for both, exactly as they were given.")
    return found


def _called(db: Session, phone: str, name: str) -> list[int]:
    """The customers with this phone number and name."""
    rows = db.execute(select(Customer.id, Customer.name).where(Customer.phone == phone, Customer.name.is_not(None)))
    return [id for id, saved in rows if same_name(name, saved)]


def same_name(one: str, other: str) -> bool:
    """Ahmad is Ahmed Khan, and Ali is Muhammad Ali. But Khan alone isn't Sara Khan, and Sana isn't Sara."""
    few, many = sorted((_names(one), _names(other)), key=len)
    if not few or not _alike(few[0], many[0]):
        return False
    return all(any(_alike(name, other) for other in many) for name in few)


def _names(text: str) -> list[str]:
    names = re.findall(r"[^\W\d_]+", text.lower())
    return [name for name in names if name not in TITLES] or names


def _alike(one: str, other: str) -> bool:
    """The same letters except the vowels, which people write in many ways."""
    one_bones, other_bones = (re.sub(r"[aeiouy]|(.)(?=\1)", "", name) for name in (one, other))
    return one == other or (one_bones == other_bones and SequenceMatcher(None, one, other).ratio() >= 0.7)


def _wrong_lookups(db: Session, conversation_id: int, phone: str | None) -> int:
    """In the last hour, from this chat, or for the same phone number from any chat."""
    same = ToolLog.conversation_id == conversation_id
    if phone:
        digits = func.regexp_replace(ToolLog.input["phone"].astext, r"\D", "", "g")
        same |= func.right(digits, 10) == phone[-10:]
    return db.scalar(
        select(func.count())
        .select_from(ToolLog)
        .where(ToolLog.tool.in_(LOOKUPS), ToolLog.result["error"]["code"].astext == "not_found", same)
        .where(ToolLog.created_at > func.now() - timedelta(hours=1))
    )


def _shape(change: Change, request: dict) -> dict:
    return {
        "id": change.id,
        "request_id": request["id"],
        "reference": request["reference"],
        "summary": request["summary"],
        "skill": request["skill"],
        "type": change.type,
        "service_id": request["service_id"],  # these two are for the server, to look for free times
        "area": request["area"],
        "old_start_at": request["start_at"],
        "new_start_at": times.to_api(change.new_start_at),
    }


def for_customer(change: dict | None) -> dict | None:
    """Errors aren't checked against a shape, so leave out here what only the server needs."""
    return change and {key: value for key, value in change.items() if key not in ("service_id", "area")}


def propose(
    db: Session,
    conversation_id: int,
    reference: str,
    phone: str | None,
    type: str,
    new_start_at: str | None,
    wrong: int = 0,
) -> dict:
    """Prepare a new time or a cancellation. Nothing changes until the customer presses Confirm.

    Without a new time, the customer still has to choose one, and that button confirms it.
    """
    [request] = find(db, conversation_id, reference, phone, wrong)
    if request["status"] != "confirmed":
        raise ApiError("not_allowed_now", f"This request is already {request['status']}.")
    start = None
    if type == "reschedule":
        if not request["start_at"]:
            raise ApiError("not_allowed_now", "This order has no visit to move.")
        start = requests.clean_start(new_start_at)
        if start:
            requests.check_new_time(db, request["id"], start)
    with transaction(db):
        change = Change(
            request_id=request["id"],
            conversation_id=conversation_id,
            type=type,
            new_start_at=start,
            request_version=request["version"],
        )
        db.add(change)
        db.flush()
        shape = _shape(change, request)
    return shape


def open_change(db: Session, conversation_id: int) -> dict | None:
    """The newest one, unless it was confirmed already."""
    change = db.scalar(
        select(Change).where(Change.conversation_id == conversation_id).order_by(Change.id.desc()).limit(1)
    )
    if change is None or change.confirmed_at:
        return None
    [request] = requests.matching(db, Request.id == change.request_id)
    return _shape(change, request)


def conversation_of(db: Session, change_id: int) -> int:
    conversation_id = db.scalar(select(Change.conversation_id).where(Change.id == change_id))
    if conversation_id is None:
        raise ApiError("not_found", "This change doesn't exist.")
    return conversation_id


def _words(change: Change, request: dict) -> str:
    """What the customer reads afterwards."""
    number = request["reference"]
    if change.type == "cancel":
        return f"Booking {number} cancel ho gayi." if request["booking"] else f"Order {number} cancel ho gaya."
    when = change.new_start_at.astimezone(settings.timezone)
    clock = f"{when:%I:%M %p}".lstrip("0").lower()
    return f"Waqt badal gaya. Booking {number} ab {when:%A} {when.day} {when:%B}, {clock} par hai."


def confirm(db: Session, change_id: int, start_at: str | None = None) -> tuple[dict, int]:
    """Do what was proposed, or change nothing. Safe to call twice. Only the customer's button may call this.

    start_at is only for a change that was prepared without a time. Returns the request, and the id of the message that tells the customer.
    """
    with transaction(db, lock=True):
        change = db.get(Change, change_id, with_for_update=True)
        if change.confirmed_at:
            request = requests.get_request(db, change.request_id)
        elif change.type == "cancel":
            request = requests.cancel_inside(db, change.request_id, change.request_version)
        else:
            change.new_start_at = change.new_start_at or requests.clean_start(start_at)
            if change.new_start_at is None:
                raise ApiError("invalid_input", "Pehle naya waqt chunein.", {"start_at": "Choose a time."})
            request = requests.move_inside(db, change.request_id, change.request_version, change.new_start_at)
        same = select(Message.id).where(Message.conversation_id == change.conversation_id, Message.sender == "system")
        text = _words(change, request)
        message_id = change.confirmed_at and db.scalar(same.where(Message.text == text).order_by(Message.id.desc()))
        if not change.confirmed_at:
            change.confirmed_at = times.now()
            message = Message(conversation_id=change.conversation_id, sender="system", text=text)
            db.add(message)
            db.execute(
                update(Conversation).where(Conversation.id == change.conversation_id).values(state="confirmed")
            )
            db.flush()
            message_id = message.id
    return request, message_id
