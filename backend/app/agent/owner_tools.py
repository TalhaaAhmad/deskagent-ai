"""What the owner's AI can do: look at everything, and prepare actions.

It changes nothing. An action is a button for the owner, and the button calls the same endpoint as the
dashboard's own buttons, which checks everything again.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import Field
from sqlalchemy.orm import Session

from app import times
from app.agent import checks
from app.agent.kit import Input, Kit
from app.errors import ApiError
from app.services import catalogue, figures, inbox, reference, requests, slots, today

LAST_MESSAGES = 30
MAX_DAYS = 366


@dataclass
class Desk:
    """What the server knows in one turn."""

    id: None = None  # no customer's chat, for the tool log
    actions: list[dict] = field(default_factory=list)  # prepared for the owner
    known: reference.Reference | None = None  # the catalogue, for the products it shows


class GetDay(Input):
    """One day: every visit with its technician and next step, who is free when, and who can take the visits that \
nobody has. You already have today and tomorrow under NOW."""

    date: date


class FindRequests(Input):
    """Confirmed, completed and cancelled requests, newest first, by what they need next, a customer's name, a phone \
number or a request number."""

    step: Literal["assign", "pack", "finish", "done"] | None = None
    search: str | None = Field(None, max_length=100, description="A name, phone or number. Null for all")


class GetRequest(Input):
    """Everything about one request: address, phone, items and prices, and which technicians are free for it."""

    request_id: int


class ListChats(Input):
    """The newest customer chats: who is waiting for a person and why, and the summary."""


class ReadChat(Input):
    """The last messages of one chat, with the customer's details and requests."""

    conversation_id: int


class GetFigures(Input):
    """Sales, cancellations, best services and products, and chats, for the days from first to last."""

    first: date
    last: date


class Action(Input):
    type: Literal["assign", "move", "pack", "complete", "cancel", "reply"]
    request_id: int | None = Field(None, description="For all except reply. The id, not the number the customer knows")
    technician_id: int | None = Field(None, description="For assign")
    new_start_at: str | None = Field(None, description="For move, such as 2026-12-24T16:30:00+05:00")
    conversation_id: int | None = Field(None, description="For reply")
    text: str | None = Field(None, max_length=1000, description="For reply: the message, in the customer's language")


class PrepareActions(Input):
    """Prepare up to ten actions as buttons for the owner. Nothing happens until the owner presses them. Replaces what \
you prepared before in this turn. A reply also takes the chat over from the customer's AI."""

    actions: list[Action] = Field(min_length=1, max_length=10)


class ReplyToOwner(Input):
    """Your answer to the owner, and what they see under it. Ends your turn. Prepared actions appear there as buttons."""

    text: str = Field(min_length=1, max_length=2000)
    show: Literal["nothing", "team", "orders", "stock", "requests", "figures"] = "nothing"
    day: date | None = Field(None, description="For team: which day")
    first: date | None = Field(None, description="For figures")
    last: date | None = Field(None, description="For figures")
    ids: list[int] = Field([], max_length=20, description="For stock: product ids. For requests: request ids")
    suggestions: list[str] = Field([], description="Up to three short things the owner may want to ask next")


def _span(start, end) -> str:
    return f"{start.astimezone(times.now().tzinfo):%H:%M}-{end.astimezone(times.now().tzinfo):%H:%M}"


def day(db: Session, on: date) -> dict:
    """The Today screen's facts, and what the owner would otherwise work out: who is free when."""
    found = today.get(db, on)
    visits = found["visits"]
    free = slots.free_for(db, [_wanted(visit) for visit in visits if visit["next_step"] == "assign"])
    people = []
    for person, hours in slots.working_on(db, on):
        busy = [
            (times.from_api(visit["start_at"]), times.from_api(visit["end_at"]))
            for visit in visits
            if visit["technician"] and visit["technician"]["id"] == person.id
        ]
        spans = [_span(*span) for span in slots.free_spans(hours, busy)]
        people.append({"id": person.id, "name": person.name, "free": spans, "visits": len(busy)})
    return {
        "date": f"{on:%A} {on.isoformat()}",
        "technicians": people,
        "visits": [
            {**_short(visit), **({"can_take_it": free[visit["id"]]} if visit["id"] in free else {})} for visit in visits
        ],
        "orders_to_pack": [_short(order) for order in found["orders_to_pack"]],
        "chats_waiting_for_a_person": found["waiting_chats"],
    }


def _short(row: dict) -> dict:
    keep = ("id", "reference", "customer_name", "summary", "area", "start_at", "end_at", "technician", "total", "next_step")
    return {key: row[key] for key in keep}


def _wanted(row: dict) -> slots.Wanted:
    start, end = times.from_api(row["start_at"]), times.from_api(row["end_at"])
    return slots.Wanted(row["id"], row["skill"], row["area"], start, end)


