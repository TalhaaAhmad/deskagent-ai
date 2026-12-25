"""Services and products."""

import re
from difflib import SequenceMatcher

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Product, Service
from app.services import reference
from app.times import to_api

CLOSE_ENOUGH = 0.85


def _item(row: Service | Product) -> dict:
    item = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    item["updated_at"] = to_api(row.updated_at)
    return item


def _page(db: Session, model: type[Service] | type[Product], limit: int, offset: int) -> dict:
    rows = db.scalars(select(model).order_by(model.id).limit(limit).offset(offset))
    total = db.scalar(select(func.count()).select_from(model))
    return {"items": [_item(row) for row in rows], "total": total}


def list_services(db: Session, limit: int = 50, offset: int = 0) -> dict:
    return _page(db, Service, limit, offset)


def list_products(db: Session, limit: int = 50, offset: int = 0) -> dict:
    return _page(db, Product, limit, offset)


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
