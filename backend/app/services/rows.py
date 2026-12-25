"""Listing, adding and editing rows of the small tables the owner looks after."""

from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Base
from app.errors import ApiError
from app.times import to_api


def shape(row: Base) -> dict:
    """Every column, for tables that have nothing to hide."""
    item = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    if "updated_at" in item:
        item["updated_at"] = to_api(row.updated_at)
    return item


def page(db: Session, model: type[Base], limit: int, offset: int) -> dict:
    rows = db.scalars(select(model).order_by(model.id).limit(limit).offset(offset))
    total = db.scalar(select(func.count()).select_from(model))
    return {"items": [shape(row) for row in rows], "total": total}


def find(db: Session, model: type[Base], id: int) -> Base:
    """For changing it. Call it inside a transaction."""
    row = db.get(model, id, with_for_update=True)
    if row is None:
        raise ApiError("not_found", "This doesn't exist any more.")
    return row


def save(db: Session, row: Base, values: dict, check: Callable[[Base], None] = lambda row: None) -> dict:
    """Add or change one row. Call it inside a transaction. check may refuse the result."""
    for name, value in values.items():
        setattr(row, name, value)
    with db.no_autoflush:
        check(row)
    db.add(row)
    db.flush()
    db.refresh(row)  # the database sets the id and updated_at
    return shape(row)