def _get_request(db: Session, desk: Desk, args: GetRequest) -> dict:
    found = requests.get_request(db, args.request_id)
    is_open = found["status"] == "confirmed" and found["booking"]
    return {**found, **({"can_take_it": slots.free_technicians(db, args.request_id)} if is_open else {})}


def _read_chat(db: Session, desk: Desk, args: ReadChat) -> dict:
    found = inbox.get_chat(db, args.conversation_id)
    return {**found, "messages": [{"from": m["sender"], "text": m["text"]} for m in found["messages"][-LAST_MESSAGES:]]}


def _get_figures(db: Session, desk: Desk, args: GetFigures) -> dict:
    if not 0 <= (args.last - args.first).days < MAX_DAYS:
        raise ApiError("invalid_input", "first must be before last, at most a year apart.")
    return figures.between(db, args.first, args.last)


def _prepare_actions(db: Session, desk: Desk, args: PrepareActions) -> dict:
    """Every button shows facts from the database, never the AI's words, except the text of a reply."""
    about = [action.request_id for action in args.actions if action.type != "reply"]
    if None in about:
        raise ApiError("invalid_input", "request_id is missing.")
    if len(set(about)) < len(about):
        raise ApiError("invalid_input", "Only one action for each request. The next one can follow after the owner's press.")
    rows = requests.by_ids(db, set(about))
    assigning = [rows[a.request_id] for a in args.actions if a.type == "assign" and a.request_id in rows]
    free = slots.free_for(db, [_wanted(row) for row in assigning if row["start_at"]])
    prepared = [
        _reply_action(db, action) if action.type == "reply" else _request_action(db, action, rows, free)
        for action in args.actions
    ]
    _refuse_overlaps(prepared)
    desk.actions = prepared
    return {"prepared": [{key: action[key] for key in ("type", "title", "detail")} for action in prepared]}


def _request_action(db: Session, action: Action, rows: dict[int, dict], free: dict[int, list[dict]]) -> dict:
    row = rows.get(action.request_id)
    if row is None:
        raise ApiError("not_found", f"There is no request with the id {action.request_id}.")
    number = f"Request {row['reference']}"
    if row["status"] != "confirmed":
        raise ApiError("not_allowed_now", f"{number} is already {row['status']}.")
    technician, new_start = None, None
    if action.type == "move":
        new_start, technician = _new_time(db, row, action.new_start_at, number)
    elif action.type == "assign":
        if not row["start_at"]:
            raise ApiError("not_allowed_now", f"{number} has no visit.")
        can = free[row["id"]]
        technician = next((person for person in can if person["id"] == action.technician_id), None)
        if technician is None:
            names = ", ".join(f"{person['name']} ({person['id']})" for person in can) or "nobody"
            raise ApiError("technician_busy", f"This technician can't take {number}. Free for it: {names}.")
        if row["technician"] == technician:
            raise ApiError("not_allowed_now", f"{technician['name']} already has {number}.")
    elif action.type == "pack" and "packing" not in row["needs"]:
        raise ApiError("not_allowed_now", f"{number} has nothing to pack.")
    elif action.type == "complete" and row["needs"]:
        raise ApiError("not_allowed_now", f"{number} still needs: {', '.join(row['needs'])}.")
    return {
        "type": action.type,
        "request_id": row["id"],
        "version": row["version"],
        "conversation_id": None,
        "technician": technician,
        "text": None,
        "title": f"{row['customer_name']}, {number}",
        "detail": row["summary"],
        "skill": row["skill"],
        "area": row["area"],
        "start_at": row["start_at"],
        "end_at": row["end_at"],
        "new_start_at": new_start,
        "before": row["technician"] if action.type == "move" else None,
    }


def _new_time(db: Session, row: dict, wanted: str | None, number: str) -> tuple[str, dict | None]:
    """The new time, and the technician when they are still free then. Raises when nobody can come."""
    if not row["start_at"]:
        raise ApiError("not_allowed_now", f"{number} has no visit to move.")
    start = requests.clean_start(wanted)
    if start is None:
        raise ApiError("invalid_input", "new_start_at is missing.")
    if times.to_api(start) == row["start_at"]:
        raise ApiError("not_allowed_now", f"{number} is at this time already.")
    try:
        end = requests.check_new_time(db, row["id"], start)
    except ApiError as problem:
        raise ApiError(problem.code, f"Nobody is free for {number} at this time. Look at the day and choose another.") from problem
    able = slots.free_for(db, [slots.Wanted(row["id"], row["skill"], row["area"], start, end)])[row["id"]]
    return times.to_api(start), row["technician"] if row["technician"] in able else None


