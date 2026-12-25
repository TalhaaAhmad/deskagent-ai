"""Short ways to set up a chat, a draft or a confirmed visit."""

from app.services import conversations, requests

AHMED = {
    "name": "Ahmed",
    "phone": "0300 0000000",
    "area": "Hayatabad Phase 3",
    "address": "House 14, Street 6, Hayatabad Phase 3",
}


def at(hour, minute=0, day=24):
    return f"2026-12-{day}T{hour:02}:{minute:02}:00+05:00"


def new_chat(db):
    return conversations.start(db, "web")


def draft_for(start_at=None, service_id=1, items=None, **customer):
    """items is {product_id: quantity}. service_id=None makes an order only."""
    return {
        "customer": {**AHMED, **customer},
        "booking": service_id and {"service_id": service_id, "start_at": start_at, "problem": "1.5 ton Gree"},
        "order_items": [{"product_id": id, "quantity": quantity} for id, quantity in (items or {}).items()],
    }


def save(db, *args, **kwargs):
    """A draft in a chat of its own."""
    return requests.save_draft(db, new_chat(db)["id"], draft_for(*args, **kwargs))


def confirm(db, *args, **kwargs):
    draft = save(db, *args, **kwargs)
    return requests.confirm(db, draft["id"], draft["version"])
