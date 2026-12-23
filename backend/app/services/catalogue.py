"""Services and products: listing them, and finding them from a customer's words."""

import re
from difflib import SequenceMatcher

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Product, Service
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


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _mentions(query: list[str], name: list[str]) -> bool:
    """True if the name, or a close spelling of it, appears in the customer's words."""
    size, wanted = len(name), " ".join(name)
    for i in range(len(query) - size + 1):
        if SequenceMatcher(None, " ".join(query[i : i + size]), wanted).ratio() >= CLOSE_ENOUGH:
            return True
    return False


def search(db: Session, query: str, kind: str = "any") -> list[dict]:
    """Active items whose name or local name the customer mentioned."""
    words = _words(query)
    found = []
    for model, item_kind in ((Service, "service"), (Product, "product")):
        if kind not in ("any", item_kind):
            continue
        for row in db.scalars(select(model).where(model.active).order_by(model.id)):
            if any(_mentions(words, _words(name)) for name in (row.name, *row.other_names)):
                size = row.size if item_kind == "product" else None
                found.append({"id": row.id, "name": row.name, "kind": item_kind, "size": size})
    return found
