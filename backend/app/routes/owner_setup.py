"""What the owner sets up: the catalogue, the schedule and the answers. See docs/API.md, sections 6 and 7."""

from datetime import date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app import times
from app.routes.auth import signed_in
from app.routes.owner import Db, Limit, Offset
from app.schemas import (
    Answer,
    AnswerList,
    Availability,
    AvailabilityList,
    Product,
    ProductList,
    Service,
    ServiceList,
    Technician,
    TechnicianList,
)
from app.services import catalogue, guide, schedule

router = APIRouter(prefix="/api/owner", tags=["owner setup"], dependencies=[Depends(signed_in)])


def text(longest: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=longest)]


def _once(values: list[str]) -> list[str]:
    """Without repeating one, whatever the capital letters."""
    return list({value.lower(): value for value in reversed(values)}.values())[::-1]


def _half_hours(minutes: int) -> int:
    if minutes % 30:
        raise ValueError("Choose a multiple of 30 minutes, such as 60 or 90.")
    return minutes


Rupees = Annotated[int, Field(ge=0, le=10_000_000)]
Stock = Annotated[int, Field(ge=0, le=100_000)]
Minutes = Annotated[int, Field(ge=30, le=480), AfterValidator(_half_hours)]  # visits start on the half hour
Names = Annotated[list[text(60)], Field(max_length=20), AfterValidator(_once)]
Skill = Literal["ac", "geyser", "plumbing", "electrical"]
Skills = Annotated[list[Skill], Field(min_length=1), AfterValidator(_once)]
Areas = Annotated[list[text(60)], Field(min_length=1, max_length=30), AfterValidator(_once)]


class Body(BaseModel):
    """A field we don't know is refused, so a typing mistake is never ignored."""

    model_config = ConfigDict(extra="forbid")


class Changes(Body):
    """Every field may be left out, but not sent as null. Only what was sent is changed."""

    def sent(self) -> dict:
        return self.model_dump(exclude_unset=True)


# The catalogue


class NewService(Body):
    name: text(80)
    other_names: Names = []
    skill: Skill
    duration_min: Minutes
    price: Rupees
    visit_fee: Rupees
    active: bool = True


class ServiceChanges(Changes):
    name: text(80) = None
    other_names: Names = None
    skill: Skill = None
    duration_min: Minutes = None
    price: Rupees = None
    visit_fee: Rupees = None
    active: bool = None


class NewProduct(Body):
    name: text(80)
    other_names: Names = []
    size: text(40) | None = None
    price: Rupees
    stock: Stock
    active: bool = True


class ProductChanges(Changes):
    name: text(80) = None
    other_names: Names = None
    size: text(40) | None = None
    price: Rupees = None
    stock: Stock = None
    add_stock: Annotated[int, Field(ge=-1000, le=1000)] = None
    active: bool = None


@router.get("/services")
def list_services(db: Db, limit: Limit = 50, offset: Offset = 0) -> ServiceList:
    return catalogue.list_services(db, limit, offset)


@router.post("/services", status_code=201)
def add_service(body: NewService, db: Db) -> Service:
    return catalogue.save_service(db, body.model_dump())


@router.patch("/services/{id}")
def edit_service(id: int, body: ServiceChanges, db: Db) -> Service:
    return catalogue.save_service(db, body.sent(), id)


@router.get("/products")
def list_products(db: Db, limit: Limit = 50, offset: Offset = 0) -> ProductList:
    return catalogue.list_products(db, limit, offset)


@router.post("/products", status_code=201)
def add_product(body: NewProduct, db: Db) -> Product:
    return catalogue.save_product(db, body.model_dump())


@router.patch("/products/{id}")
def edit_product(id: int, body: ProductChanges, db: Db) -> Product:
    return catalogue.save_product(db, body.sent(), id)


# The answers the AI may give


class NewAnswer(Body):
    question: text(200)
    answer: text(1000)
    active: bool = True


class AnswerChanges(Changes):
    question: text(200) = None
    answer: text(1000) = None
    active: bool = None


@router.get("/faqs")
def list_answers(db: Db, limit: Limit = 50, offset: Offset = 0) -> AnswerList:
    return guide.list_answers(db, limit, offset)


@router.post("/faqs", status_code=201)
def add_answer(body: NewAnswer, db: Db) -> Answer:
    return guide.save_answer(db, body.model_dump())


@router.patch("/faqs/{id}")
def edit_answer(id: int, body: AnswerChanges, db: Db) -> Answer:
    return guide.save_answer(db, body.sent(), id)


# The schedule


class NewTechnician(Body):
    name: text(60)
    phone: text(20)
    skills: Skills
    areas: Areas
    active: bool = True


class TechnicianChanges(Changes):
    name: text(60) = None
    phone: text(20) = None
    skills: Skills = None
    areas: Areas = None
    active: bool = None


class NewAvailability(Body):
    technician_id: int
    start_at: datetime
    end_at: datetime
    blocked: bool


class Hours(Body):
    start: time
    end: time


class DayHours(Body):
    """hours is null for a day off."""

    technician_ids: Annotated[list[int], Field(min_length=1, max_length=100)]
    first: date
    last: date
    hours: Hours | None


@router.get("/technicians")
def list_technicians(db: Db, limit: Limit = 50, offset: Offset = 0) -> TechnicianList:
    return schedule.list_technicians(db, limit, offset)


@router.post("/technicians", status_code=201)
def add_technician(body: NewTechnician, db: Db) -> Technician:
    return schedule.save_technician(db, body.model_dump())


@router.patch("/technicians/{id}")
def edit_technician(id: int, body: TechnicianChanges, db: Db) -> Technician:
    return schedule.save_technician(db, body.sent(), id)


@router.get("/availability")
def list_availability(
    db: Db, first: Annotated[date, Query(alias="from")], last: Annotated[date, Query(alias="to")]
) -> AvailabilityList:
    return schedule.list_entries(db, first, last)


@router.put("/availability/days")
def set_days(body: DayHours, db: Db) -> AvailabilityList:
    hours = (body.hours.start, body.hours.end) if body.hours else None
    return schedule.set_days(db, body.technician_ids, body.first, body.last, hours)


@router.post("/availability", status_code=201)
def add_availability(body: NewAvailability, db: Db) -> Availability:
    start, end = times.local(body.start_at), times.local(body.end_at)
    return schedule.add_entry(db, body.technician_id, start, end, body.blocked)


@router.delete("/availability/{id}", status_code=204)
def remove_availability(id: int, db: Db) -> None:
    schedule.remove_entry(db, id)
