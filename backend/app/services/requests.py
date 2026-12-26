"""Drafts and requests. A draft is a request with status "draft", so confirming keeps its id."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import Select, case, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import times
from app.db.connection import transaction
from app.db.models import Booking, Conversation, Customer, Message, OrderItem, Product, Request, Service, Technician
from app.errors import ApiError
from app.services import addresses, reference, slots, stock

DETAILS = ("name", "phone", "area", "address")
MAX_QUANTITY = 50


# Reading


@dataclass
class Whole:
    """A draft or a request with everything that belongs to it.

    The database can be far away, so read it in two queries and build every shape from this.
    """

    request: Request
    customer: Customer
    booking: Booking | None = None
    service: Service | None = None
    technician: Technician | None = None
    items: list[tuple[OrderItem, Product]] = field(default_factory=list)


def _select() -> Select:
    return (
        select(Request, Customer, Booking, Service, Technician)
        .join(Customer, Customer.id == Request.customer_id)
        .outerjoin(Booking, Booking.request_id == Request.id)
        .outerjoin(Service, Service.id == Booking.service_id)
        .outerjoin(Technician, Technician.id == Booking.technician_id)
    )


def _read(db: Session, query: Select) -> list[Whole]:
    fresh = {"populate_existing": True}
    found = [Whole(*row) for row in db.execute(query, execution_options=fresh)]
    if found:
        by_id = {whole.request.id: whole for whole in found}
        rows = db.execute(
            select(OrderItem, Product)
            .join(Product, Product.id == OrderItem.product_id)
            .where(OrderItem.request_id.in_(by_id))
            .order_by(OrderItem.id),
            execution_options=fresh,
        )
        for item, product in rows:
            by_id[item.request_id].items.append((item, product))
    return found


def _latest(db: Session, conversation_id: int, draft: bool, lock: bool = False) -> Whole | None:
    status = Request.status == "draft" if draft else Request.status != "draft"
    query = _select().where(Request.conversation_id == conversation_id, status).order_by(Request.id.desc()).limit(1)
    if lock:
        query = query.with_for_update(of=Request)
    return next(iter(_read(db, query)), None)


def _details(customer: Customer) -> dict:
    return {detail: getattr(customer, detail) for detail in DETAILS}


def _shared(whole: Whole) -> dict:
    """What a draft and a request have in common."""
    booking = whole.booking
    return {
        "id": whole.request.id,
        "version": whole.request.version,
        "customer": _details(whole.customer),
        "booking": booking
        and {
            "service_id": booking.service_id,
            "service_name": whole.service.name,
            "skill": whole.service.skill,
            "problem": booking.problem,
            "start_at": times.to_api(booking.start_at),
            "end_at": times.to_api(booking.end_at),
            "price": booking.price,
            "visit_fee": booking.visit_fee,
        },
        "order_items": [
            {
                "product_id": product.id,
                "product_name": product.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.quantity * item.unit_price,
            }
            for item, product in whole.items
        ],
        "total": whole.request.total,
    }


def _draft(whole: Whole) -> dict:
    missing = [detail for detail in DETAILS if not getattr(whole.customer, detail)]
    if whole.booking and not whole.booking.start_at:
        missing.append("start_at")
    offer = whole.request.offer
    return {
        **_shared(whole),
        "missing": missing,
        "details_checked": whole.customer.checked,
        "offered": bool(offer) and offer["version"] == whole.request.version,
    }


def _agreed_price(request: Request, service_id: int) -> int | None:
    """What the owner and the customer agreed on for this service, instead of the price in the catalogue."""
    offer = request.offer or {}
    return offer.get("price") if offer.get("service_id") == service_id else None


def _needs(whole: Whole) -> list[str]:
    if whole.request.status != "confirmed":
        return []
    needs = []
    if whole.booking and not whole.booking.technician_id:
        needs.append("technician")
    if whole.request.order_status == "to_pack":
        needs.append("packing")
    return needs


def _next_step(whole: Whole) -> str:
    """The one thing the owner should do now."""
    if whole.request.status != "confirmed":
        return "done"
    needs = _needs(whole)
    return "assign" if "technician" in needs else "pack" if needs else "finish"


def _labels(whole: Whole) -> dict:
    technician = whole.technician
    return {
        "reference": whole.request.reference,
        "status": whole.request.status,
        "type": "both" if whole.booking and whole.items else "visit" if whole.booking else "order",
        "needs": _needs(whole),
        "next_step": _next_step(whole),
        "technician": technician and {"id": technician.id, "name": technician.name},
    }


def _request(whole: Whole) -> dict:
    return {
        **_shared(whole),
        **_labels(whole),
        "order_status": whole.request.order_status,
        "conversation_id": whole.request.conversation_id,
        "confirmed_at": times.to_api(whole.request.confirmed_at),
    }


def _summary(whole: Whole) -> str:
    names = [whole.service.name] if whole.booking else []
    names += [f"{product.name} x{item.quantity}" if item.quantity > 1 else product.name for item, product in whole.items]
    return ", ".join(names)


def _row(whole: Whole) -> dict:
    """One line of a list."""
    return {
        "id": whole.request.id,
        "customer_name": whole.customer.name,
        "summary": _summary(whole),
        "skill": whole.service and whole.service.skill,
        "start_at": whole.booking and times.to_api(whole.booking.start_at),
        "total": whole.request.total,
        **_labels(whole),
    }


def today_row(whole: Whole) -> dict:
    """A line of the Today screen: also what the timeline and its buttons need."""
    parts = [f"{product.name} x{item.quantity}" if item.quantity > 1 else product.name for item, product in whole.items]
    return {
        **_row(whole),
        "version": whole.request.version,
        "area": whole.customer.area,
        "end_at": whole.booking and times.to_api(whole.booking.end_at),
        "parts": ", ".join(parts),
    }


def visits_between(db: Session, begins: datetime, ends: datetime) -> list[Whole]:
    """Every visit that starts in this time, except cancelled ones."""
    at = (Booking.start_at >= begins, Booking.start_at < ends)
    query = _select().where(Request.status.in_(["confirmed", "completed"]), *at)
    return _read(db, query.order_by(Booking.start_at, Request.id))


def to_assign(db: Session, begins: datetime, limit: int) -> list[Whole]:
    """Visits from this time on that nobody has yet, the soonest first."""
    query = _select().where(STEP == "assign", Booking.start_at >= begins)
    return _read(db, query.order_by(Booking.start_at, Request.id).limit(limit))


def to_pack(db: Session, limit: int) -> list[Whole]:
    """Orders to pack: first those that go with a visit, by its time, then the oldest."""
    query = _select().where(Request.status == "confirmed", Request.order_status == "to_pack")
    return _read(db, query.order_by(Booking.start_at.nulls_last(), Request.confirmed_at).limit(limit))


def by_ids(db: Session, ids: set[int]) -> dict[int, dict]:
    """These requests, in the shape of the Today screen. Unknown ones and drafts are left out."""
    query = _select().where(Request.id.in_(ids), Request.status != "draft")
    return {whole.request.id: today_row(whole) for whole in _read(db, query)}


def of_customer(db: Session, conversation_id: int, phone: str | None) -> list[dict]:
    """The newest requests from this chat, or from earlier chats with the same phone number."""
    same = Request.conversation_id == conversation_id
    if phone:
        same |= Customer.phone == phone
    query = _select().where(Request.status != "draft", same).order_by(Request.id.desc()).limit(5)
    return [_row(whole) for whole in _read(db, query)]


def matching(db: Session, *where) -> list[dict]:
    """Confirmed, completed or cancelled requests, newest first, with what is needed to move one. No address."""
    query = _select().where(Request.status != "draft", *where).order_by(Request.id.desc()).limit(5)
    return [_to_move(whole) for whole in _read(db, query)]


def _to_move(whole: Whole) -> dict:
    service_id = whole.booking and whole.booking.service_id
    return {**_row(whole), "version": whole.request.version, "service_id": service_id, "area": whole.customer.area}


def of_chat(db: Session, conversation_id: int) -> list[dict]:
    """The requests made in this chat, with the customer's own details."""
    query = _select().where(Request.status != "draft", Request.conversation_id == conversation_id)
    found = _read(db, query.order_by(Request.id.desc()).limit(5))
    return [{**_to_move(whole), "customer": _shared(whole)["customer"]} for whole in found]


