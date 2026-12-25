"""The plans of the owner's AI: trying one out changes nothing, and the owner's yes does all of it or nothing."""

import uuid
from datetime import date

import pytest
from sqlalchemy import func, select

from app.agent import owner, owner_tools, plan, tools
from app.db.models import Availability, Booking, Conversation, Message, Product, Request, Technician
from app.services import conversations, inbox, reference, requests, slots
from tests.helpers import AHMED, at, confirm, new_chat
from tests.test_agent import Script, say
from tests.test_chat import Chat
from tests.test_owner_ai import say as tell_owner

KARIM = {"do": "add_technician", "name": "Karim", "phone": "0300 0000009", "skills": ["ac"], "areas": ["Hayatabad", "Karkhano"]}
HOURS = {"do": "set_hours", "technicians": ["Karim"], "first": "2026-12-24", "last": "2027-01-02", "start": "09:00", "end": "18:00"}


def prepare(db, *steps, **desk):
    desk = owner_tools.Desk(**desk)
    return owner_tools.KIT.run(db, desk, "prepare_plan", {"steps": list(steps)})[0], desk


def approve(client, desk):
    response = client.post("/api/owner/assistant/approve", json={"steps": desk.steps, "shown": desk.shown})
    assert response.status_code == 200, response.text
    return response.json()


def do(client, db, *steps):
    """Prepared, approved and done."""
    result, desk = prepare(db, *steps)
    assert result["ok"], result
    assert approve(client, desk)["done"] is True
    return desk.shown


def facts(step):
    return {fact["name"]: fact["value"] if fact["before"] is None else (fact["before"], fact["value"]) for fact in step["facts"]}


def count(db, model):
    db.rollback()
    return db.scalar(select(func.count()).select_from(model))


def test_a_whole_plan_is_tried_out_and_nothing_stays(db):
    visit = confirm(db, at(15))
    before = [count(db, model) for model in (Technician, Availability, Request)]
    result, desk = prepare(db, KARIM, HOURS, {"do": "assign", "request_id": visit["id"], "technician": "Karim"})
    assert result["ok"], result
    add, hours, assign = desk.shown
    assert facts(add) == {"Phone": "03000000009", "Can do": "AC", "Goes to": "Hayatabad, Karkhano"}
    assert facts(hours) == {"Days": "Thu 24 Dec to Sat 2 Jan, without Sundays", "Hours": "9:00 am to 6:00 pm"}
    assert assign["title"] == "Send Karim to Ahmed" and facts(assign)["When"] == "Thu 24 Dec, 3:00 pm"
    assert [count(db, model) for model in (Technician, Availability, Request)] == before
    assert "Karkhano" not in reference.get(db).areas  # nobody else sees what was only tried out
    assert requests.get_request(db, visit["id"]) == visit


def test_the_owners_yes_does_all_of_it(client, db):
    visit = confirm(db, at(15))
    do(client, db, KARIM, HOURS, {"do": "assign", "request_id": visit["id"], "technician": "Karim"})
    assert requests.get_request(db, visit["id"])["technician"]["name"] == "Karim"
    assert "Karkhano" in client.get("/api/catalogue").json()["areas"]
    assert slots.free_slots(db, 1, "Karkhano", date(2026, 12, 28))


def test_nothing_is_done_when_a_step_would_now_do_something_else(client, db):
    visit = confirm(db, at(9))
    price = {"do": "edit_service", "service_id": 1, "price": 2700}
    _, desk = prepare(db, price, {"do": "move", "request_id": visit["id"], "new_start_at": at(11)})
    assert facts(desk.shown[0]) == {"Price": ("Rs 2,500", "Rs 2,700")}
    client.patch("/api/owner/services/1", json={"price": 2600})
    answer = approve(client, desk)
    assert answer["done"] is False and facts(answer["shown"][0]) == {"Price": ("Rs 2,600", "Rs 2,700")}
    assert client.get("/api/owner/services").json()["items"][0]["price"] == 2600
    assert requests.get_request(db, visit["id"]) == visit
    desk.shown = answer["shown"]
    assert approve(client, desk)["done"] is True


