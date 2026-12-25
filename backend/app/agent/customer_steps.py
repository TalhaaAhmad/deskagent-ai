"""The steps of a plan that reach a customer: a message, an offer, a booking, and giving the chat back to the AI."""

from typing import Literal

from pydantic import Field
from sqlalchemy.orm import Session

from app import times
from app.agent.steps import Item, Step, TechnicianName, fact, find_technician, rupees, shown
from app.errors import ApiError
from app.fields import Rupees, words
from app.services import conversations, inbox, reference, requests, slots

# These are written for customers. The owner reads them in the dashboard's language.
FOR_OWNER = {
    "slot_taken": "Nobody who can do this is free then in this area. Look for another time.",
    "price_changed": "The price in the catalogue just changed. Prepare it again.",
}


def _chat(db: Session, conversation_id: int) -> dict:
    return inbox.get_chat(db, conversation_id)


def _name(chat: dict) -> str:
    return chat["customer_name"] or "the customer"


class Message(Step):
    """Write to a customer in their chat. then: you_answer keeps the chat for the owner. ai_goes_on gives it to the \
customers' AI, which follows the instruction when the customer replies: it can answer, find a time, take the details and \
let the customer confirm a booking. Use ai_goes_on for a question whose answer leads to a booking."""

    do: Literal["message"]
    conversation_id: int
    text: words(1000) = Field(description="In the customer's own language")
    then: Literal["you_answer", "ai_goes_on"]
    instruction: str | None = Field(
        None, max_length=500, description="For ai_goes_on, in English: what to do with the reply, such as what to book"
    )

    def run(self, db: Session) -> dict:
        chat = _chat(db, self.conversation_id)
        inbox.take_over(db, chat["id"])
        inbox.reply(db, chat["id"], self.text)
        then = "You answer in this chat. The AI stays silent"
        if self.then == "ai_goes_on":
            inbox.give_back(db, chat["id"], self.instruction)
            then = f"The AI goes on. {self.instruction or 'It answers as usual.'}"
        return shown(f"Write to {_name(chat)}", _name(chat), fact("Then", then), text=self.text, item="message")


class GiveBack(Step):
    """Let the customers' AI answer in this chat again."""

    do: Literal["give_back"]
    conversation_id: int
    instruction: str | None = Field(None, max_length=500, description="In English: what the owner wants it to do")

    def run(self, db: Session) -> dict:
        chat = _chat(db, self.conversation_id)
        inbox.give_back(db, chat["id"], self.instruction)
        return shown(f"Give {_name(chat)}'s chat back to the AI", _name(chat), fact("It should", self.instruction), item="message")


class _Booking(Step):
    conversation_id: int | None
    name: str | None = Field(None, max_length=60)
    phone: str | None = Field(None, max_length=30)
    area: str | None = Field(None, max_length=60)
    address: str | None = Field(None, max_length=200)
    service_id: int | None = Field(None, description="Null for products alone")
    start_at: str | None = Field(None, description="Such as 2026-12-24T15:00:00+05:00")
    problem: str = Field("", max_length=200, description="What is wrong, brand and size, in a few words")
    order_items: list[Item] = Field([], max_length=30)
    technician: TechnicianName | None = Field(None, description="Who should go, by name. Null: the owner decides later")
    agreed_price: Rupees | None = Field(
        None, description="Only if the owner named another price for the service than the catalogue's. Without visit fee"
    )

    def save(self, db: Session, conversation_id: int) -> dict:
        """The draft, with the technician and the price the owner wants."""
        booking = self.service_id and {"service_id": self.service_id, "start_at": self.start_at, "problem": self.problem}
        details = {"name": self.name, "phone": self.phone, "area": self.area, "address": self.address}
        items = [item.model_dump() for item in self.order_items]
        person = find_technician(db, self.technician) if self.technician and booking else None
        offer = {"technician_id": person and person.id, "price": self.agreed_price if booking else None}
        draft = {"customer": details, "booking": booking or None, "order_items": items}
        try:
            saved = requests.save_draft(db, conversation_id, draft, offer)
        except ApiError as problem:
            raise ApiError(problem.code, FOR_OWNER.get(problem.code, problem.message)) from problem
        if person and saved["booking"]["start_at"]:
            _is_free(db, person.id, person.name, saved)
        return saved

    def facts(self, db: Session, saved: dict, who_fills: str) -> list[dict | None]:
        booking, customer, items = saved["booking"], saved["customer"], saved["order_items"]
        usual = self.agreed_price is not None and booking and _usual_price(db, booking["service_id"])
        products = ", ".join(f"{i['product_name']} x{i['quantity']}" for i in items)
        address, area = customer["address"], customer["area"]
        where = address if address and area and area in address else ", ".join(filter(None, [address, area]))
        return [
            fact("Service", booking and booking["service_name"]),
            fact("Products", products),
            fact("When", booking and (times.in_words(booking["start_at"]) or f"{who_fills} chooses a free time")),
            fact("Where", where if address else f"{who_fills} fills in the address"),
            fact("Phone", customer["phone"] or f"{who_fills} fills in the number"),
            fact("Problem", booking and booking["problem"]),
            fact("Technician", booking and (self.technician or "You choose later")),
            fact("Price", booking and rupees(booking["price"]), usual and rupees(usual)),
            fact("Visit fee", booking and rupees(booking["visit_fee"])),
            fact("Total", rupees(saved["total"])),
        ]