def quote(db: Session, service_ids: list[int], items: list[dict]) -> dict:
    """What it would cost, worked out from today's prices. Saves nothing."""
    lines = []
    for service_id in service_ids:
        service, _ = slots.find_service(db, service_id, None)
        lines.append({"name": service.name, "price": service.price, "visit_fee": service.visit_fee})
    for product, quantity in _clean_items(db, items):
        line = {"name": product.name, "quantity": quantity, "unit_price": product.price}
        lines.append({**line, "line_total": product.price * quantity})
    total = sum(line.get("line_total", 0) + line.get("price", 0) + line.get("visit_fee", 0) for line in lines)
    return {"lines": lines, "total": total}


def open_draft(db: Session, conversation_id: int) -> dict | None:
    whole = _latest(db, conversation_id, draft=True)
    return whole and _draft(whole)


def latest_request(db: Session, conversation_id: int) -> dict | None:
    whole = _latest(db, conversation_id, draft=False)
    return whole and _request(whole)


def conversation_of(db: Session, request_id: int) -> int:
    conversation_id = db.scalar(select(Request.conversation_id).where(Request.id == request_id))
    if conversation_id is None:
        raise ApiError("not_found", "This request doesn't exist.")
    return conversation_id


def _final(db: Session, request_id: int) -> Whole:
    """A request that was confirmed. Drafts are never shown to the owner."""
    found = _read(db, _select().where(Request.id == request_id, Request.status != "draft"))
    if not found:
        raise ApiError("not_found", "This request doesn't exist.")
    return found[0]


