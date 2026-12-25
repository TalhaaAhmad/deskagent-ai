"""Services and products: listing them, and finding them from a customer's words."""

import re
from difflib import SequenceMatcher

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Product, Service
from app.errors import ApiError
from app.services import slots
from app.times import to_api

CLOSE_ENOUGH = 0.85
SIMILAR = 6  # how many similar items to suggest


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


# Words that say nothing about which item is meant.
COMMON = set(
    "ac a the for of or and my is not no ka ki ke ko hai hain nahi nahin kar raha rahi rahe karwana karwani lagwana theek"
    " kharab naya nayi repair service check chahiye mujhe mera meri pani"
    .split()
)


def _shared(query: list[str], names: list[str]) -> int:
    """How many telling words of these names the customer used, allowing small spelling mistakes."""
    telling = {word for name in names for word in _words(name)} - COMMON
    return sum(
        any(word == said or (len(word) > 3 and SequenceMatcher(None, word, said).ratio() >= CLOSE_ENOUGH) for said in query)
        for word in telling
    )


def search(db: Session, query: str, kind: str = "any") -> list[dict]:
    """Active items for the customer's words. exact: the customer said its name or local name.

    The others only share a word, such as every remote for "remote". They come after, the closest first.
    """
    words = _words(query)
    exact, similar = [], []
    for model, item_kind in ((Service, "service"), (Product, "product")):
        if kind not in ("any", item_kind):
            continue
        for row in db.scalars(select(model).where(model.active).order_by(model.id)):
            names = [row.name, *row.other_names]
            size = row.size if item_kind == "product" else None
            item = {"id": row.id, "name": row.name, "kind": item_kind, "size": size}
            if any(_mentions(words, _words(name)) for name in names):
                exact.append({**item, "exact": True})
            elif shared := _shared(words, names):
                similar.append((shared, {**item, "exact": False}))
    similar.sort(key=lambda found: -found[0])
    return exact + [item for _, item in similar[:SIMILAR]]


def get_price(db: Session, kind: str, id: int) -> dict:
    row = db.get(Service if kind == "service" else Product, id)
    if row is None or not row.active:
        raise ApiError("invalid_input", "Ye cheez catalogue mein nahi hai.")
    return {"name": row.name, "price": row.price, "visit_fee": row.visit_fee if kind == "service" else 0}


def for_customers(db: Session) -> dict:
    """What a customer may choose from. Never the exact stock."""
    services = db.scalars(select(Service).where(Service.active).order_by(Service.id))
    products = db.scalars(select(Product).where(Product.active).order_by(Product.id))
    return {
        "services": [
            {"id": s.id, "name": s.name, "skill": s.skill, "duration_min": s.duration_min}
            | {"price": s.price, "visit_fee": s.visit_fee}
            for s in services
        ],
        "products": [
            {"id": p.id, "name": p.name, "size": p.size, "price": p.price, "in_stock": p.stock > 0} for p in products
        ],
        "areas": slots.known_areas(db),
    }
