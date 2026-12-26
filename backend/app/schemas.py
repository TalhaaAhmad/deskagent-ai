"""The shared shapes in docs/API.md. Change that file first, then this one."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

State = Literal["collecting", "choosing_slot", "reviewing", "reviewing_change", "confirmed", "handed_over"]
NextStep = Literal["assign", "pack", "finish", "done"]
MissingField = Literal["name", "phone", "area", "address", "start_at"]


Card = Literal["times", "details", "summary", "change", "products", "services", "booking", "danger"]


class Message(BaseModel):
    """work is what the AI did for this answer, and card the live part it showed under it.
    tap is set on a customer's message that was a tap and not words, such as choose_slot.
    voice: it is a voice message, and text is what is said in it."""

    id: int
    sender: Literal["customer", "ai", "person", "system"]
    text: str
    created_at: str
    work: str | None = None
    card: Card | None = None
    tap: str | None = None
    voice: bool = False


class Heard(BaseModel):
    text: str


class Recorded(Heard):
    """A recording that is kept, and what was said in it. The message that sends it brings the id."""

    recording_id: int


class Slot(BaseModel):
    start_at: str
    end_at: str


class Day(BaseModel):
    """slots is empty when nobody is free that day."""

    date: str
    slots: list[Slot]


class Customer(BaseModel):
    name: str | None
    phone: str | None
    area: str | None
    address: str | None


class Booking(BaseModel):
    service_id: int
    service_name: str
    skill: str
    problem: str
    start_at: str | None
    end_at: str | None
    price: int
    visit_fee: int


class OrderItem(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: int
    line_total: int


class Draft(BaseModel):
    id: int
    version: int
    missing: list[MissingField]
    details_checked: bool
    customer: Customer
    booking: Booking | None
    order_items: list[OrderItem]
    total: int


class TechnicianName(BaseModel):
    id: int
    name: str


class Request(BaseModel):
    id: int
    reference: str
    version: int
    status: Literal["confirmed", "completed", "cancelled"]
    type: Literal["visit", "order", "both"]
    needs: list[Literal["technician", "packing"]]
    next_step: NextStep
    order_status: Literal["to_pack", "packed"] | None
    customer: Customer
    booking: Booking | None
    order_items: list[OrderItem]
    total: int
    technician: TechnicianName | None
    conversation_id: int
    confirmed_at: str


class Change(BaseModel):
    id: int
    request_id: int
    reference: str
    summary: str
    skill: str | None
    type: Literal["reschedule", "cancel"]
    old_start_at: str | None
    new_start_at: str | None


class ServiceChoice(BaseModel):
    id: int
    name: str
    skill: str
    duration_min: int
    price: int
    visit_fee: int


class ProductOffer(BaseModel):
    """A product in the chat. left is only known when few are left, and quantity is what the draft holds."""

    id: int
    name: str
    size: str | None
    price: int
    in_stock: bool
    left: int | None
    quantity: int


class Screen(BaseModel):
    """What the customer sees under the messages. The AI chooses it, and the server fills it in."""

    state: State
    days: list[Day]
    draft: Draft | None
    change: Change | None
    suggestions: list[str] = []
    form: bool = False
    services: list[ServiceChoice] = []
    products: list[ProductOffer] = []
    request: Request | None = None


class ChatReply(Screen):
    """What POST /api/conversations/{id}/messages returns."""

    message: Message | None


class User(BaseModel):
    """Who is signed in to the dashboard."""

    id: int
    name: str
    email: str
    role: Literal["owner", "staff"]


class NewConversation(BaseModel):
    id: int
    token: str
    state: State
    messages: list[Message]


class Conversation(Screen):
    """request is the newest one of this chat, whatever is shown now."""

    id: int
    messages: list[Message]


class HandedOver(BaseModel):
    message: Message
    state: State


class Confirmed(BaseModel):
    message: Message
    state: State
    request: Request


class RequestRow(BaseModel):
    """One line of the owner's list."""

    id: int
    reference: str
    customer_name: str
    summary: str
    skill: str | None
    type: Literal["visit", "order", "both"]
    start_at: str | None
    technician: TechnicianName | None
    total: int
    status: Literal["confirmed", "completed", "cancelled"]
    needs: list[Literal["technician", "packing"]]
    next_step: NextStep


class StepCounts(BaseModel):
    all: int
    assign: int
    pack: int
    finish: int
    done: int


class RequestList(BaseModel):
    items: list[RequestRow]
    total: int
    counts: StepCounts


class ChatRow(BaseModel):
    """One chat in the owner's list."""

    id: int
    customer_name: str | None
    last_message: str
    last_message_at: str
    status: Literal["ai", "waiting", "person", "finished"]
    handover_reason: Literal["danger", "unclear", "customer_asked", "unusual_request"] | None
    handover_summary: str | None
    waiting_since: str | None


class ChatList(BaseModel):
    items: list[ChatRow]
    total: int
    waiting: int


