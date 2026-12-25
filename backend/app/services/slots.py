"""Free times, and the technicians who can take them. The rule is in docs/API.md, section 10."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import any_, func, select
from sqlalchemy.orm import Session

from app import times
from app.db.models import Availability, Booking, Customer, Request, Service, Technician
from app.errors import ApiError

LOOK_AHEAD_DAYS = 14
FURTHEST_DAY = timedelta(days=365)
DAYS_SHOWN = 4
HALF_HOUR = timedelta(minutes=30)


@dataclass
class Visit:
    request_id: int
    technician_id: int | None
    start_at: datetime
    end_at: datetime


@dataclass
class Diary:
    """What the technicians for one service and area are doing over a few days."""

    names: dict[int, str]
    hours: list[Availability]
    visits: list[Visit]

    def free(self, start: datetime, end: datetime) -> list[int]:
        """Technicians who work for the whole visit and have no other visit then."""
        working = {h.technician_id for h in self.hours if not h.blocked and h.start_at <= start and end <= h.end_at}
        off = {h.technician_id for h in self.hours if h.blocked and h.start_at < end and start < h.end_at}
        busy = {v.technician_id for v in self.visits if v.start_at < end and start < v.end_at}
        return sorted(working - off - busy)

    def has_room(self, start: datetime, end: datetime) -> bool:
        """Visits without a technician yet will each need one, so leave enough for them."""
        waiting = [v for v in self.visits if v.technician_id is None and v.start_at < end and start < v.end_at]
        return start > times.now() and len(self.free(start, end)) > len(waiting)

    def is_working_day(self, day: date) -> bool:
        begins, ends = times.day_range(day)
        return any(not h.blocked and begins <= h.start_at < ends for h in self.hours)

    def free_times(self, day: date, length: timedelta, step: timedelta | None = None) -> list[dict]:
        """From opening time, each start one visit, or one step, after the other. The last visit ends by closing time."""
        begins, ends = times.day_range(day)
        today = [h for h in self.hours if not h.blocked and begins <= h.start_at < ends]
        found = []
        if today:
            start, closing = min(h.start_at for h in today), max(h.end_at for h in today)
            while start + length <= closing:
                if self.has_room(start, start + length):
                    found.append({"start_at": times.to_api(start), "end_at": times.to_api(start + length)})
                start += step or length
        return found


def match_area(areas: list[str], words: str | None) -> str | None:
    """ "hayatabad phase 3" -> "Hayatabad". None when we don't go there."""
    wanted = " ".join((words or "").lower().split())
    return next((area for area in areas if area.lower() in wanted), None)


def find_service(db: Session, service_id: int, area: str | None) -> tuple[Service, str | None]:
    """The service, and the area's proper name. Raises invalid_input when we don't offer them."""
    each = select(func.unnest(Technician.areas).label("area")).where(Technician.active).distinct().subquery()
    areas = select(func.array_agg(each.c.area)).scalar_subquery()
    row = db.execute(select(Service, areas).where(Service.id == service_id, Service.active)).one_or_none()
    if row is None:
        raise ApiError("invalid_input", "Ye service nahi mili.", {"service_id": "Choose a service from the list."})
    service, areas = row
    if not area:
        return service, None
    known = match_area(sorted(areas), area)
    if known is None:
        names = ", ".join(sorted(areas))
        raise ApiError("invalid_input", f"Hum sirf in areas mein aate hain: {names}.", {"area": f"Choose from {names}."})
    return service, known


def _visits(db: Session, begins: datetime, ends: datetime) -> list[Visit]:
    """Visits that overlap this time. A completed one still counts: its technician was there."""
    rows = db.execute(
        select(Request.id, Booking.technician_id, Booking.start_at, Booking.end_at)
        .join(Booking, Booking.request_id == Request.id)
        .where(Request.status.in_(["confirmed", "completed"]), Booking.start_at < ends, Booking.end_at > begins)
    )
    return [Visit(*row) for row in rows]


def _diaries(db: Session, skill: str, area: str | None, first: date, days: int) -> list[Diary]:
    """One for this area. Without an area, one for each area we visit."""
    begins, ends = times.day_range(first, days)
    query = (
        select(Technician, Availability)
        .join(Availability, Availability.technician_id == Technician.id)
        .where(Technician.active, skill == any_(Technician.skills))
        .where(Availability.start_at < ends, Availability.end_at > begins)
    )
    if area:
        query = query.where(area == any_(Technician.areas))
    rows, visits = db.execute(query).all(), _visits(db, begins, ends)
    areas = [area] if area else sorted({name for row in rows for name in row.Technician.areas})
    return [
        Diary(
            {row.Technician.id: row.Technician.name for row in rows if name in row.Technician.areas},
            [row.Availability for row in rows if name in row.Technician.areas],
            visits,
        )
        for name in areas
    ]


def _free_times(diaries: list[Diary], day: date, length: timedelta, step: timedelta | None = None) -> list[dict]:
    """While the area is unknown: the times that are free in every area, so they still hold when the customer says
    where they live. On a day without any, those of at least one area. Saving the area checks the time again."""
    each = [diary.free_times(day, length, step) for diary in diaries]
    if len(each) <= 1:
        return each[0] if each else []
    all_slots = sorted({slot["start_at"]: slot for free in each for slot in free}.values(), key=lambda s: s["start_at"])
    return [slot for slot in all_slots if all(slot in free for free in each)] or all_slots