def _reply_action(db: Session, action: Action) -> dict:
    if action.conversation_id is None or not (action.text or "").strip():
        raise ApiError("invalid_input", "A reply needs conversation_id and text.")
    chat = inbox.get_chat(db, action.conversation_id)
    return {
        "type": "reply",
        "request_id": None,
        "version": None,
        "conversation_id": chat["id"],
        "technician": None,
        "text": action.text.strip(),
        "title": chat["customer_name"] or "New customer",
        "detail": "The customer's AI stays silent until you give the chat back.",
        "start_at": None,
        "end_at": None,
    }


def _refuse_overlaps(prepared: list[dict]) -> None:
    """Each of two visits can be free for a technician, and still not both."""
    visits = [action for action in prepared if action["type"] == "assign"]
    for n, one in enumerate(visits):
        for other in visits[n + 1 :]:
            same = one["technician"] == other["technician"]
            if same and one["start_at"] < other["end_at"] and other["start_at"] < one["end_at"]:
                name = one["technician"]["name"]
                raise ApiError("technician_busy", f"{name} can't do {one['title']} and {other['title']}: same time.")


DID_IT = re.compile(
    r"\bI(?:'ve|’ve| have|'m| just)?\s+(?:already\s+)?(assigned|moved|packed|cancell?ed|completed|sent|replied|booked|marked)\b"
    r"|\bmain ?ne\b.{0,60}\b(assign|pack|cancel|complete|bhej)\w*\s+(kar\s+)?di\w*",
    re.IGNORECASE,
)


def _cannot_show(desk: Desk, reply: ReplyToOwner) -> str | None:
    if reply.show == "team" and not reply.day:
        return "Say in day which day to show."
    if reply.show == "figures" and not (reply.first and reply.last and 0 <= (reply.last - reply.first).days < MAX_DAYS):
        return "Give first and last for the figures."
    if reply.show == "requests" and not reply.ids:
        return "Put the ids of the requests in ids."
    if reply.show == "stock":
        known = {product["id"] for product in desk.known.products} if desk.known else set()
        if not reply.ids or not set(reply.ids) <= known:
            return "Put the ids of products from the catalogue in ids."
    return None


def card(db: Session, reply: ReplyToOwner) -> dict | None:
    """The AI chose what to show. Everything in it comes from the database."""
    if reply.show == "team":
        return {"type": "team", "team": today.team(db, reply.day)}
    if reply.show == "orders":
        return {"type": "orders", "orders": today.get(db)["orders_to_pack"]}
    if reply.show == "stock":
        return {"type": "stock", "stock": catalogue.products_by_id(db, reply.ids)}
    if reply.show == "requests":
        rows = requests.by_ids(db, set(reply.ids))
        return {"type": "requests", "requests": [rows[id] for id in dict.fromkeys(reply.ids) if id in rows]}
    if reply.show == "figures":
        found = figures.between(db, reply.first, reply.last)
        named = {"first": found["from"], "last": found["to"], "completed": found["of_which_completed"]}
        return {"type": "figures", "figures": {**found, **named}}
    return None


def _check(desk: Desk, reply: ReplyToOwner, allowed: set[int]) -> list[str]:
    # Without a prepared action, "2417 is cancelled" can only be about the past.
    facts = {"confirmed"} if desk.actions else set(checks.CLAIMS)
    problems = checks.reply_problems(reply.text, allowed, facts)
    if DID_IT.search(reply.text):
        problems.append("You did nothing yet. You only prepared it. The owner's button does it.")
    if cannot := _cannot_show(desk, reply):
        problems.append(cannot)
    return problems


TOOLS = {
    "get_day": (lambda db, desk, args: day(db, args.date), GetDay),
    "find_requests": (lambda db, desk, args: requests.list_requests(db, args.step, args.search, 30), FindRequests),
    "get_request": (_get_request, GetRequest),
    "list_chats": (lambda db, desk, args: inbox.list_chats(db, 20), ListChats),
    "read_chat": (_read_chat, ReadChat),
    "get_figures": (_get_figures, GetFigures),
    "prepare_actions": (_prepare_actions, PrepareActions),
}

STEPS = {
    "get_day": "Looking at the day",
    "find_requests": "Searching the requests",
    "get_request": "Opening the request",
    "list_chats": "Looking at the chats",
    "read_chat": "Reading the chat",
    "get_figures": "Working out the numbers",
    "prepare_actions": "Preparing it for you",
}

KIT = Kit(
    tools=TOOLS,
    steps=STEPS,
    reply_name="reply_to_owner",
    reply=ReplyToOwner,
    with_reply=("prepare_actions",),
    check=_check,
    sorry="Sorry, I couldn't answer that correctly. Please ask it in another way.",
)