def test_a_step_that_became_impossible_stops_the_whole_plan(client, db):
    visit = confirm(db, at(15))
    step = {"do": "assign", "request_id": visit["id"], "technician": "Usman"}
    _, desk = prepare(db, {"do": "edit_product", "product_id": 1, "add_stock": 5}, step)
    requests.set_status(db, visit["id"], "cancelled", visit["version"])
    response = client.post("/api/owner/assistant/approve", json={"steps": desk.steps, "shown": desk.shown})
    assert response.status_code == 409 and response.json()["error"]["message"].startswith("Step 2: ")
    assert db.get(Product, 1, populate_existing=True).stock == 6


def test_what_is_impossible_is_never_prepared(db):
    visit, order = confirm(db, at(15), items={1: 1}), confirm(db, service_id=None, items={1: 1})
    other = confirm(db, at(15))
    id, chat = visit["id"], new_chat(db)["id"]
    booking = {"do": "book", "conversation_id": None, "service_id": 1, "start_at": at(9)}
    for code, *steps in (
        ("technician_busy", {"do": "assign", "request_id": id, "technician": "Imran"}),  # off that afternoon
        ("not_found", {"do": "assign", "request_id": id, "technician": "Nobody"}),
        ("not_allowed_now", {"do": "assign", "request_id": order["id"], "technician": "Bilal"}),
        ("not_allowed_now", {"do": "complete", "request_id": id}),
        ("not_found", {"do": "pack", "request_id": 999}),
        ("invalid_input", {"do": "pack"}),
        ("not_allowed_now", {"do": "pack", "request_id": id}, {"do": "pack", "request_id": id}),
        ("slot_taken", {"do": "move", "request_id": id, "new_start_at": at(17)}),
        ("not_allowed_now", {"do": "move", "request_id": id, "new_start_at": at(15)}),
        ("not_allowed_now", {"do": "edit_service", "service_id": 1, "price": 2500}),
        ("invalid_input", {"do": "add_product", "name": "Tape", "price": -1, "stock": 1}),
        ("invalid_input", KARIM | {"name": "bilal"}),
        ("not_found", {"do": "message", "conversation_id": chat, "text": "Hello", "then": "you_answer"}),  # nobody wrote there
        ("draft_incomplete", booking),
        ("slot_taken", booking | {"start_at": at(9, day=27), **AHMED}),
        (
            "technician_busy",  # each of them alone would be possible
            {"do": "assign", "request_id": id, "technician": "Bilal"},
            {"do": "assign", "request_id": other["id"], "technician": "Bilal"},
        ),
    ):
        result, desk = prepare(db, *steps)
        assert not result["ok"] and result["error"]["code"] == code, (steps, result)
        assert desk.steps == [] and desk.shown == []


def test_every_kind_of_step(client, db):
    visit = confirm(db, at(9), items={1: 1})
    id = visit["id"]
    assert facts(do(client, db, {"do": "edit_request", "request_id": id, "address": "House 2", "order_items": []})[0]) == {
        "Request": "2401, AC service, Gree remote",
        "Address": (AHMED["address"], "House 2"),
        "Products": ("Gree remote", "None"),
        "Total": ("Rs 4,200", "Rs 3,000"),
    }
    [move] = do(client, db, {"do": "move", "request_id": id, "new_start_at": at(11)})
    assert facts(move)["Time"] == ("Thu 24 Dec, 9:00 am", "Thu 24 Dec, 11:00 am")
    do(client, db, {"do": "edit_technician", "technician": "Usman", "active": False})
    [off] = do(client, db, {"do": "set_hours", "technicians": ["Imran"], "first": "2026-12-28", "last": "2026-12-28"})
    assert off["title"] == "Give Imran time off" and facts(off)["Hours"] == ("9:00 am to 6:00 pm", "Off")
    some = {"first": "2026-12-28", "last": "2027-01-03", "start": "10:00", "end": "14:00", "weekdays": ["mon", "wed"]}
    do(client, db, {"do": "set_hours", "technicians": ["everyone"], **some})
    hours = owner_tools.KIT.run(db, owner_tools.Desk(), "get_schedule", {"first": "2026-12-28", "last": "2026-12-30"})[0]
    bilal = hours["data"]["hours"]["Bilal"]
    assert bilal["Mon 2026-12-28"] == ["10:00-14:00"] and bilal["Tue 2026-12-29"] == ["09:00-18:00"]
    service = {"name": "Fridge repair", "skill": "ac", "duration_min": 60, "price": 1700, "visit_fee": 500}
    do(
        client,
        db,
        {"do": "add_service", **service},
        {"do": "add_product", "name": "Tape", "price": 100, "stock": 9},
        {"do": "add_answer", "question": "Do you repair fridges?", "answer": "Yes."},
        {"do": "edit_answer", "answer_id": 1, "active": False},
        {"do": "cancel", "request_id": id},
    )
    setup = owner_tools.KIT.run(db, owner_tools.Desk(), "get_setup", {})[0]["data"]
    assert setup["services"][-1]["name"] == "Fridge repair" and setup["products"][-1]["stock"] == 9
    assert setup["answers"][0]["active"] is False and requests.get_request(db, id)["status"] == "cancelled"