def get_request(db: Session, request_id: int) -> dict:
    return _request(_final(db, request_id))


# The same rule as _next_step, for the database.
STEP = case(
    (Request.status != "confirmed", "done"),
    (Booking.id.is_not(None) & Booking.technician_id.is_(None), "assign"),
    (Request.order_status == "to_pack", "pack"),
    else_="finish",
)


def _counts(db: Session) -> dict:
    """How many requests are at each step, whatever is searched for."""
    step = STEP.label("step")
    rows = db.execute(
        select(step, func.count())
        .select_from(Request)
        .outerjoin(Booking, Booking.request_id == Request.id)
        .where(Request.status != "draft")
        .group_by(step)
    )
    counts = {"assign": 0, "pack": 0, "finish": 0, "done": 0} | {name: count for name, count in rows}
    return {"all": sum(counts.values()), **counts}


def list_requests(
    db: Session, step: str | None = None, search: str | None = None, limit: int = 50, offset: int = 0
) -> dict:
    where = [Request.status != "draft"]
    if step == "you":  # everything that waits for the owner
        where.append(STEP.in_(["assign", "pack"]))
    elif step:
        where.append(STEP == step)
    if words := (search or "").strip():
        matches = [
            Customer.name.icontains(words, autoescape=True),
            Request.reference.startswith(words, autoescape=True),
        ]
        if digits := re.sub(r"\D", "", words):
            matches.append(Customer.phone.contains(digits))
        where.append(or_(*matches))

    query = _select().where(*where)
    total = db.scalar(select(func.count()).select_from(query.with_only_columns(Request.id).subquery()))
    newest = query.order_by(Request.confirmed_at.desc(), Request.id.desc()).limit(limit).offset(offset)
    return {
        "items": [_row(whole) for whole in _read(db, newest)],
        "total": total,
        "counts": _counts(db),
    }


# Writing a draft


