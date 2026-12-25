"""What rarely changes: the catalogue, the areas and the help guide.

Kept in memory, so the AI knows it without asking the database again in every message. Call forget() after
changing any of it. An edit made in the database itself is noticed after a few minutes.
Saving never trusts this copy: prices, stock and times are always read again.
"""

import time
from dataclasses import dataclass
from threading import Lock

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.connection import is_together
from app.db.models import Faq, Product, Service, Technician

SECONDS = 300


@dataclass(frozen=True)
class Reference:
    services: list[dict]
    products: list[dict]
    areas: list[str]
    guide: list[dict]
    technicians: list[dict]


_kept: dict[str, tuple[float, Reference]] = {}
_lock = Lock()


def get(db: Session) -> Reference:
    if is_together(db):  # it may see changes that are undone again, so nobody else may get this copy
        return _read(db)
    key = str(db.get_bind().url)
    with _lock:
        until, found = _kept.get(key, (0, None))
    if found and time.monotonic() < until:
        return found
    fresh = _read(db)
    with _lock:
        _kept[key] = (time.monotonic() + SECONDS, fresh)
    return fresh


def _read(db: Session) -> Reference:
    services = db.scalars(select(Service).where(Service.active).order_by(Service.id))
    products = db.scalars(select(Product).where(Product.active).order_by(Product.id))
    guide = db.scalars(select(Faq).where(Faq.active).order_by(Faq.id))
    technicians = db.scalars(select(Technician).where(Technician.active).order_by(Technician.id)).all()
    return Reference(
        services=[
            {"id": s.id, "name": s.name, "also": s.other_names, "minutes": s.duration_min}
            | {"price": s.price, "visit_fee": s.visit_fee, "skill": s.skill}
            for s in services
        ],
        products=[
            {"id": p.id, "name": p.name, "also": p.other_names, "size": p.size, "price": p.price, "stock": p.stock}
            for p in products
        ],
        areas=sorted({area for person in technicians for area in person.areas}),
        technicians=[{"id": t.id, "name": t.name, "skills": t.skills, "areas": t.areas} for t in technicians],
        guide=[{"question": g.question, "answer": g.answer} for g in guide],
    )


def forget() -> None:
    """Call this after changing the catalogue, the technicians or the help guide."""
    with _lock:
        _kept.clear()