def test_booking_for_somebody_who_called(client, db):
    step = {"do": "book", "conversation_id": None, "service_id": 1, "start_at": at(15), "technician": "Usman", **AHMED}
    [booked] = do(client, db, step)
    assert facts(booked)["Total"] == "Rs 3,000" and facts(booked)["Technician"] == "Usman"
    request = client.get("/api/owner/requests").json()["items"][0]
    assert request["customer_name"] == "Ahmed" and request["technician"]["name"] == "Usman"
    assert client.get("/api/owner/conversations").json()["items"] == []  # they never wrote


# Offers in the chat


@pytest.fixture
def kamran(client, db):
    """A customer whose chat waits for the owner."""
    chat = Chat(client)
    chat.use(Script({"hand_to_person": {"reason": "unusual_request", "summary": "Discount"}, **say("Team batayegi.")}))
    chat.send("AC service karwani hai, discount milega?")
    assert db.get(Conversation, chat.id).status == "waiting"
    return chat


def offer(chat, **more):
    return {"do": "offer", "conversation_id": chat.id, "text": "Ye theek hai?", "service_id": 1, **more}


def test_an_offer_is_booked_by_a_clear_yes(client, db, kamran):
    step = offer(kamran, start_at=at(15), technician="Usman", agreed_price=2000, **(AHMED | {"name": "Kamran"}))
    [shown] = do(client, db, step)
    assert facts(shown)["Price"] == ("Rs 2,500", "Rs 2,000") and facts(shown)["Total"] == "Rs 2,500"
    screen = kamran.load()
    assert screen["state"] == "reviewing" and screen["draft"]["total"] == 2500
    assert screen["messages"][-1]["sender"] == "person" and screen["messages"][-1]["text"] == "Ye theek hai?"
    reply = kamran.send("Ji theek hai").json()
    assert reply["state"] == "confirmed" and reply["request"]["total"] == 2500
    assert reply["message"]["sender"] == "system" and reply["request"]["reference"] in reply["message"]["text"]
    assert reply["request"]["technician"]["name"] == "Usman"
    assert db.scalar(select(Booking.price)) == 2000


def test_the_confirm_button_works_for_an_offer_too(client, db, kamran):
    do(client, db, offer(kamran, start_at=at(15), agreed_price=2000, **AHMED))
    assert kamran.confirm(kamran.load()["draft"]).json()["request"]["total"] == 2500


def test_the_customer_fills_in_what_an_offer_leaves_open(client, db, kamran):
    [shown] = do(client, db, offer(kamran, agreed_price=2000, technician="Bilal"))
    assert facts(shown)["When"] == "The customer chooses a free time"
    screen = kamran.load()
    assert screen["state"] == "choosing_slot" and screen["days"]
    reply = kamran.send("Kal 3 baje", at(15)).json()
    assert reply["form"] is True
    kamran.send("Kamran", type="details", customer=AHMED).json()
    screen = kamran.load()
    assert screen["state"] == "reviewing" and screen["draft"]["total"] == 2500  # the agreed price stays
    # The owner didn't offer exactly this, so words aren't enough any more.
    kamran.use(Script(say("Ek nazar dekh lein.", "summary")))
    assert kamran.send("Haan").json()["state"] == "reviewing"
    assert kamran.confirm(screen["draft"]).json()["request"]["technician"]["name"] == "Bilal"


def test_any_other_answer_to_an_offer_goes_to_the_ai(client, db, kamran):
    do(client, db, offer(kamran, start_at=at(15), **AHMED))
    script = Script(say("Kaunsa waqt theek rahega?"))
    kamran.use(script)
    assert kamran.send("Haan, lekin 5 baje").json()["state"] != "confirmed"
    assert "THE TEAM SENT THIS DRAFT AS AN OFFER" in script.system[-1]


