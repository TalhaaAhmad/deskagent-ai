"""The shared shapes in docs/API.md. Change that file first, then this one."""

from typing import Literal

from pydantic import BaseModel

State = Literal["collecting", "choosing_slot", "reviewing", "reviewing_change", "confirmed", "handed_over"]
MissingField = Literal["name", "phone", "area", "address", "start_at"]


class Message(BaseModel):
    id: int
    sender: Literal["customer", "ai", "person", "system"]
    text: str
    created_at: str


class Slot(BaseModel):
    start_at: str
    end_at: str


class Customer(BaseModel):
    name: str | None
    phone: str | None
    area: str | None
    address: str | None


class Booking(BaseModel):
    service_id: int
    service_name: str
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
    type: Literal["reschedule", "cancel"]
    old_start_at: str | None
    new_start_at: str | None


class ChatReply(BaseModel):
    """What POST /api/conversations/{id}/messages returns."""

    message: Message | None
    state: State
    slots: list[Slot]
    draft: Draft | None
    change: Change | None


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


class ServiceList(BaseModel):
    items: list[Service]
    total: int


class ProductList(BaseModel):
    items: list[Product]
    total: int
