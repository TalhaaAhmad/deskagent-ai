"""What the AI can do. See docs/API.md, section 9.

Every tool returns {"ok": true, "data": ...} or {"ok": false, "error": {"code": ..., "message": ...}}.
There is no tool to confirm, and no tool accepts a price, a discount or a total.
"""

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import Field
from sqlalchemy.orm import Session

from app import times
from app.agent import checks
from app.agent.kit import Input, Kit
from app.errors import ApiError
from app.services import changes, conversations, guide, reference, requests, slots

REPLY = "reply_to_customer"


@dataclass
class Chat:
    """What the server knows about this chat. The tools update it, and none of it comes from the AI."""

    id: int
    said: list[str]  # everything the customer wrote
    draft: dict | None = None
    customer: dict | None = None  # their details from an earlier request in this chat
    days: list[dict] | None = None  # free times the AI looked up in this turn
    change: dict | None = None  # a new time or a cancellation proposed in this turn
    handed_over: str | None = None  # the reason
    known: reference.Reference | None = None  # the catalogue, for the products and services it shows
    has_requests: bool = False  # something was confirmed in this chat
    facts: set[str] = field(default_factory=set)  # what the AI may say has happened: confirmed, cancelled, moved
    wrong_lookups: int = 0  # in this turn


class DraftCustomer(Input):
    name: str | None = None
    phone: str | None = Field(None, description="Exactly as the customer wrote it")
    area: str | None = Field(None, description="One of the areas we visit, if the address is in one")
    address: str | None = Field(None, description="The full address, with misspelled words corrected")


class DraftBooking(Input):
    service_id: int
    start_at: str | None = Field(None, description="Such as 2026-12-24T15:00:00+05:00. Null until a time is chosen")
    problem: str = Field("", description="Brand, size and fault, in a few words, spelled correctly")


class DraftItem(Input):
    product_id: int
    quantity: int = 1


class CreateDraft(Input):
    """Save the whole request so far. Replaces the open draft. Returns it with the total and what is still missing. \
Without a time for the visit, it also returns the next free times. \
It checks the stock and the time, and it does not confirm anything."""

    customer: DraftCustomer = DraftCustomer()
    booking: DraftBooking | None = Field(None, description="Null for an order without a visit")
    order_items: list[DraftItem] = []


class CheckSlots(Input):
    """Every free start time for a service, from a day on: that day if it has any, and the next working days."""

    service_id: int
    area: str | None = Field(None, description="Null while you don't know it")
    date: date


class Quote(Input):
    """The exact price of several services and products together, with visit fees. Saves nothing."""

    service_ids: list[int] = []
    order_items: list[DraftItem] = []


class SearchHelp(Input):
    """Search the help guide: payment, areas, hours, warranty, delivery, returns, and safe checks at home for a fault. \
Returns the closest approved answers, or none."""

    query: str = Field(min_length=2, description="A few English words, such as: AC leaking water")


class FindRequests(Input):
    """Look up confirmed bookings and orders, with their time, technician and status. With everything null, it returns \
the ones from this chat. For any other, give the phone number and either the name or the reference, as the customer \
wrote them."""

    phone: str | None = None
    name: str | None = Field(None, description="The name the request was made with")
    reference: str | None = Field(None, description="The request's number, if the customer knows it")


class ProposeChange(Input):
    """Prepare a new time or a cancellation for a confirmed request. Nothing changes until the customer presses the \
button. To move a visit without knowing the new time, leave it null: this returns the free times, and you show times. \
Otherwise show the change."""

    reference: str
    phone: str | None = Field(None, description="Needed for a request that isn't from this chat")
    type: Literal["reschedule", "cancel"]
    new_start_at: str | None = Field(None, description="For reschedule: the exact time the customer named, or null")


class HandToPerson(Input):
    """Give the chat to a person of the team. You stop answering after this turn."""

    reason: Literal["customer_asked", "unclear", "unusual_request", "danger"]
    summary: str = Field(max_length=500, description="In English, for a colleague: what the customer wants and what is done. Use the name or they")