def clean_phone(value: str) -> str | None:
    """ "+92 300 0000000" -> "03000000000". None when it isn't a mobile number."""
    digits = re.sub(r"\D", "", value)
    digits = re.sub(r"^(0092|92)(?=3\d{9}$)", "0", digits)
    return digits if re.fullmatch(r"03\d{9}", digits) else None


def owner_phone(value: str) -> str:
    """The same, with an error in the owner's language."""
    phone = clean_phone(value)
    if phone is None:
        raise ApiError("invalid_input", "Check the phone number.", {"phone": "Enter 11 digits, starting with 03."})
    return phone


def _clean_customer(values: dict) -> dict:
    """Only the details that were given."""
    given = {detail: " ".join(str(values[detail]).split()) for detail in DETAILS if values.get(detail)}
    if "phone" in given:
        phone = clean_phone(given["phone"])
        if phone is None:
            message = "Phone number 03 se shuru hota hai aur 11 digits ka hota hai."
            raise ApiError("invalid_input", message, {"phone": "Enter 11 digits, starting with 03."})
        given["phone"] = phone
    if "address" in given:
        given["address"] = addresses.tidy(given["address"])
    return {detail: value for detail, value in given.items() if value}


def _clean_items(db: Session, items: list[dict]) -> list[tuple[Product, int]]:
    wanted: dict[int, int] = {}
    for item in items:
        wanted[item["product_id"]] = wanted.get(item["product_id"], 0) + item["quantity"]
    if not wanted:
        return []
    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(wanted), Product.active))}
    for product_id, quantity in wanted.items():
        if product_id not in products:
            raise ApiError("invalid_input", "Ye product nahi mila.", {"order_items": "Choose from the list."})
        if not 1 <= quantity <= MAX_QUANTITY:
            message = f"Tadaad 1 se {MAX_QUANTITY} tak ho sakti hai."
            raise ApiError("invalid_input", message, {"order_items": f"Choose from 1 to {MAX_QUANTITY}."})
        stock.require(products[product_id], quantity)
    return [(products[product_id], quantity) for product_id, quantity in wanted.items()]


