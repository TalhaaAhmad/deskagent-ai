"""Services and products."""

import re
from difflib import SequenceMatcher

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.connection import transaction
from app.db.models import Product, Service
from app.errors import ApiError
from app.services import reference, rows

CLOSE_ENOUGH = 0.85


def list_services(db: Session, limit: int = 50, offset: int = 0) -> dict:
    return rows.page(db, Service, limit, offset)


def list_products(db: Session, limit: int = 50, offset: int = 0) -> dict:
    return rows.page(db, Product, limit, offset)


def products_by_id(db: Session, ids: list[int]) -> list[dict]:
    """In this order. Unknown ones are left out."""
    found = {row.id: rows.shape(row) for row in db.scalars(select(Product).where(Product.id.in_(ids)))}
    return [found[id] for id in dict.fromkeys(ids) if id in found]


def save_service(db: Session, values: dict, id: int | None = None) -> dict:
    """Add a service, or change one. The next message to the AI already has the new price."""
    return _save(db, Service, values, id)


def save_product(db: Session, values: dict, id: int | None = None) -> dict:
    """Add a product, or change one. add_stock adds to what is there now, so an order that arrives
    at the same moment is never lost."""
    return _save(db, Product, values, id)


def _save(db: Session, model: type[Service] | type[Product], values: dict, id: int | None) -> dict:
    values = dict(values)
    more = values.pop("add_stock", 0)
    with transaction(db, lock=True):  # a customer may be confirming an order for it now
        row = rows.find(db, model, id) if id else model()
        if more:
            values["stock"] = row.stock + more
            if values["stock"] < 0:
                raise ApiError("invalid_input", "There is nothing left to take away.", {"stock": "It is 0 already."})
        saved = rows.save(db, row, values, lambda row: _is_new_name(db, row))
    reference.forget()
    return saved


def _is_new_name(db: Session, row: Service | Product) -> None:
    """Two things with one name would confuse the AI. A product may come in several sizes."""
    model = type(row)
    same = select(model.id).where(func.lower(model.name) == row.name.lower(), model.id != (row.id or 0))
    if model is Product:
        same = same.where(func.coalesce(func.lower(Product.size), "") == (row.size or "").lower())
    if db.scalar(same.limit(1)):
        raise ApiError("invalid_input", "This is in the catalogue already.", {"name": "Choose another name."})


def named(items: list[dict], text: str) -> list[dict]:
    """The items whose name, other name or a close spelling of one is in this text. Only the mock AI needs this."""
    query = re.findall(r"[a-z0-9]+", text.lower())
    found = []
    for item in items:
        for name in (item["name"], *item["also"]):
            wanted = re.findall(r"[a-z0-9]+", name.lower())
            parts = (" ".join(query[i : i + len(wanted)]) for i in range(len(query) - len(wanted) + 1))
            if any(SequenceMatcher(None, part, " ".join(wanted)).ratio() >= CLOSE_ENOUGH for part in parts):
                found.append(item)
                break
    return found


def for_customers(db: Session) -> dict:
    """What a customer may choose from. Never the exact stock."""
    known = reference.get(db)
    return {
        "services": [{**service, "duration_min": service["minutes"]} for service in known.services],
        "products": [{**product, "in_stock": product["stock"] > 0} for product in known.products],
        "areas": known.areas,
    }