class ReplyToCustomer(Input):
    """Your message to the customer, and what they see under it. Ends your turn."""

    text: str = Field(min_length=1, max_length=1000)
    show: Literal[
        "nothing", "times", "details_form", "summary", "change", "products", "services", "booking"
    ] = "nothing"
    ids: list[int] = Field([], max_length=8, description="For products or services: which ones, the best fit first")
    suggestions: list[str] = Field([], description="Up to four short answers the customer can tap")
    open_question: bool = Field(
        False, description="True if you asked something that what you show doesn't answer, such as which brand"
    )


def _customer_wrote(chat: Chat, phone: str | None, name: str | None = None) -> None:
    """The AI may only look with a phone number and a name that the customer gave, in words or in the form."""
    given = [details for details in ((chat.draft or {}).get("customer"), chat.customer) if details]
    clean = requests.clean_phone(phone) if phone else None
    if phone and clean not in [details["phone"] for details in given if details["phone"]]:
        if not any((clean or phone)[-10:] in re.sub(r"\D", "", text) for text in chat.said):
            raise ApiError("invalid_input", "The customer didn't write this phone number. Ask for it.")
    if name and name not in [details["name"] for details in given]:
        if not checks.wrote_name(name, "\n".join(chat.said)):
            raise ApiError("invalid_input", "The customer didn't write this name. Ask for it.")


def _create_draft(db: Session, chat: Chat, args: CreateDraft):
    draft = args.model_dump()
    before = chat.draft or {"customer": chat.customer}
    if problems := checks.draft_problems(draft, before, chat.said, times.now().date()):
        raise ApiError("invalid_input", " ".join([*problems, "Nothing was saved. Correct it, or ask the customer."]))
    try:
        chat.draft = requests.save_draft(db, chat.id, draft)
    except ApiError as problem:
        if problem.code != "slot_taken":
            raise
        # Save the rest, and answer the next question at once: when is somebody free that day?
        wanted = times.from_api(draft["booking"]["start_at"]).date()
        chat.draft = requests.save_draft(db, chat.id, {**draft, "booking": {**draft["booking"], "start_at": None}})
        free = _free_times(db, chat, chat.draft["booking"]["service_id"], chat.draft["customer"]["area"], wanted)
        message = "That time isn't free. Everything else is saved."
        raise ApiError("slot_taken", message, extra={"draft": chat.draft, "free_times": free}) from problem
    if "start_at" not in chat.draft["missing"]:
        return chat.draft
    # The time comes first, so save the AI a trip and answer it now.
    booking, area = chat.draft["booking"], chat.draft["customer"]["area"]
    day = date.fromisoformat(chat.days[0]["date"]) if chat.days else None  # keep the day the customer looks at
    return {**chat.draft, "free_times": _free_times(db, chat, booking["service_id"], area, day)}


def _check_slots(db: Session, chat: Chat, args: CheckSlots):
    return _free_times(db, chat, args.service_id, args.area, args.date)


def _free_times(db: Session, chat: Chat, service_id: int, area: str | None, day: date | None = None) -> list[dict]:
    """For the AI, and remembered for the customer's buttons."""
    found = slots.every_start(db, service_id, area, day)
    chat.days = [{"date": day["date"], "slots": day["slots"]} for day in found]
    return [
        {"date": day["date"], "weekday": f"{date.fromisoformat(day['date']):%A}", "free_starts": day["starts"]}
        for day in found
    ]


def _quote(db: Session, chat: Chat, args: Quote):
    return requests.quote(db, args.service_ids, [item.model_dump() for item in args.order_items])


def _search_help(db: Session, chat: Chat, args: SearchHelp):
    return guide.search(db, args.query)


@contextmanager
def _counting_wrong_lookups(chat: Chat) -> Iterator[None]:
    try:
        yield
    except ApiError as problem:
        chat.wrong_lookups += problem.code == "not_found"
        raise


def _find_requests(db: Session, chat: Chat, args: FindRequests):
    _customer_wrote(chat, args.phone, args.name)
    with _counting_wrong_lookups(chat):
        found = changes.find(db, chat.id, args.reference, args.phone, chat.wrong_lookups, args.name)
    chat.facts |= {request["status"] for request in found}
    return found


