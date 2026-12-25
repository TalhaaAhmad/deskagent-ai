"""Load the sample data: uv run python -m app.db.seed

Run the migrations first. Safe to run twice: it adds what is missing and never
overwrites the owner's edits.
"""

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db.connection import engine, transaction
from app.db.models import Availability, Base, Faq, Product, Service, Technician, User

SAMPLE = Path(__file__).with_name("sample_data.json")


def _add(db: Session, model: type[Base], rows: list[dict]) -> None:
    db.execute(insert(model).values(rows).on_conflict_do_nothing())


def _count_on_from_sample_ids(db: Session, model: type[Base]) -> None:
    """The sample rows choose their own ids, so tell Postgres which id comes next."""
    highest = select(func.max(model.id)).scalar_subquery()
    db.execute(select(func.setval(func.pg_get_serial_sequence(model.__tablename__, "id"), highest)))


def _working_days(today: date, weeks: int, days_off: list[str]) -> list[date]:
    monday = today - timedelta(days=today.weekday())
    days = [monday + timedelta(days=n) for n in range(weeks * 7)]
    return [day for day in days if day.strftime("%A") not in days_off]


def seed(db: Session, today: date | None = None) -> None:
    data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    today = today or datetime.now(settings.timezone).date()
    hours = data["working_hours"]
    opens, closes = time.fromisoformat(hours["start"]), time.fromisoformat(hours["end"])

    first_time = db.scalar(select(Technician.id).limit(1)) is None
    rows = db.execute(
        select(Availability.technician_id, func.max(Availability.start_at))
        .where(~Availability.blocked)
        .group_by(Availability.technician_id)
    )
    planned = {technician_id: last.astimezone(settings.timezone).date() for technician_id, last in rows}

    # Later it only adds the weeks that nobody planned yet. What the owner removed stays removed.
    working = [
        {
            "technician_id": technician["id"],
            "start_at": datetime.combine(day, opens, settings.timezone),
            "end_at": datetime.combine(day, closes, settings.timezone),
            "blocked": False,
        }
        for day in _working_days(today, hours["weeks"], hours["days_off"])
        for technician in data["technicians"]
        if technician["id"] not in planned or day > planned[technician["id"]]
    ]
    time_off = [
        {
            "technician_id": off["technician_id"],
            "start_at": datetime.fromisoformat(off["start_at"]),
            "end_at": datetime.fromisoformat(off["end_at"]),
            "blocked": True,
        }
        for off in data["time_off"]
        if first_time
    ]

    with transaction(db):
        for model in (Service, Product, Technician, Faq):
            _add(db, model, data[model.__tablename__])
            _count_on_from_sample_ids(db, model)
        if working or time_off:
            _add(db, Availability, working + time_off)


if __name__ == "__main__":
    with Session(engine) as session:
        seed(session)
        has_owner = session.scalar(select(User.id).limit(1)) is not None
    print("The sample data is ready.")
    if not has_owner:
        print("Nobody can sign in yet. In backend/, run: uv run python -m app.db.add_owner")
