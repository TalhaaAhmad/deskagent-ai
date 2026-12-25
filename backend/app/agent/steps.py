"""The steps of a plan: what the owner's AI may change in requests, the team and the catalogue.

A step holds what the AI chose. run() does it with the same functions as the dashboard's buttons, and returns what
the owner checks before saying yes: facts from the database, never the AI's words. See plan.py for how a plan is
tried out, shown and carried out. The steps that write to customers are in customer_steps.py.
"""

from datetime import date, time
from typing import Annotated, Literal

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import times
from app.agent.kit import Input
from app.db.models import Availability, Faq, Product, Service, Technician
from app.errors import ApiError
from app.fields import Areas, Minutes, MoreStock, Names, Rupees, Skill, Skills, Stock, words
from app.services import catalogue, guide, requests, rows, schedule, slots

EVERYONE = "everyone"
SKILLS = {"ac": "AC", "geyser": "Geyser", "plumbing": "Plumbing", "electrical": "Electrical"}
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def rupees(amount: int) -> str:
    return f"Rs {amount:,}"


def fact(name: str, value, before=None) -> dict | None:
    """One line for the owner to check. before is what it replaces. Nothing to say is left out."""
    if value in (None, "") or value == before:
        return None
    return {"name": name, "value": str(value), "before": None if before in (None, "") else str(before)}


def shown(title: str, about: str, *facts: dict | None, **more) -> dict:
    """What the owner sees of a step. about says it in the fewest words, such as "Rabia Usman"."""
    kept = [one for one in facts if one]
    return {"title": title, "about": about, "facts": kept, "text": None, "skill": None, "item": None, "serious": False} | more


class Step(Input):
    do: str

    def run(self, db: Session) -> dict:
        raise NotImplementedError

    def given(self, *leave_out: str) -> dict:
        """What the AI filled in. Null means: leave it as it is."""
        return self.model_dump(exclude_none=True, exclude={"do", *leave_out})


# Requests


def _find(db: Session, request_id: int) -> dict:
    row = requests.by_ids(db, {request_id}).get(request_id)
    if row is None:
        raise ApiError("not_found", f"There is no request with the id {request_id}.")
    if row["status"] != "confirmed":
        raise ApiError("not_allowed_now", f"Request {row['reference']} is already {row['status']}.")
    return row


def _picture(row: dict) -> dict:
    return {"skill": row["skill"], "item": row["summary"]}


def _which(row: dict) -> dict | None:
    return fact("Request", f"{row['reference']}, {row['summary']}")


def find_technician(db: Session, who: str) -> Technician:
    """By name, because a technician who is added in the same plan has no id yet. Or by id, when two share a name."""
    people = db.scalars(select(Technician).order_by(Technician.id)).all()
    wanted = who.strip().lower()
    found = [person for person in people if wanted in (person.name.lower(), str(person.id))]
    found = found or [person for person in people if person.name.lower().startswith(wanted)]
    if len(found) == 1:
        return found[0]
    names = ", ".join(f"{person.name} ({person.id})" for person in (found or people))
    problem = "Several technicians are called" if found else "There is no technician called"
    raise ApiError("not_found", f"{problem} {who}. Choose from: {names or 'nobody yet'}.")


TechnicianName = Annotated[str, Field(min_length=1, max_length=60, description="Their name, also of one added earlier in the plan")]


class Assign(Step):
    """Give a visit to a technician, also instead of the one who has it."""

    do: Literal["assign"]
    request_id: int
    technician: TechnicianName

    def run(self, db: Session) -> dict:
        row, person = _find(db, self.request_id), find_technician(db, self.technician)
        if row["technician"] and row["technician"]["id"] == person.id:
            raise ApiError("not_allowed_now", f"{person.name} already has request {row['reference']}.")
        name, id = person.name, person.id
        try:
            requests.assign(db, row["id"], id, row["version"])
        except ApiError as problem:
            if problem.code != "technician_busy":
                raise
            free = ", ".join(one["name"] for one in slots.free_technicians(db, row["id"])) or "nobody"
            message = f"{name} can't take request {row['reference']}. Free for it: {free}."
            raise ApiError("technician_busy", message) from problem
        return shown(
            f"Send {name} to {row['customer_name']}",
            f"{row['customer_name']} {name}",
            _which(row),
            fact("When", times.in_words(row["start_at"])),
            fact("Where", row["area"]),
            fact("Technician", name, row["technician"] and row["technician"]["name"]),
            **_picture(row),
        )


