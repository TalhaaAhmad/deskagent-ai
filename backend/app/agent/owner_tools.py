"""What the owner's AI can do: look at everything, and prepare a plan.

It changes nothing. A plan is a list of steps with their facts, and the owner is asked whether it is correct.
Only their yes carries it out. See plan.py.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import times
from app.agent import checks, plan
from app.agent.kit import Input, Kit
from app.db.models import Availability, Faq, Product, Service, Technician
from app.errors import ApiError
from app.services import catalogue, figures, inbox, reference, requests, rows, slots, today

LAST_MESSAGES = 30
MAX_DAYS = 366
SCHEDULE_DAYS = 31
FOR_WAITING = ("offer", "message")  # all that may be prepared without the owner asking


@dataclass
class Desk:
    """What the server knows in one turn."""

    id: None = None  # no customer's chat, for the tool log
    steps: list[dict] = field(default_factory=list)  # the plan, as the AI wrote it
    shown: list[dict] = field(default_factory=list)  # the same steps, as the owner sees them
    known: reference.Reference | None = None  # the catalogue, for the products it shows
    did_something: bool = False  # the owner approved a plan in this conversation, so the AI may say that it is done
    waiting_chat: int | None = None  # nobody asked: this chat waits, and the AI prepares the next step for it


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


class GetSetup(Input):
    """Everything the owner set up, also what is paused: technicians with phone, skills and areas, services, products, and \
the answers for customers with their ids."""


class GetSchedule(Input):
    """The working hours of every technician on each day from first to last, up to 31 days, without time off."""

    first: date
    last: date


class FindTimes(Input):
    """When somebody is free for a service in an area: every start time, from a day on."""

    service_id: int
    area: str | None = Field(None, description="Null while you don't know it")
    date: date


class PreparePlan(Input):
    """Prepare everything the owner asked for as one plan: the steps in the order in which they happen. A later step sees \
what an earlier one did, such as a new technician. You get back what each step would do. The owner sees the steps with \
these facts and is asked if they are correct. Nothing happens before their yes, and then all of it does. A new call \
replaces the whole plan."""

    steps: plan.Steps


class ReplyToOwner(Input):
    """Your answer to the owner, and what they see under it. Ends your turn. The plan you prepared appears there by itself."""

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


def _find_times(db: Session, args: FindTimes) -> list[dict]:
    return [
        {"date": day["date"], "weekday": f"{date.fromisoformat(day['date']):%A}", "free_starts": day["starts"]}
        for day in slots.every_start(db, args.service_id, args.area, args.date)
    ]


def _get_setup(db: Session, desk: Desk, args: GetSetup) -> dict:
    def every(model) -> list[dict]:
        found = [rows.shape(row) for row in db.scalars(select(model).order_by(model.id))]
        return [{key: value for key, value in row.items() if key != "updated_at"} for row in found]

    names = {"technicians": Technician, "services": Service, "products": Product, "answers": Faq}
    return {name: every(model) for name, model in names.items()}


def _get_schedule(db: Session, desk: Desk, args: GetSchedule) -> dict:
    count = (args.last - args.first).days + 1
    if not 1 <= count <= SCHEDULE_DAYS:
        raise ApiError("invalid_input", f"Ask for 1 to {SCHEDULE_DAYS} days.")
    begins, ends = times.day_range(args.first, count)
    people = db.scalars(select(Technician).order_by(Technician.id)).all()
    entries = db.scalars(select(Availability).where(Availability.start_at < ends, Availability.end_at > begins)).all()
    found = {}
    for person in people:
        hours = [entry for entry in entries if entry.technician_id == person.id]
        by_day: dict[str, list[str]] = {}
        for start, end in slots.free_spans(hours, []):
            by_day.setdefault(f"{times.local(start):%a %Y-%m-%d}", []).append(_span(start, end))
        found[person.name if person.active else f"{person.name} (paused)"] = by_day
    return {"hours": found, "note": "A day that isn't listed is off."}


def _prepare_plan(db: Session, desk: Desk, args: PreparePlan) -> dict:
    if desk.waiting_chat:
        for step in args.steps:
            other_price = getattr(step, "agreed_price", None) is not None  # also 0
            if step.do not in FOR_WAITING or step.conversation_id != desk.waiting_chat or other_price:
                raise ApiError("not_allowed_now", "Prepare only an offer or a message for this chat, at the usual price.")
    desk.shown = plan.try_out(db, args.steps)
    desk.steps = [step.model_dump(mode="json") for step in args.steps]
    return {"would_do": [{key: step[key] for key in ("do", "title", "facts")} for step in desk.shown]}


DID_IT = re.compile(
    r"\bI(?:'ve|’ve| have|'m| just)?\s+(?:already\s+)?(assigned|moved|packed|cancell?ed|completed|sent|replied|booked|marked)\b"
    r"|\bmain ?ne\b.{0,60}\b(assign|pack|cancel|complete|bhej)\w*\s+(kar\s+)?di\w*",
    re.IGNORECASE,
)


# The AI answers a question or prepares a plan. It never has something new that is done.
SAYS_DONE = re.compile(r"^\W*(?:(?:all|it'?s|it’s|that'?s|that’s)\s+)?done\b|^\W*(?:ho ga[iy]\w*|kar di\w*)\b", re.IGNORECASE)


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
    # Without a plan, "2417 is cancelled" can only be about the past.
    facts = {"confirmed"} if desk.steps else set(checks.CLAIMS)
    problems = checks.reply_problems(reply.text, allowed, facts)
    if DID_IT.search(reply.text) and not desk.did_something:
        problems.append("You did nothing yet. You only prepared it. The owner's yes does it.")
    if SAYS_DONE.search(reply.text):
        problems.append(
            "Nothing was done since the owner's newest message. Look up how it is now. If it isn't what the owner wants, "
            "prepare the plan. If it already is, say so in other words."
        )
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
    "get_setup": (_get_setup, GetSetup),
    "get_schedule": (_get_schedule, GetSchedule),
    "find_times": (lambda db, desk, args: _find_times(db, args), FindTimes),
    "prepare_plan": (_prepare_plan, PreparePlan),
}

STEPS = {
    "get_day": "Looking at the day",
    "find_requests": "Searching the requests",
    "get_request": "Opening the request",
    "list_chats": "Looking at the chats",
    "read_chat": "Reading the chat",
    "get_figures": "Working out the numbers",
    "get_setup": "Looking at your setup",
    "get_schedule": "Looking at the schedule",
    "find_times": "Looking for free times",
    "prepare_plan": "Preparing the steps",
}

KIT = Kit(
    tools=TOOLS,
    steps=STEPS,
    reply_name="reply_to_owner",
    reply=ReplyToOwner,
    with_reply=("prepare_plan",),
    check=_check,
    sorry="Sorry, I couldn't answer that correctly. Please ask it in another way.",
)