def test_an_offer_for_a_time_that_is_gone_shows_other_times(client, db, kamran):
    do(client, db, offer(kamran, start_at=at(15), **AHMED))
    for _ in range(2):  # Bilal and Usman are all who work then
        confirm(db, at(15))
    reply = kamran.send("Haan").json()
    assert reply["state"] == "choosing_slot" and reply["request"] is None
    assert "available nahi" in kamran.load()["messages"][-1]["text"]


def test_the_ai_goes_on_with_what_the_owner_wants(client, db, kamran):
    step = {"do": "message", "conversation_id": kamran.id, "text": "Kaunsa din theek hai?", "then": "ai_goes_on"}
    [shown] = do(client, db, step | {"instruction": "Book an AC service for the day they say."})
    assert facts(shown)["Then"] == "The AI goes on. Book an AC service for the day they say."
    script = Script(say("Theek hai."))
    kamran.use(script)
    kamran.send("Kal")
    assert "THE OWNER WANTS YOU TO DO THIS" in script.system[-1] and "for the day they say" in script.system[-1]


def test_a_message_can_keep_the_chat_for_the_owner(client, db, kamran):
    do(client, db, {"do": "message", "conversation_id": kamran.id, "text": "Main dekh raha hoon.", "then": "you_answer"})
    assert db.get(Conversation, kamran.id, populate_existing=True).status == "person"
    assert kamran.load()["messages"][-1]["text"] == "Main dekh raha hoon."


def test_booking_in_a_waiting_chat_gives_it_back_to_the_ai(client, db, kamran):
    do(client, db, {"do": "book", "conversation_id": kamran.id, "service_id": 1, "start_at": at(15), **AHMED})
    chat = db.get(Conversation, kamran.id, populate_existing=True)
    assert (chat.status, chat.state) == ("ai", "confirmed")
    assert kamran.load()["request"]["total"] == 3000


# What is prepared for a waiting chat before the owner asks


def test_the_next_step_for_a_waiting_chat_is_ready(client, db, kamran):
    steps = [offer(kamran, start_at=at(15), **AHMED)]
    script = Script({"prepare_plan": {"steps": steps}, **tell_owner("Kamran wants an AC service. I prepared an offer.")})
    assert owner.prepare(db, script, kamran.id)
    assert f"chat {kamran.id}" in script.seen[0]["text"]
    [item] = client.get("/api/owner/assistant/prepared").json()["items"]
    assert item["conversation_id"] == kamran.id and item["text"].startswith("Kamran wants")
    assert count(db, Request) == 0
    yes = {"steps": item["steps"], "shown": item["shown"]}
    assert client.post("/api/owner/assistant/approve", json=yes).json()["done"] is True
    assert client.get("/api/owner/assistant/prepared").json()["items"] == []


def test_a_customer_cannot_make_the_ai_prepare_anything_else(db, kamran):
    visit = confirm(db, at(15))
    for step in (
        {"do": "cancel", "request_id": visit["id"]},
        offer(kamran, start_at=at(15), agreed_price=0, **AHMED),
        {"do": "message", "conversation_id": kamran.id + 1, "text": "Hi", "then": "you_answer"},
    ):
        result, desk = prepare(db, step, waiting_chat=kamran.id)
        assert result["error"]["code"] == "not_allowed_now" and desk.steps == []


def test_what_was_prepared_goes_when_the_owner_drops_it_or_answers(client, db, kamran):
    ready = {"text": "Ready", "steps": [], "shown": []}
    inbox.keep_prepared(db, kamran.id, ready)
    assert client.delete(f"/api/owner/assistant/prepared/{kamran.id}").status_code == 204
    assert inbox.list_prepared(db) == []
    inbox.keep_prepared(db, kamran.id, ready)
    inbox.take_over(db, kamran.id)
    inbox.reply(db, kamran.id, "Assalam o alaikum")
    assert inbox.list_prepared(db) == []


def test_only_the_owner_can_approve(visitor):
    for method, path in (("POST", "approve"), ("GET", "prepared"), ("DELETE", "prepared/1")):
        assert visitor.request(method, f"/api/owner/assistant/{path}", json={"steps": [], "shown": []}).status_code == 401