def free_slots(db: Session, service_id: int, area: str | None, day: date) -> list[dict]:
    """Free times on this day only."""
    service, area = find_service(db, service_id, area)
    return _free_times(_diaries(db, service.skill, area, day, 1), day, timedelta(minutes=service.duration_min))


def every_start(db: Session, service_id: int, area: str | None, day: date | None = None) -> list[dict]:
    """The same days as next_free_days, and in "starts" also every other time a visit may begin, such as "10:00"."""
    return _free_days(db, service_id, area, day)


def next_free_days(db: Session, service_id: int, area: str | None, day: date | None = None) -> list[dict]:
    """The first day with free times, from this day on, and the working days after it. area may still be unknown.

    A later day can have no free times left. Its slots are then empty.
    """
    return [{"date": found["date"], "slots": found["slots"]} for found in _free_days(db, service_id, area, day)]


def _free_days(db: Session, service_id: int, area: str | None, day: date | None) -> list[dict]:
    service, area = find_service(db, service_id, area)
    today = times.now().date()
    first = min(max(day or today, today), today + FURTHEST_DAY)
    diaries = _diaries(db, service.skill, area, first, LOOK_AHEAD_DAYS)
    found = []
    for n in range(LOOK_AHEAD_DAYS):
        current = first + timedelta(days=n)
        length = timedelta(minutes=service.duration_min)
        slots = _free_times(diaries, current, length)
        if slots or (found and any(diary.is_working_day(current) for diary in diaries)):
            starts = [slot["start_at"][11:16] for slot in _free_times(diaries, current, length, HALF_HOUR)]
            found.append({"date": current.isoformat(), "slots": slots, "starts": starts})
        if len(found) == DAYS_SHOWN:
            break
    return found


def check_free(
    db: Session, skill: str, area: str | None, start: datetime, end: datetime, ignore_request: int | None = None
) -> None:
    """Raises slot_taken when the visit doesn't fit. ignore_request: the visit that would move."""
    first = start.astimezone(times.now().tzinfo).date()
    diaries = _diaries(db, skill, area, first, 1)
    for diary in diaries:
        diary.visits = [visit for visit in diary.visits if visit.request_id != ignore_request]
    if not any(diary.has_room(start, end) for diary in diaries):
        raise ApiError("slot_taken", "Ye waqt ab available nahi hai. Dusra waqt chun lein.")


@dataclass
class Wanted:
    """A visit that someone could take."""

    request_id: int
    skill: str
    area: str
    start_at: datetime
    end_at: datetime


def free_for(db: Session, wanted: list[Wanted]) -> dict[int, list[dict]]:
    """Who can take each of these visits, by request id. Two queries, however many visits there are."""
    if not wanted:
        return {}
    begins, ends = min(w.start_at for w in wanted), max(w.end_at for w in wanted)
    people = db.execute(
        select(Technician, Availability)
        .join(Availability, Availability.technician_id == Technician.id)
        .where(Technician.active, Availability.start_at < ends, Availability.end_at > begins)
    ).all()
    visits = _visits(db, begins, ends)
    found = {}
    for visit in wanted:
        able = [p for p in people if visit.skill in p.Technician.skills and visit.area in p.Technician.areas]
        diary = Diary(
            {p.Technician.id: p.Technician.name for p in able},
            [p.Availability for p in able],
            [v for v in visits if v.request_id != visit.request_id],
        )
        free = diary.free(visit.start_at, visit.end_at)
        found[visit.request_id] = [{"id": id, "name": diary.names[id]} for id in free]
    return found


def free_technicians(db: Session, request_id: int) -> list[dict]:
    """Who can take this visit. Includes the technician who already has it."""
    row = db.execute(
        select(Request.id, Service.skill, Customer.area, Booking.start_at, Booking.end_at)
        .join(Booking, Booking.request_id == Request.id)
        .join(Service, Service.id == Booking.service_id)
        .join(Customer, Customer.id == Request.customer_id)
        .where(Request.id == request_id, Request.status != "draft")
    ).one_or_none()
    return free_for(db, [Wanted(*row)])[request_id] if row else []


def free_spans(hours: list[Availability], busy: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    """When one technician has nothing to do: their working hours without time off and visits."""
    spans = [(h.start_at, h.end_at) for h in hours if not h.blocked]
    for begins, ends in [*((h.start_at, h.end_at) for h in hours if h.blocked), *busy]:
        cut = [part for start, end in spans for part in ((start, min(end, begins)), (max(start, ends), end))]
        spans = [(start, end) for start, end in cut if start < end]
    return sorted(set(spans))


def working_on(db: Session, day: date) -> list[tuple[Technician, list[Availability]]]:
    """Every active technician, with their hours and time off on this day."""
    begins, ends = times.day_range(day)
    rows = db.execute(
        select(Technician, Availability)
        .outerjoin(
            Availability,
            (Availability.technician_id == Technician.id)
            & (Availability.start_at < ends)
            & (Availability.end_at > begins),
        )
        .where(Technician.active)
        .order_by(Technician.id)
    )
    found: dict[int, tuple[Technician, list[Availability]]] = {}
    for technician, hours in rows:
        found.setdefault(technician.id, (technician, []))[1].extend([hours] if hours else [])
    return list(found.values())