class Move(Step):
    """Move a visit to another time. The technician stays if they are free then."""

    do: Literal["move"]
    request_id: int
    new_start_at: str = Field(description="Such as 2026-12-24T16:30:00+05:00")

    def run(self, db: Session) -> dict:
        row, start = _find(db, self.request_id), requests.clean_start(self.new_start_at)
        if not row["start_at"]:
            raise ApiError("not_allowed_now", f"Request {row['reference']} has no visit to move.")
        if start is None or times.to_api(start) == row["start_at"]:
            raise ApiError("not_allowed_now", f"Request {row['reference']} is at this time already.")
        moved = requests.edit(db, row["id"], row["version"], {"start_at": start})
        had, has = row["technician"], moved["technician"]
        nobody = f"Nobody yet. {had['name']} isn't free then" if had else "Nobody yet"
        return shown(
            f"Move {row['customer_name']}'s visit",
            row["customer_name"],
            _which(row),
            fact("Time", times.in_words(start), times.in_words(row["start_at"])),
            fact("Technician", has["name"] if has else nobody),
            **_picture(row),
        )


class Item(Input):
    product_id: int
    quantity: int = Field(ge=1, le=requests.MAX_QUANTITY)


def _items(items: list[dict]) -> str:
    return ", ".join(f"{i['product_name']} x{i['quantity']}" if i["quantity"] > 1 else i["product_name"] for i in items)


class EditRequest(Step):
    """Correct a request. Null stays as it is. order_items is the whole new list of products, [] for none."""

    do: Literal["edit_request"]
    request_id: int
    address: words(200) | None = None
    phone: str | None = Field(None, max_length=30)
    problem: str | None = Field(None, max_length=200)
    order_items: list[Item] | None = Field(None, max_length=30)

    def run(self, db: Session) -> dict:
        row = _find(db, self.request_id)
        old = requests.get_request(db, row["id"])
        new = requests.edit(db, row["id"], row["version"], self.given("request_id"))
        if new == old:
            raise ApiError("not_allowed_now", f"Nothing would change in request {row['reference']}.")
        return shown(
            f"Correct {row['customer_name']}'s request",
            row["customer_name"],
            _which(row),
            fact("Address", new["customer"]["address"], old["customer"]["address"]),
            fact("Phone", new["customer"]["phone"], old["customer"]["phone"]),
            fact("Problem", new["booking"] and new["booking"]["problem"], old["booking"] and old["booking"]["problem"]),
            fact("Products", _items(new["order_items"]) or "None", _items(old["order_items"]) or "None"),
            fact("Total", rupees(new["total"]), rupees(old["total"])),
            **_picture(row),
        )


class Finish(Step):
    """pack: the products are packed. complete: the work is done and paid. cancel: the time and the stock are free again."""

    do: Literal["pack", "complete", "cancel"]
    request_id: int

    def run(self, db: Session) -> dict:
        row, name = _find(db, self.request_id), None
        id, version, name = row["id"], row["version"], row["customer_name"]
        if self.do == "pack":
            requests.pack(db, id, version)
            title = f"Mark {name}'s order as packed"
        elif self.do == "complete":
            requests.set_status(db, id, "completed", version)
            title = f"Mark {name}'s request as finished"
        else:
            requests.set_status(db, id, "cancelled", version)
            title = f"Cancel {name}'s request"
        return shown(
            title,
            name,
            _which(row),
            fact("When", times.in_words(row["start_at"])),
            fact("Total", rupees(row["total"])),
            serious=self.do == "cancel",
            **_picture(row),
        )


# The team


def _skills(skills: list[str]) -> str:
    return ", ".join(SKILLS[skill] for skill in skills)


class AddTechnician(Step):
    """A new technician. Without working hours nobody can book them, so a set_hours step should follow."""

    do: Literal["add_technician"]
    name: words(60)
    phone: words(20)
    skills: Skills
    areas: Areas = Field(description="Also new areas. Customers there can book as soon as somebody works there")

    def run(self, db: Session) -> dict:
        if db.scalar(select(Technician.id).where(Technician.name.ilike(self.name))):
            raise ApiError("invalid_input", f"There is a technician called {self.name} already.")
        person = schedule.save_technician(db, self.given())
        return shown(
            f"Add {person['name']} to the team",
            person["name"],
            fact("Phone", person["phone"]),
            fact("Can do", _skills(person["skills"])),
            fact("Goes to", ", ".join(person["areas"])),
        )