def _usual_price(db: Session, service_id: int) -> int | None:
    return next((item["price"] for item in reference.get(db).services if item["id"] == service_id), None)


def _is_free(db: Session, id: int, name: str, saved: dict) -> None:
    booking = saved["booking"]
    start, end = times.from_api(booking["start_at"]), times.from_api(booking["end_at"])
    wanted = slots.Wanted(saved["id"], booking["skill"], saved["customer"]["area"], start, end)
    free = slots.free_for(db, [wanted])[saved["id"]]
    if id not in [person["id"] for person in free]:
        names = ", ".join(person["name"] for person in free) or "nobody"
        raise ApiError("technician_busy", f"{name} can't take this visit. Free for it: {names}.")


def _what(saved: dict) -> str:
    if saved["booking"]:
        return saved["booking"]["service_name"]
    return ", ".join(item["product_name"] for item in saved["order_items"])


class Offer(_Booking):
    """Send a customer an offer in their chat: your text with the booking under it. It is booked when the customer \
presses Confirm or writes yes. A time or address you leave null is asked from the customer there, by the AI. What the \
chat already knows of the customer's details can be null too."""

    do: Literal["offer"]
    conversation_id: int
    text: words(1000) = Field(description="The message above the offer, in the customer's own language, without the price")

    def run(self, db: Session) -> dict:
        chat = _chat(db, self.conversation_id)
        saved = self.save(db, chat["id"])
        conversations.offer(db, chat["id"], self.text, saved)
        return shown(
            f"Offer {_name(chat)} {_what(saved)}",
            _name(chat),
            *self.facts(db, saved, "The customer"),
            fact("Then", "Booked when the customer says yes or presses Confirm"),
            text=self.text,
            skill=saved["booking"] and saved["booking"]["skill"],
            item=_what(saved),
        )


class Book(_Booking):
    """Book now for a customer who already agreed: in the chat, on the phone or in the shop. conversation_id is null \
for somebody who has no chat. Everything must be known: name, phone, area, address, and the time of a visit. What the \
chat already knows can be null."""

    do: Literal["book"]

    def run(self, db: Session) -> dict:
        chat = _chat(db, self.conversation_id) if self.conversation_id else None
        id = chat["id"] if chat else conversations.start(db, "phone")["id"]
        saved = self.save(db, id)
        if saved["missing"]:
            missing = ", ".join("time" if name == "start_at" else name for name in saved["missing"])
            raise ApiError("draft_incomplete", f"Missing: {missing}. Ask the owner, or send the customer an offer instead.")
        try:
            request = requests.confirm(db, saved["id"], saved["version"])
        except ApiError as problem:
            raise ApiError(problem.code, FOR_OWNER.get(problem.code, problem.message)) from problem
        if chat and chat["status"] in ("waiting", "person"):
            conversations.booked_by_owner(db, id)
        name = request["customer"]["name"]
        return shown(
            f"Book {_what(saved)} for {name}",
            name,
            *self.facts(db, saved, "The customer"),
            skill=saved["booking"] and saved["booking"]["skill"],
            item=_what(saved),
        )
