"""Technicians, their working hours and their time off."""

from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import times
from app.db.connection import transaction
from app.db.models import Availability, Booking, Customer, Request, Service, Technician
from app.errors import ApiError
from app.services import reference, requests, rows

LONGEST_LIST = 62  # days
SUNDAY = 6

# Each change here takes the booking lock, because a customer may be confirming a time at the same moment.


def list_technicians(db: Session, limit: int = 50, offset: int = 0) -> dict:
    return rows.page(db, Technician, limit, offset)


def save_technician(db: Session, values: dict, id: int | None = None) -> dict:
    values = dict(values)
    if "phone" in values:
        values["phone"] = requests.owner_phone(values["phone"])
    with transaction(db, lock=True):
        person = rows.find(db, Technician, id) if id else Technician()
        saved = rows.save(db, person, values, lambda person: _can_still_go(db, person))
    reference.forget()
    return saved


def _can_still_go(db: Session, person: Technician) -> None:
    """Nobody may lose a skill, an area or their work while a customer waits for them."""
    if person.id is None:
        return
    planned = db.execute(
        _visits_of(person.id).add_columns(Service.skill, Customer.area).where(Booking.end_at > times.now())
    )
    for visit in planned:
        if not (person.active and visit.skill in person.skills and visit.area in person.areas):
            raise ApiError("technician_busy", f"{person.name} has visit {visit.reference}. Change its technician first.")


def _visits_of(technician_id: int):
    """Visits that still have to happen."""
    return (
        select(Request.reference, Booking.start_at, Booking.end_at)
        .join(Booking, Booking.request_id == Request.id)
        .join(Service, Service.id == Booking.service_id)
        .join(Customer, Customer.id == Request.customer_id)
        .where(Request.status == "confirmed", Booking.technician_id == technician_id)
        .order_by(Booking.start_at)
    )


# Working hours, and time off


def _entry(row: Availability) -> dict:
    return {**rows.shape(row), "start_at": times.to_api(row.start_at), "end_at": times.to_api(row.end_at)}


def _overlaps(begins: datetime, ends: datetime) -> tuple:
    return Availability.start_at < ends, Availability.end_at > begins


def list_entries(db: Session, first: date, last: date) -> dict:
    """Everything that touches these days, both included."""
    if not 0 <= (last - first).days < LONGEST_LIST:
        raise ApiError("invalid_input", f"Choose up to {LONGEST_LIST} days.", {"to": "Choose a later day."})
    query = select(Availability).where(*_overlaps(times.day_range(first)[0], times.day_range(last)[1]))
    found = db.scalars(query.order_by(Availability.start_at, Availability.technician_id))
    items = [_entry(row) for row in found]
    return {"items": items, "total": len(items)}


def add_entry(db: Session, technician_id: int, start: datetime, end: datetime, blocked: bool) -> dict:
    """Working hours for one day, or time off of any length."""
    if start >= end:
        raise ApiError("invalid_input", "It must end after it starts.", {"end_at": "Choose a later time."})
    if not blocked:
        _check_hours(start, end)
    with transaction(db, lock=True):
        person = rows.find(db, Technician, technician_id)
        same = select(Availability.id).where(
            Availability.technician_id == technician_id, Availability.blocked == blocked, *_overlaps(start, end)
        )
        if db.scalar(same.limit(1)):
            what = "time off" if blocked else "working hours"
            raise ApiError("not_allowed_now", f"{person.name} already has {what} then. Remove that first.")
        if blocked:
            _is_not_needed(db, person, start, end)
        entry = Availability(technician_id=technician_id, start_at=start, end_at=end, blocked=blocked)
        db.add(entry)
        db.flush()
        saved = _entry(entry)
    return saved


def set_days(
    db: Session,
    technician_ids: list[int],
    first: date,
    last: date,
    hours: tuple[time, time] | None,
    weekdays: set[int] | None = None,
) -> dict:
    """These hours and nothing else on each of these days, for everybody named. None is a day off.

    All of it is saved, or none. weekdays holds the ones that are meant, from 0 for Monday. Without it, Sundays are
    left out, unless only one day is meant.
    """
    count = (last - first).days + 1
    if not 1 <= count <= LONGEST_LIST:
        raise ApiError("invalid_input", f"Choose up to {LONGEST_LIST} days.", {"last": "Choose another day."})
    days = [first + timedelta(days=n) for n in range(count)]
    if weekdays is not None:
        days = [day for day in days if day.weekday() in weekdays]
    elif count > 1:
        days = [day for day in days if day.weekday() != SUNDAY]
    if hours and hours[0] >= hours[1]:
        raise ApiError("invalid_input", "It must end after it starts.", {"end": "Choose a later time."})
    with transaction(db, lock=True):
        people = [rows.find(db, Technician, id) for id in dict.fromkeys(technician_ids)]
        for person in people:
            for day in days:
                _set_day(db, person, day, hours)
    return list_entries(db, first, last)


def _set_day(db: Session, person: Technician, day: date, hours: tuple[time, time] | None) -> None:
    begins, ends = times.day_range(day)
    start, end = (times.local(datetime.combine(day, hour)) for hour in hours) if hours else (ends, ends)
    if hours:
        _check_hours(start, end)
    for closed_from, closed_until in ((begins, start), (end, ends)):
        closed_from = max(closed_from, times.now())  # what is over stays as it was
        if closed_from < closed_until:
            _is_not_needed(db, person, closed_from, closed_until)

    mine = (Availability.technician_id == person.id, *_overlaps(begins, ends))
    off = db.execute(select(Availability.start_at, Availability.end_at).where(*mine, Availability.blocked)).all()
    # Time off that lasts longer keeps its other days.
    kept = [part for since, until in off for part in ((since, begins), (ends, until)) if part[0] < part[1]]
    db.execute(delete(Availability).where(*mine))
    db.add_all(Availability(technician_id=person.id, start_at=a, end_at=b, blocked=True) for a, b in kept)
    if hours:
        db.add(Availability(technician_id=person.id, start_at=start, end_at=end, blocked=False))
    db.flush()


def _check_hours(start: datetime, end: datetime) -> None:
    """The times a customer can choose are counted from the start, and visits begin on the hour or half hour."""
    if start.date() != end.date():
        raise ApiError("invalid_input", "Add each working day by itself.", {"end_at": "Choose the same day."})
    if start.minute not in (0, 30) or start.second:
        raise ApiError(
            "invalid_input", "Work starts on the hour or half hour.", {"start_at": "Choose a time such as 9:00 or 9:30."}
        )


def remove_entry(db: Session, id: int) -> None:
    with transaction(db, lock=True):
        entry = rows.find(db, Availability, id)
        if not entry.blocked:
            _is_not_needed(db, db.get(Technician, entry.technician_id), entry.start_at, entry.end_at)
        db.delete(entry)


def _is_not_needed(db: Session, person: Technician, start: datetime, end: datetime) -> None:
    visit = db.execute(_visits_of(person.id).where(Booking.start_at < end, Booking.end_at > start).limit(1)).first()
    if visit:
        raise ApiError(
            "technician_busy",
            f"{person.name} has visit {visit.reference} then. Move it or change its technician first.",
        )