class EditTechnician(Step):
    """Change a technician. Null stays as it is. skills and areas are the whole new list. active: false gives them no \
new visits."""

    do: Literal["edit_technician"]
    technician: TechnicianName
    name: words(60) | None = None
    phone: words(20) | None = None
    skills: Skills | None = None
    areas: Areas | None = None
    active: bool | None = None

    def run(self, db: Session) -> dict:
        old = rows.shape(find_technician(db, self.technician))
        new = schedule.save_technician(db, self.given("technician"), old["id"])
        status = {True: "Can be given visits", False: "Paused, no new visits"}
        facts = [
            fact("Name", new["name"], old["name"]),
            fact("Phone", new["phone"], old["phone"]),
            fact("Can do", _skills(new["skills"]), _skills(old["skills"])),
            fact("Goes to", ", ".join(new["areas"]), ", ".join(old["areas"])),
            fact("Status", status[new["active"]], status[old["active"]]),
        ]
        if not any(facts):
            raise ApiError("not_allowed_now", f"Nothing would change for {old['name']}.")
        return shown(f"Change {old['name']}'s details", old["name"], *facts)


def _hours_on(db: Session, technician_id: int, day: date) -> str:
    """ "9:00 am to 1:00 pm", or "Off" """
    begins, ends = times.day_range(day)
    mine = (Availability.technician_id == technician_id, Availability.start_at < ends, Availability.end_at > begins)
    spans = slots.free_spans(list(db.scalars(select(Availability).where(*mine))), [])
    words = [f"{times.clock(times.local(start).time())} to {times.clock(times.local(end).time())}" for start, end in spans]
    return ", ".join(words) or "Off"


class SetHours(Step):
    """The working hours of whole days, instead of whatever is there. Null start and end is time off. Up to 62 days."""

    do: Literal["set_hours"]
    technicians: list[TechnicianName] = Field(min_length=1, max_length=50, description='Names, or ["everyone"]')
    first: date
    last: date = Field(description="The same as first for one day")
    start: time | None = Field(None, description="On the hour or half hour, such as 09:00. Null for time off")
    end: time | None = None
    weekdays: list[Literal[DAYS]] | None = Field(None, description="Only these. Null: every day but Sunday, or the one day")

    def run(self, db: Session) -> dict:
        if [name.lower() for name in self.technicians] == [EVERYONE]:
            people = list(db.scalars(select(Technician).where(Technician.active).order_by(Technician.id)))
        else:
            people = [find_technician(db, name) for name in self.technicians]
        if (self.start is None) != (self.end is None):
            raise ApiError("invalid_input", "Give both start and end, or neither for time off.")
        hours = (self.start, self.end) if self.start else None
        names, one_day = [person.name for person in people], self.first == self.last
        before = _hours_on(db, people[0].id, self.first) if one_day and len(people) == 1 else None
        only = {DAYS.index(day) for day in self.weekdays} if self.weekdays else None
        schedule.set_days(db, [person.id for person in people], self.first, self.last, hours, only)
        days = times.day_in_words(self.first)
        if not one_day:
            days += f" to {times.day_in_words(self.last)}"
            days += f", only {', '.join(day.capitalize() for day in self.weekdays)}" if self.weekdays else ", without Sundays"
        who = names[0] if len(names) == 1 else "everyone" if len(names) > 3 else " and ".join([", ".join(names[:-1]), names[-1]])
        return shown(
            f"Set the hours of {who}" if hours else f"Give {who} time off",
            " ".join(names),
            fact("Days", days),
            fact("Hours", f"{times.clock(self.start)} to {times.clock(self.end)}" if hours else "Off", before),
        )


# The catalogue


def _on(active: bool) -> str:
    return "Customers can get it" if active else "Paused, not offered"


