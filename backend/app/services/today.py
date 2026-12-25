"""The owner's first screen: one day's visits, and everything that waits for the owner."""

from datetime import date

from sqlalchemy.orm import Session

from app import times
from app.db.models import Availability
from app.services import inbox, requests, slots

TO_ASSIGN = 5
TO_PACK = 50


def _is_off(hours: list[Availability]) -> bool:
    """No working hours that day, or time off covers all of them."""
    off = [h for h in hours if h.blocked]
    return all(any(o.start_at <= h.start_at and h.end_at <= o.end_at for o in off) for h in hours if not h.blocked)


def team(db: Session, on: date) -> dict:
    """One day of every technician, as free and booked parts, and the visits that nobody has yet."""
    begins, ends = times.day_range(on)
    visits = [requests.today_row(whole) for whole in requests.visits_between(db, begins, ends)]
    people = slots.working_on(db, on)
    working = [hours for _, all_hours in people for hours in all_hours if not hours.blocked]
    nobody = [visit for visit in visits if visit["next_step"] == "assign"]
    free = slots.free_for(db, [_wanted(visit) for visit in nobody])
    rows = []
    for person, hours in people:
        mine = [visit for visit in visits if visit["technician"] and visit["technician"]["id"] == person.id]
        busy = [(times.from_api(visit["start_at"]), times.from_api(visit["end_at"])) for visit in mine]
        parts = [
            {"start_at": times.to_api(start), "end_at": times.to_api(end), "visit": None}
            for start, end in slots.free_spans(hours, busy)
        ] + [{"start_at": v["start_at"], "end_at": v["end_at"], "visit": v["summary"]} for v in mine]
        rows.append({"id": person.id, "name": person.name, "parts": sorted(parts, key=lambda part: part["start_at"])})
    return {
        "date": on.isoformat(),
        "opens_at": times.to_api(min((h.start_at for h in working), default=None)),
        "closes_at": times.to_api(max((h.end_at for h in working), default=None)),
        "people": rows,
        "to_assign": [{**visit, "free": free[visit["id"]]} for visit in nobody],
    }


def _wanted(visit: dict) -> slots.Wanted:
    start, end = times.from_api(visit["start_at"]), times.from_api(visit["end_at"])
    return slots.Wanted(visit["id"], visit["skill"], visit["area"], start, end)


def get(db: Session, day: date | None = None) -> dict:
    today = times.now().date()
    day = day or today
    begins, ends = times.day_range(day)

    visits = [requests.today_row(whole) for whole in requests.visits_between(db, begins, ends)]
    people = slots.working_on(db, day)
    working = [h for _, hours in people for h in hours if not h.blocked]
    waiting_visits = requests.to_assign(db, times.day_range(today)[0], TO_ASSIGN)
    free = slots.free_for(
        db,
        [
            slots.Wanted(w.request.id, w.service.skill, w.customer.area, w.booking.start_at, w.booking.end_at)
            for w in waiting_visits
        ],
    )
    orders = [requests.today_row(whole) for whole in requests.to_pack(db, TO_PACK)]
    chats = inbox.waiting(db)
    return {
        "date": day.isoformat(),
        "is_today": day == today,
        "opens_at": times.to_api(min((h.start_at for h in working), default=None)),
        "closes_at": times.to_api(max((h.end_at for h in working), default=None)),
        "counts": {
            "visits": len(visits),
            "unassigned": sum(visit["next_step"] == "assign" for visit in visits),
            "orders_to_pack": len(orders),
            "waiting_chats": len(chats),
        },
        "technicians": [
            {"id": person.id, "name": person.name, "skills": person.skills, "off": _is_off(hours)}
            for person, hours in people
        ],
        "visits": visits,
        "to_assign": [{**requests.today_row(whole), "free": free[whole.request.id]} for whole in waiting_visits],
        "orders_to_pack": orders,
        "waiting_chats": chats,
    }