def _propose_change(db: Session, chat: Chat, args: ProposeChange):
    _customer_wrote(chat, args.phone)
    try:
        with _counting_wrong_lookups(chat):
            chat.change = changes.propose(
                db, chat.id, args.reference, args.phone, args.type, args.new_start_at, chat.wrong_lookups
            )
    except ApiError as problem:
        if problem.code != "slot_taken":
            raise
        [request] = changes.find(db, chat.id, args.reference, args.phone)
        wanted = times.from_api(args.new_start_at).date()
        free = _free_times(db, chat, request["service_id"], request["area"], wanted)
        raise ApiError("slot_taken", "That time isn't free.", extra={"free_times": free}) from problem
    if conversations.is_moving(chat.change):
        return {**chat.change, "free_times": _free_times(db, chat, chat.change["service_id"], chat.change["area"])}
    return chat.change


def _hand_to_person(db: Session, chat: Chat, args: HandToPerson):
    conversations.hand_over(db, chat.id, args.reason, args.summary)
    chat.handed_over = args.reason
    return {"state": "handed_over"}


TOOLS: dict[str, tuple[Callable, type[Input]]] = {
    "create_draft": (_create_draft, CreateDraft),
    "check_slots": (_check_slots, CheckSlots),
    "quote": (_quote, Quote),
    "search_help": (_search_help, SearchHelp),
    "find_requests": (_find_requests, FindRequests),
    "propose_change": (_propose_change, ProposeChange),
    "hand_to_person": (_hand_to_person, HandToPerson),
}

# What the customer sees while a tool runs.
STEPS = {
    "create_draft": "Aap ki request tayyar ho rahi hai",
    "check_slots": "Khali waqt dekhe ja rahe hain",
    "quote": "Qeemat ka hisaab ho raha hai",
    "search_help": "Guide mein dekha ja raha hai",
    "find_requests": "Booking dhoondi ja rahi hai",
    "propose_change": "Tabdeeli tayyar ho rahi hai",
    "hand_to_person": "Team ko bataya ja raha hai",
}


def _cannot_show(chat: Chat, reply: ReplyToCustomer) -> str | None:
    """Why this can't be shown now, in words the AI can act on."""
    draft, show = chat.draft, reply.show
    if show == "summary" and (not draft or draft["missing"]):
        return f"There is no complete draft to show. Missing: {draft['missing'] if draft else 'everything'}."
    if show == "times" and not chat.days and not (draft and draft["booking"]) and not conversations.is_moving(chat.change):
        return "There are no times to show. Call check_slots first."
    if show == "details_form" and not draft:
        return "There is no draft yet. Call create_draft first."
    if show == "change" and not chat.change:
        return "There is no change to show. Call propose_change first."
    if show == "change" and conversations.is_moving(chat.change):
        return "This change has no new time yet. Show times, or propose the exact time."
    if show == "booking" and not chat.has_requests:
        return "Nothing was confirmed in this chat, so there is no booking to show."
    if show in ("products", "services"):
        ids = {item["id"] for item in getattr(chat.known, show, [])}
        if not reply.ids or not set(reply.ids) <= ids:
            return f"Put the ids of the {show} from the catalogue in ids."
    return None


def _check(chat: Chat, reply: ReplyToCustomer, allowed: set[int]) -> list[str]:
    facts = chat.facts - {"confirmed"} if chat.draft else chat.facts  # there is something new to confirm
    reply.text = reply.text.replace("\u093e", "a")  # a Hindi sign that slips into Roman Urdu words such as "daba"
    problems = [*checks.reply_problems(reply.text, allowed, facts), _cannot_show(chat, reply)]
    if re.search(r"[\u0900-\u097f]", reply.text):
        problems.append("Write with Latin or Urdu letters, never with Hindi ones.")
    return [problem for problem in problems if problem]


KIT = Kit(
    tools=TOOLS,
    steps=STEPS,
    reply_name=REPLY,
    reply=ReplyToCustomer,
    with_reply=("create_draft", "hand_to_person"),  # they save something, so the reply saves the customer a wait
    check=_check,
    sorry="Maazrat, main samajh nahi saka. Kya aap dobara bata sakte hain?",
)