class OwnerChat(ChatRow):
    customer: Customer
    messages: list[Message]
    requests: list[RequestRow]


class TechnicianNames(BaseModel):
    items: list[TechnicianName]


class TodayRow(RequestRow):
    version: int
    area: str
    end_at: str | None
    parts: str


class VisitToAssign(TodayRow):
    free: list[TechnicianName]


class TodayTechnician(BaseModel):
    id: int
    name: str
    skills: list[str]
    off: bool


class TodayCounts(BaseModel):
    visits: int
    unassigned: int
    orders_to_pack: int
    waiting_chats: int


class Today(BaseModel):
    date: str
    is_today: bool
    opens_at: str | None
    closes_at: str | None
    counts: TodayCounts
    technicians: list[TodayTechnician]
    visits: list[TodayRow]
    to_assign: list[VisitToAssign]
    orders_to_pack: list[TodayRow]
    waiting_chats: list[ChatRow]


class PartOfDay(BaseModel):
    """visit is what is booked, or null while the technician is free."""

    start_at: str
    end_at: str
    visit: str | None


class PersonDay(BaseModel):
    id: int
    name: str
    parts: list[PartOfDay]


class TeamDay(BaseModel):
    date: str
    opens_at: str | None
    closes_at: str | None
    people: list[PersonDay]
    to_assign: list[VisitToAssign]


class Sales(BaseModel):
    requests: int
    total: int


class BestService(BaseModel):
    name: str
    visits: int
    total: int


class BestProduct(BaseModel):
    name: str
    sold: int
    total: int


class Figures(BaseModel):
    first: str
    last: str
    sales: Sales
    completed: Sales
    cancelled: Sales
    best_services: list[BestService]
    best_products: list[BestProduct]


class OwnerCard(BaseModel):
    """What the owner sees and can press under the AI's answer. The AI chooses it, and the server fills it in.
    Only the field that type names is set."""

    type: Literal["team", "orders", "stock", "requests", "figures"]
    team: TeamDay | None = None
    orders: list[TodayRow] = []
    stock: list["Product"] = []
    requests: list[RequestRow] = []
    figures: Figures | None = None


class Fact(BaseModel):
    """before is what the value replaces."""

    name: str
    value: str
    before: str | None = None


class ShownStep(BaseModel):
    """One step of a plan, as the owner checks it. text is a message to a customer, in full.
    skill and item choose the drawing. serious: it can't be taken back."""

    model_config = ConfigDict(extra="forbid")

    do: str
    title: str
    about: str
    facts: list[Fact]
    text: str | None = None
    skill: str | None = None
    item: str | None = None
    serious: bool = False


class Plan(BaseModel):
    """What the owner's AI wants to do. steps goes back to the server unchanged with the owner's yes, and shown is
    what the owner said yes to."""

    steps: list[dict]
    shown: list[ShownStep]


class PlanResult(BaseModel):
    """done is false when a step would now do something else. Then nothing happened, and shown holds the new facts."""

    done: bool
    shown: list[ShownStep]


class PreparedForChat(Plan):
    """A plan nobody asked for: the next step for a chat that waits for the owner. text says why."""

    conversation_id: int
    customer_name: str | None
    last_message: str
    text: str


class PreparedList(BaseModel):
    items: list[PreparedForChat]


class AssistantReply(BaseModel):
    text: str
    card: OwnerCard | None = None
    plan: Plan | None = None
    suggestions: list[str]


class Service(BaseModel):
    id: int
    name: str
    other_names: list[str]
    skill: str
    duration_min: int
    price: int
    visit_fee: int
    active: bool
    updated_at: str


class Product(BaseModel):
    id: int
    name: str
    other_names: list[str]
    size: str | None
    price: int
    stock: int
    active: bool
    updated_at: str


class Technician(BaseModel):
    id: int
    name: str
    phone: str
    skills: list[str]
    areas: list[str]
    active: bool


class TechnicianList(BaseModel):
    items: list[Technician]
    total: int


class Availability(BaseModel):
    """Working hours, or time off when blocked is true."""

    id: int
    technician_id: int
    start_at: str
    end_at: str
    blocked: bool


class AvailabilityList(BaseModel):
    items: list[Availability]
    total: int


class Answer(BaseModel):
    id: int
    question: str
    answer: str
    active: bool


class AnswerList(BaseModel):
    items: list[Answer]
    total: int


class Days(BaseModel):
    """More free times, in the shape of the chat."""

    days: list[Day]


class ProductChoice(BaseModel):
    id: int
    name: str
    size: str | None
    price: int
    in_stock: bool


class Catalogue(BaseModel):
    """What customers may choose from."""

    services: list[ServiceChoice]
    products: list[ProductChoice]
    areas: list[str]


class ServiceList(BaseModel):
    items: list[Service]
    total: int


class ProductList(BaseModel):
    items: list[Product]
    total: int


OwnerCard.model_rebuild()  # Product is described after it