def clean_start(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        start = times.from_api(value)
    except ValueError:
        raise ApiError("invalid_input", "Ye waqt samajh nahi aaya.", {"start_at": "Choose a time."}) from None
    if start.minute not in (0, 30) or start.second or start.microsecond:
        message = "Visit poore ya aadhe ghante par shuru hoti hai."
        raise ApiError("invalid_input", message, {"start_at": "Choose a time on the hour or half hour."})
    return start


def _new_draft(db: Session, conversation_id: int) -> Whole:
    """With its own customer row, so a new address never changes an earlier request."""
    chat, known = db.execute(
        select(Conversation, Customer)
        .outerjoin(Customer, Customer.id == Conversation.customer_id)
        .where(Conversation.id == conversation_id)
    ).one()
    customer = Customer(**(_details(known) if known else {}), checked=bool(known and known.checked))
    db.add(customer)
    db.flush()
    chat.customer_id = customer.id
    request = Request(customer_id=customer.id, conversation_id=conversation_id, status="draft", version=1, total=0)
    db.add(request)
    db.flush()
    return Whole(request, customer)


def save_draft(
    db: Session, conversation_id: int, draft: dict, offer: dict | None = None, checked: bool = False
) -> dict:
    """Create or replace the chat's open draft. Prices come from the catalogue, never from the caller.

    checked: the customer sent these details with the form. The owner checks those in an offer. Any other change of
    the details has to be checked again.

    offer comes from the owner alone, after their approval: {"technician_id", "price"}, each may be None.
    A price they agreed on stays when the customer changes the rest.

    draft is {"customer": {...}, "booking": {"service_id", "start_at", "problem"} or None,
    "order_items": [{"product_id", "quantity"}]}. An empty customer detail keeps the saved one.
    """
    booking = draft.get("booking")
    details = _clean_customer(draft.get("customer") or {})
    if not booking and not draft.get("order_items"):
        raise ApiError("invalid_input", "Service ya product batayein.", {"booking": "Choose a service or a product."})

    # no_autoflush: every change goes to the database once, at the end, instead of before each question.
    with transaction(db), db.no_autoflush:
        # The row lock makes this wait for a confirmation that is running, and then start a new draft.
        whole = _latest(db, conversation_id, draft=True, lock=True)
        before = whole and _draft(whole)
        whole = whole or _new_draft(db, conversation_id)
        request, customer = whole.request, whole.customer
        known = _details(customer)
        for detail, value in details.items():
            setattr(customer, detail, value)

        if offer:
            request.offer = {**offer, "service_id": booking and booking["service_id"], "version": 0}
        items = _clean_items(db, draft.get("order_items") or [])
        request.total = sum(product.price * quantity for product, quantity in items)
        if booking:
            service, area = slots.find_service(db, booking["service_id"], customer.area)
            customer.area = area
            agreed = _agreed_price(request, service.id)
            price = service.price if agreed is None else agreed
            start = clean_start(booking.get("start_at"))
            end = start and start + timedelta(minutes=service.duration_min)
            if start:
                slots.check_free(db, service.skill, area, start, end)
            saved = whole.booking or Booking(request_id=request.id)
            saved.service_id, saved.price, saved.visit_fee = service.id, price, service.visit_fee
            saved.start_at, saved.end_at = start, end
            saved.problem = " ".join((booking.get("problem") or "").split())
            db.add(saved)
            whole.booking, whole.service = saved, service
            request.total += price + service.visit_fee
        elif whole.booking:
            db.delete(whole.booking)
            whole.booking = whole.service = None
        if checked or offer:
            customer.checked = True
        elif _details(customer) != known:
            customer.checked = False

        if [(p.id, i.quantity, i.unit_price) for i, p in whole.items] != [(p.id, q, p.price) for p, q in items]:
            if whole.items:
                db.execute(delete(OrderItem).where(OrderItem.request_id == request.id))
            whole.items = [
                (OrderItem(request_id=request.id, product_id=p.id, quantity=q, unit_price=p.price), p) for p, q in items
            ]
            db.add_all(item for item, _ in whole.items)
        if before and before != _draft(whole):
            request.version += 1
        if offer:
            request.offer = {**request.offer, "version": request.version}
        db.flush()
        after = _draft(whole)
    return after


def choose_time(db: Session, conversation_id: int, start_at: str) -> dict | None:
    """Put a tapped time in the open draft. None when there is no visit to choose it for."""
    draft = open_draft(db, conversation_id)
    if draft is None or draft["booking"] is None:
        return None
    return save_draft(db, conversation_id, {**draft, "booking": {**draft["booking"], "start_at": start_at}})


def set_details(db: Session, conversation_id: int, customer: dict, problem: str) -> dict | None:
    """The details form. None when there is no open draft to add them to."""
    draft = open_draft(db, conversation_id)
    if draft is None:
        return None
    booking = draft["booking"]
    if booking:
        booking = {**booking, "problem": problem or booking["problem"]}
    draft = {**draft, "customer": customer, "booking": booking}
    try:
        return save_draft(db, conversation_id, draft, checked=True)
    except ApiError as found:
        if found.code != "slot_taken":
            raise
        # The chosen time isn't free in this area. Keep the rest, and ask for the time again.
        return save_draft(db, conversation_id, {**draft, "booking": {**booking, "start_at": None}}, checked=True)


def details_are_right(db: Session, conversation_id: int) -> dict:
    """The customer said so, under the filled-in form."""
    with transaction(db):
        whole = _latest(db, conversation_id, draft=True, lock=True)
        whole.customer.checked = True
        db.flush()
        return _draft(whole)


def set_service(db: Session, conversation_id: int, service_id: int) -> dict:
    """What the customer chose from the list of services. The details and products in the draft stay."""
    draft = open_draft(db, conversation_id) or {"customer": {}, "order_items": []}
    booking = {"service_id": service_id, "start_at": None, "problem": ""}
    return save_draft(db, conversation_id, {**draft, "booking": booking})


def set_products(db: Session, conversation_id: int, items: list[dict]) -> dict:
    """What the customer chose from the list of products. A visit that is already in the draft stays."""
    draft = open_draft(db, conversation_id) or {"customer": {}, "booking": None, "order_items": []}
    chosen = {item["product_id"]: item for item in [*draft["order_items"], *items]}
    return save_draft(db, conversation_id, {**draft, "order_items": list(chosen.values())})


def set_quantity(db: Session, conversation_id: int, product_id: int, quantity: int) -> dict | None:
    """The + and - buttons. 0 removes the product. None when there is no open draft."""
    draft = open_draft(db, conversation_id)
    if draft is None:
        return None
    items = [
        {**item, "quantity": quantity if item["product_id"] == product_id else item["quantity"]}
        for item in draft["order_items"]
        if item["product_id"] != product_id or quantity
    ]
    return save_draft(db, conversation_id, {**draft, "order_items": items})


# Confirming


def _same_prices(whole: Whole) -> bool:
    booking, service = whole.booking, whole.service
    if booking:
        agreed = _agreed_price(whole.request, service.id)
        price = service.price if agreed is None else agreed
        if not (service.active and (price, service.visit_fee) == (booking.price, booking.visit_fee)):
            return False
    return all(product.active and product.price == item.unit_price for item, product in whole.items)


def confirm(db: Session, draft_id: int, version: int) -> dict:
    """Make the draft final, or change nothing. Safe to call twice.

    For the customer's Confirm button, a clear yes to exactly what the owner offered, and a plan the owner approved.
    The customer's AI has no tool for it.
    """
    with transaction(db, lock=True):
        found = _read(db, _select().where(Request.id == draft_id).with_for_update(of=Request))
        if not found:
            raise ApiError("not_found", "This request doesn't exist.")
        whole = found[0]
        request, customer, booking = whole.request, whole.customer, whole.booking
        if request.status != "draft":
            return _request(whole)
        if request.version != version:
            raise ApiError("draft_changed", "Parchi badal gayi hai. Dobara check karke confirm karein.")
        if _draft(whole)["missing"]:
            raise ApiError("draft_incomplete", "Abhi kuch details baqi hain.")
        if not _same_prices(whole):
            raise ApiError("price_changed", "Qeemat badal gayi hai. Nayi parchi check kar lein.")
        if booking:
            slots.check_free(db, whole.service.skill, customer.area, booking.start_at, booking.end_at)
            booking.address = customer.address
        stock.take(db, {product.id: item.quantity for item, product in whole.items})

        customer.checked = True  # so the next request in this chat doesn't ask again
        request.status = "confirmed"
        request.reference = str(2400 + request.id)
        request.order_status = "to_pack" if whole.items else None
        request.confirmed_at = times.now()
        words = "Booking confirm ho gayi" if booking else "Order confirm ho gaya"
        text = f"{words}. Aap ka number {request.reference} hai."
        db.add(Message(conversation_id=request.conversation_id, sender="system", text=text))
        chat = update(Conversation).where(Conversation.id == request.conversation_id)
        db.execute(chat.values(state="confirmed", owner_note=None))
        db.flush()
        _send_offered(db, whole)
        confirmed = _request(whole)
    reference.forget()  # the stock changed
    return confirmed


def _send_offered(db: Session, whole: Whole) -> None:
    """The technician the owner had in mind, if they are still free. Otherwise the owner chooses again."""
    id, booking = (whole.request.offer or {}).get("technician_id"), whole.booking
    if not id or not booking:
        return
    visit = slots.Wanted(whole.request.id, whole.service.skill, whole.customer.area, booking.start_at, booking.end_at)
    if id in [person["id"] for person in slots.free_for(db, [visit])[whole.request.id]]:
        booking.technician_id, whole.technician = id, db.get(Technician, id)
        db.flush()


def repair_draft(db: Session, conversation_id: int, problem: str) -> None:
    """After a failed confirmation, change the draft so the customer can go on."""
    draft = open_draft(db, conversation_id)
    if draft is None:
        return
    if problem == "slot_taken":
        draft["booking"]["start_at"] = None
        save_draft(db, conversation_id, draft)
    elif problem == "price_changed":
        save_draft(db, conversation_id, draft)  # saving always uses today's prices


# The owner


def _to_change(db: Session, request_id: int, version: int) -> Whole:
    """A confirmed request the owner may change. Call it inside the locked transaction."""
    whole = _final(db, request_id)
    if whole.request.version != version:
        raise ApiError("request_changed", "Someone else changed this request. Check it and try again.")
    if whole.request.status != "confirmed":
        raise ApiError("not_allowed_now", f"This request is already {whole.request.status}.")
    return whole


def _changed(db: Session, whole: Whole) -> dict:
    whole.request.version += 1
    db.flush()
    return _request(whole)


def assign(db: Session, request_id: int, technician_id: int | None, version: int) -> dict:
    """Give the visit to a technician, or to nobody with None."""
    with transaction(db, lock=True):
        whole = _to_change(db, request_id, version)
        if whole.booking is None:
            raise ApiError("not_allowed_now", "Only a visit can have a technician.")
        if technician_id is not None:
            if technician_id not in [t["id"] for t in slots.free_technicians(db, request_id)]:
                raise ApiError("technician_busy", "This technician can't take this visit. Choose another one.")
        whole.booking.technician_id = technician_id
        whole.technician = db.get(Technician, technician_id) if technician_id else None
        try:
            assigned = _changed(db, whole)
        except IntegrityError as problem:  # the database's own rule against two visits at once
            raise ApiError("technician_busy", "This technician has another visit then.") from problem
    return assigned


def check_new_time(db: Session, request_id: int, start: datetime) -> datetime:
    """The end of the visit at its new time. Raises slot_taken when it doesn't fit."""
    whole = _final(db, request_id)
    end = start + timedelta(minutes=whole.service.duration_min)
    slots.check_free(db, whole.service.skill, whole.customer.area, start, end, ignore_request=request_id)
    return end


def move_inside(db: Session, request_id: int, version: int, start: datetime) -> dict:
    """Move a visit. Call it inside the locked transaction. The technician stays if they are free then."""
    whole = _to_change(db, request_id, version)
    _move(db, whole, start)
    return _changed(db, whole)


def _move(db: Session, whole: Whole, start: datetime) -> None:
    request_id, booking = whole.request.id, whole.booking
    end = check_new_time(db, request_id, start)
    wanted = slots.Wanted(request_id, whole.service.skill, whole.customer.area, start, end)
    free = [person["id"] for person in slots.free_for(db, [wanted])[request_id]]
    if booking.technician_id not in free:
        booking.technician_id = whole.technician = None
    booking.start_at, booking.end_at = start, end


def edit(db: Session, request_id: int, version: int, changes: dict) -> dict:
    """The owner corrects a request: start_at, address, phone, problem or order_items. Only what is given changes.

    What the customer agreed to pay stays: an item they already had keeps its price.
    """
    if "phone" in changes:
        changes = {**changes, "phone": owner_phone(changes["phone"])}
    with transaction(db, lock=True):
        whole = _to_change(db, request_id, version)
        booking, customer = whole.booking, whole.customer
        before = _request(whole)
        if booking is None and ("start_at" in changes or "problem" in changes):
            raise ApiError("not_allowed_now", "This order has no visit.")
        if "start_at" in changes and changes["start_at"] != booking.start_at:
            _move_for_owner(db, whole, changes["start_at"])
        if "problem" in changes:
            booking.problem = changes["problem"]
        if "phone" in changes:
            customer.phone = changes["phone"]
        if "address" in changes:
            customer.address = changes["address"]
            if booking:
                booking.address = changes["address"]
        if "order_items" in changes:
            _replace_items(db, whole, {item["product_id"]: item["quantity"] for item in changes["order_items"]})
        after = _request(whole)
        edited = after if after == before else _changed(db, whole)
    if "order_items" in changes:
        reference.forget()  # the stock changed
    return edited


def _move_for_owner(db: Session, whole: Whole, start: datetime) -> None:
    if start.minute not in (0, 30) or start.second or start.microsecond:
        fields = {"start_at": "Choose a time on the hour or half hour."}
        raise ApiError("invalid_input", "Visits start on the hour or half hour.", fields)
    try:
        _move(db, whole, start)
    except ApiError as problem:
        if problem.code != "slot_taken":
            raise
        raise ApiError("slot_taken", "Nobody is free then. Choose another time.") from problem


def _replace_items(db: Session, whole: Whole, wanted: dict[int, int]) -> None:
    """The whole list, as {product_id: quantity}. Takes from the stock, or gives back, only the difference."""
    request = whole.request
    had = {product.id: (item, product) for item, product in whole.items}
    if wanted == {id: item.quantity for id, (item, _) in had.items()}:
        return
    if request.order_status == "packed":
        raise ApiError("not_allowed_now", "This order is packed already, so its items can't change.")
    if not wanted and whole.booking is None:
        raise ApiError("invalid_input", "Keep at least one product, or cancel the request.")
    new = db.scalars(select(Product).where(Product.id.in_(wanted.keys() - had.keys()), Product.active))
    products = {product.id: product for product in new} | {id: product for id, (_, product) in had.items()}
    if wanted.keys() - products.keys():
        raise ApiError("invalid_input", "This product isn't in the catalogue.", {"order_items": "Choose another one."})

    items = []
    for id, product in products.items():
        item = had[id][0] if id in had else OrderItem(request_id=request.id, product_id=id, unit_price=product.price)
        _change_stock(db, product, wanted.get(id, 0) - (item.quantity or 0))
        if id not in wanted:
            db.delete(item)
            continue
        item.quantity = wanted[id]
        db.add(item)
        items.append((item, product))
    db.flush()
    whole.items = sorted(items, key=lambda pair: pair[0].id)
    visit = whole.booking.price + whole.booking.visit_fee if whole.booking else 0
    request.total = visit + sum(item.quantity * item.unit_price for item, _ in items)
    request.order_status = "to_pack" if items else None


def _change_stock(db: Session, product: Product, more: int) -> None:
    if more > product.stock:
        left = f"only {product.stock} more in stock" if product.stock else "none in stock"
        raise ApiError("out_of_stock", f"{product.name}: {left}.")
    if more > 0:
        stock.take(db, {product.id: more})
    elif more < 0:
        stock.put_back(db, {product.id: -more})


def cancel_inside(db: Session, request_id: int, version: int) -> dict:
    """Cancel a request. Call it inside the locked transaction."""
    whole = _to_change(db, request_id, version)
    if whole.request.order_status == "to_pack":
        stock.put_back(db, {product.id: item.quantity for item, product in whole.items})
    if whole.booking:
        whole.booking.technician_id = whole.technician = None
    whole.request.status = "cancelled"
    reference.forget()
    return _changed(db, whole)


def pack(db: Session, request_id: int, version: int) -> dict:
    with transaction(db, lock=True):
        whole = _to_change(db, request_id, version)
        if whole.request.order_status != "to_pack":
            raise ApiError("not_allowed_now", "There is nothing to pack in this request.")
        whole.request.order_status = "packed"
        packed = _changed(db, whole)
    return packed


def set_status(db: Session, request_id: int, status: str, version: int) -> dict:
    """completed or cancelled. Cancelling frees the time and returns stock that isn't packed yet."""
    with transaction(db, lock=True):
        if status == "cancelled":
            return cancel_inside(db, request_id, version)
        whole = _to_change(db, request_id, version)
        if _needs(whole):
            raise ApiError("not_allowed_now", "Assign a technician and pack the order first.")
        whole.request.status = status
        done = _changed(db, whole)
    return done
