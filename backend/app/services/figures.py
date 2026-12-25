"""The numbers of the business over some days, for the owner."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import times
from app.db.models import Booking, Conversation, Message, OrderItem, Product, Request, Service

BEST = 5


def between(db: Session, first: date, last: date) -> dict:
    """Requests confirmed in these days, both included. total is in rupees. Cancelled ones are counted apart."""
    begins, ends = times.day_range(first, (last - first).days + 1)
    confirmed = (Request.confirmed_at >= begins, Request.confirmed_at < ends)
    sold = (*confirmed, Request.status != "cancelled")

    by_status = {
        status: {"requests": count, "total": total}
        for status, count, total in db.execute(
            select(Request.status, func.count(), func.sum(Request.total)).where(*confirmed).group_by(Request.status)
        )
    }
    services = db.execute(
        select(Service.name, func.count(), func.sum(Booking.price + Booking.visit_fee))
        .join(Booking, Booking.service_id == Service.id)
        .join(Request, Request.id == Booking.request_id)
        .where(*sold)
        .group_by(Service.name)
        .order_by(func.count().desc(), Service.name)
        .limit(BEST)
    )
    products = db.execute(
        select(Product.name, func.sum(OrderItem.quantity), func.sum(OrderItem.quantity * OrderItem.unit_price))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Request, Request.id == OrderItem.request_id)
        .where(*sold)
        .group_by(Product.name)
        .order_by(func.sum(OrderItem.quantity).desc(), Product.name)
        .limit(BEST)
    )
    wrote = select(Message.conversation_id).where(
        Message.sender == "customer", Message.created_at >= begins, Message.created_at < ends
    )
    chats, handed_over = db.execute(
        select(func.count(), func.count(Conversation.handover_reason)).where(Conversation.id.in_(wrote))
    ).one()
    kept = [found for status, found in by_status.items() if status != "cancelled"]
    nothing = {"requests": 0, "total": 0}
    return {
        "from": first.isoformat(),
        "to": last.isoformat(),
        "sales": {key: sum(found[key] for found in kept) for key in nothing},
        "of_which_completed": by_status.get("completed", nothing),
        "cancelled": by_status.get("cancelled", nothing),
        "best_services": [{"name": name, "visits": count, "total": total} for name, count, total in services],
        "best_products": [{"name": name, "sold": count, "total": total} for name, count, total in products],
        "chats": chats,
        "chats_handed_to_a_person": handed_over,
    }
