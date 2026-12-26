"""Every table. After a change here, make a migration. See AGENTS.md in this folder.

Money is whole rupees. A draft is a Request with status "draft", and
Request.status is the only status a request has.
"""

from datetime import datetime

from sqlalchemy import ARRAY, CheckConstraint, DateTime, ForeignKey, MetaData, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Fixed names, so a migration can find a constraint again later.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True), list[str]: ARRAY(Text), dict: JSONB}


def one_of(column: str, *values: str) -> CheckConstraint:
    allowed = ", ".join(f"'{value}'" for value in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=column)


class Customer(Base):
    """Empty until the customer gives the details."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None]
    phone: Mapped[str | None] = mapped_column(index=True)
    area: Mapped[str | None]
    address: Mapped[str | None]
    language: Mapped[str | None]
    checked: Mapped[bool] = mapped_column(server_default="false")  # they saw these details in the form and agreed


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_min > 0", name="duration_min"),
        CheckConstraint("price >= 0", name="price"),
        CheckConstraint("visit_fee >= 0", name="visit_fee"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    other_names: Mapped[list[str]] = mapped_column(server_default="{}")
    skill: Mapped[str]
    duration_min: Mapped[int]
    price: Mapped[int]
    visit_fee: Mapped[int]
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price"),
        CheckConstraint("stock >= 0", name="stock"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    other_names: Mapped[list[str]] = mapped_column(server_default="{}")
    size: Mapped[str | None]
    price: Mapped[int]
    stock: Mapped[int]
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class Technician(Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    phone: Mapped[str]
    skills: Mapped[list[str]] = mapped_column(server_default="{}")
    areas: Mapped[list[str]] = mapped_column(server_default="{}")
    active: Mapped[bool] = mapped_column(server_default=text("true"))


class Availability(Base):
    """Working hours, or time off when blocked is true."""

    __tablename__ = "availability"
    __table_args__ = (
        CheckConstraint("start_at < end_at", name="times"),
        UniqueConstraint("technician_id", "start_at", "blocked"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    technician_id: Mapped[int] = mapped_column(ForeignKey("technicians.id"))
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    blocked: Mapped[bool] = mapped_column(server_default=text("false"))


class Conversation(Base):
    """state is what the customer's screen shows. status is who is handling the chat."""

    __tablename__ = "conversations"
    __table_args__ = (
        one_of("channel", "web", "form", "phone"),  # phone: the owner booked for somebody who called
        one_of("state", "collecting", "choosing_slot", "reviewing", "reviewing_change", "confirmed", "handed_over"),
        one_of("status", "ai", "waiting", "person", "finished"),
        one_of("handover_reason", "danger", "unclear", "customer_asked", "unusual_request"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    channel: Mapped[str]
    token_hash: Mapped[str]
    state: Mapped[str] = mapped_column(server_default="collecting")
    status: Mapped[str] = mapped_column(server_default="ai")
    handover_reason: Mapped[str | None]
    handover_summary: Mapped[str | None]  # what the AI tells the team
    handed_over_at: Mapped[datetime | None]
    owner_note: Mapped[str | None]  # what the owner told the customer's AI to do in this chat
    prepared: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))  # the plan the owner's AI suggests while the chat waits: text, steps and shown
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Message(Base):
    """response is the JSON reply to a customer's message, for when the same message is sent again."""

    __tablename__ = "messages"
    __table_args__ = (
        one_of("sender", "customer", "ai", "person", "system"),
        UniqueConstraint("conversation_id", "client_message_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    sender: Mapped[str]
    text: Mapped[str]
    client_message_id: Mapped[str | None]
    response: Mapped[dict | None]
    voice: Mapped[bool] = mapped_column(server_default="false")  # the customer recorded it, or it answers a recording
    recording_id: Mapped[int | None] = mapped_column(ForeignKey("recordings.id"), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Recording(Base):
    """The sound of a voice message. It has its own table, so reading a chat never loads it. text is what was said."""

    __tablename__ = "recordings"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    kind: Mapped[str]  # such as audio/webm
    sound: Mapped[bytes]
    text: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        one_of("status", "draft", "confirmed", "completed", "cancelled"),
        one_of("order_status", "to_pack", "packed"),
        CheckConstraint("total >= 0", name="total"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str | None] = mapped_column(unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    status: Mapped[str] = mapped_column(server_default="draft")
    order_status: Mapped[str | None]
    version: Mapped[int] = mapped_column(server_default="1")
    total: Mapped[int]
    confirmed_at: Mapped[datetime | None]
    # What the owner offered: version, technician_id, and price with its service_id when it isn't the usual one.
    offer: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))


class Booking(Base):
    """The visit in a request, with the prices the customer saw."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price"),
        CheckConstraint("visit_fee >= 0", name="visit_fee"),
        CheckConstraint("start_at < end_at", name="times"),
        # One technician can't have two visits at once. Clear technician_id when a visit is cancelled.
        ExcludeConstraint(
            (text("technician_id"), "="),
            (text("tstzrange(start_at, end_at)"), "&&"),
            where=text("technician_id IS NOT NULL"),
            using="gist",
            name="bookings_no_overlap",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"), unique=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    technician_id: Mapped[int | None] = mapped_column(ForeignKey("technicians.id"))
    start_at: Mapped[datetime | None]
    end_at: Mapped[datetime | None]
    address: Mapped[str | None]
    problem: Mapped[str] = mapped_column(server_default="")
    price: Mapped[int]
    visit_fee: Mapped[int]


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_price >= 0", name="unit_price"),
        UniqueConstraint("request_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]
    unit_price: Mapped[int]


class Change(Base):
    """A new time or a cancellation, waiting for the customer to press Confirm."""

    __tablename__ = "changes"
    __table_args__ = (one_of("type", "reschedule", "cancel"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"))
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    type: Mapped[str]
    new_start_at: Mapped[datetime | None]
    request_version: Mapped[int]
    confirmed_at: Mapped[datetime | None]


class ToolLog(Base):
    __tablename__ = "tool_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("conversations.id"))
    tool: Mapped[str]
    input: Mapped[dict]
    result: Mapped[dict]
    duration_ms: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Faq(Base):
    __tablename__ = "faqs"

    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str]
    answer: Mapped[str]
    active: Mapped[bool] = mapped_column(server_default=text("true"))


class User(Base):
    __tablename__ = "users"
    __table_args__ = (one_of("role", "owner", "staff"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]