def _catalogue_facts(new: dict, old: dict | None = None) -> list[dict | None]:
    old = old or {}
    had = lambda name, words: words(old[name]) if old else None  # noqa: E731
    hours = lambda minutes: f"{minutes / 60:g} hours" if minutes != 60 else "1 hour"  # noqa: E731
    facts = [
        fact("Name", new["name"], old["name"]) if old else None,
        fact("Customers also say", ", ".join(new["other_names"]), had("other_names", ", ".join)),
        fact("Price", rupees(new["price"]), had("price", rupees)),
    ]
    if "skill" in new:
        facts += [
            fact("Visit fee", rupees(new["visit_fee"]), had("visit_fee", rupees)),
            fact("Takes", hours(new["duration_min"]), had("duration_min", hours)),
            fact("Needs", SKILLS[new["skill"]], had("skill", SKILLS.get)),
        ]
    else:
        facts += [fact("Size", new["size"], old.get("size")), fact("In stock", new["stock"], old.get("stock"))]
    return [*facts, fact("Status", _on(new["active"]), _on(old["active"]) if old else _on(True))]


def _changed(old: dict, new: dict) -> dict:
    facts = _catalogue_facts(new, old)
    if not any(facts):
        raise ApiError("not_allowed_now", f"Nothing would change for {old['name']}.")
    return shown(f"Change {old['name']}", old["name"], *facts, skill=new.get("skill"), item=new["name"])


class AddService(Step):
    """A new service for customers. Prices are the owner's own numbers."""

    do: Literal["add_service"]
    name: words(80)
    other_names: Names = Field([], description="Words customers use for it, also in Roman Urdu")
    skill: Skill
    duration_min: Minutes
    price: Rupees
    visit_fee: Rupees

    def run(self, db: Session) -> dict:
        new = catalogue.save_service(db, self.given())
        return shown(f"Add the service {new['name']}", new["name"], *_catalogue_facts(new), skill=new["skill"], item=new["name"])


class EditService(Step):
    """Change a service. Null stays as it is. other_names is the whole new list. active: false stops offering it."""

    do: Literal["edit_service"]
    service_id: int
    name: words(80) | None = None
    other_names: Names | None = None
    skill: Skill | None = None
    duration_min: Minutes | None = None
    price: Rupees | None = None
    visit_fee: Rupees | None = None
    active: bool | None = None

    def run(self, db: Session) -> dict:
        old = rows.shape(rows.find(db, Service, self.service_id))
        return _changed(old, catalogue.save_service(db, self.given("service_id"), self.service_id))


class AddProduct(Step):
    """A new product for customers."""

    do: Literal["add_product"]
    name: words(80)
    other_names: Names = Field([], description="Words customers use for it, also in Roman Urdu")
    size: words(40) | None = None
    price: Rupees
    stock: Stock

    def run(self, db: Session) -> dict:
        new = catalogue.save_product(db, self.given())
        return shown(f"Add the product {new['name']}", new["name"], *_catalogue_facts(new), item=new["name"])


class EditProduct(Step):
    """Change a product. Null stays as it is. add_stock for goods that arrived, stock for a new count."""

    do: Literal["edit_product"]
    product_id: int
    name: words(80) | None = None
    other_names: Names | None = None
    size: words(40) | None = None
    price: Rupees | None = None
    stock: Stock | None = None
    add_stock: MoreStock | None = None
    active: bool | None = None

    def run(self, db: Session) -> dict:
        old = rows.shape(rows.find(db, Product, self.product_id))
        return _changed(old, catalogue.save_product(db, self.given("product_id"), self.product_id))


class AddAnswer(Step):
    """An answer the customers' AI may give. In English: it answers in the customer's language."""

    do: Literal["add_answer"]
    question: words(200)
    answer: words(1000)

    def run(self, db: Session) -> dict:
        new = guide.save_answer(db, self.given())
        return shown("Add an answer for customers", new["question"], fact("Customer asks", new["question"]), fact("The AI answers", new["answer"]))


class EditAnswer(Step):
    """Change an answer. Null stays as it is. active: false stops using it."""

    do: Literal["edit_answer"]
    answer_id: int
    question: words(200) | None = None
    answer: words(1000) | None = None
    active: bool | None = None

    def run(self, db: Session) -> dict:
        old = rows.shape(rows.find(db, Faq, self.answer_id))
        new = guide.save_answer(db, self.given("answer_id"), self.answer_id)
        status = {True: "The AI can use it", False: "Not used"}
        facts = [
            fact("Customer asks", new["question"], old["question"]),
            fact("The AI answers", new["answer"], old["answer"]),
            fact("Status", status[new["active"]], status[old["active"]]),
        ]
        if not any(facts):
            raise ApiError("not_allowed_now", "Nothing would change in this answer.")
        return shown(f"Change the answer to: {old['question']}", old["question"], *facts)
