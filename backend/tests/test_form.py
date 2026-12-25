"""Booking with taps alone, which works while the AI is down. /form opens the chat like this."""

import pytest

from tests.helpers import at
from tests.test_chat import Chat, Down, fill_in, starts


@pytest.fixture
def chat(client):
    chat = Chat(client)
    chat.use(Down())
    return chat


def test_a_visit_from_the_list_to_the_booking(chat):
    menu = chat.send("Kaam chunna hai", type="show_services").json()
    assert menu["message"]["text"] == "Kaunsa kaam hai?" and menu["message"]["card"] == "services"
    assert len(menu["services"]) == 10 and chat.load()["services"] == menu["services"]

    times = chat.send("AC service", type="choose_service", service_id=1).json()
    assert times["state"] == "choosing_slot" and times["draft"]["booking"]["service_name"] == "AC service"
    assert at(9) in starts(times) and times["message"]["work"] == "Khali waqt dekhe"
    assert chat.send("Thu 24 Dec, 9:00 am", at(9)).json()["form"]
    ready = fill_in(chat).json()
    assert ready["state"] == "reviewing" and ready["draft"]["total"] == 3000
    assert chat.confirm(ready["draft"]).json()["request"]["booking"]["start_at"] == at(9)


def test_an_order_from_the_list(chat):
    shop = chat.send("Part chahiye", type="show_products").json()
    assert shop["message"]["work"] == "Stock dekha" and all(product["in_stock"] for product in shop["products"])
    order = chat.send("Gree remote", type="choose_products", items=[{"product_id": 1, "quantity": 1}]).json()
    assert order["form"] and fill_in(chat).json()["draft"]["total"] == 1200


def test_another_service_keeps_the_rest(chat):
    chat.send("Gree remote", type="choose_products", items=[{"product_id": 1, "quantity": 1}])
    chat.send("AC service", type="choose_service", service_id=1)
    changed = chat.send("Gas refill", type="choose_service", service_id=3).json()["draft"]
    assert changed["booking"]["service_id"] == 3 and changed["order_items"][0]["product_id"] == 1


def test_what_isnt_in_the_list_is_refused(chat):
    for wrong in ({"type": "choose_service", "service_id": 99}, {"type": "choose_products", "items": []}):
        assert chat.send("x", **wrong).json()["error"]["code"] == "invalid_input"


def test_the_team_can_read_it_in_the_chats(chat):
    chat.send("AC service", type="choose_service", service_id=1)
    [row] = chat.client.get("/api/owner/conversations").json()["items"]
    assert row["last_message"] == "AC service"


def test_more_free_times_come_in_the_shape_of_the_chat(visitor):
    days = visitor.get("/api/slots?service_id=1&area=Hayatabad&date=2026-12-24").json()["days"]
    assert days[0]["date"] == "2026-12-24" and {"start_at": at(15), "end_at": at(16, 30)} in days[0]["slots"]
    assert visitor.get("/api/slots?service_id=1").json()["days"][0]["slots"]  # also before the area is known
    assert visitor.get("/api/slots?service_id=1&area=Hayatabad&date=9999-12-31").json()["days"] == []
    assert visitor.get("/api/slots?service_id=1&area=Lahore").json()["error"]["fields"].keys() == {"area"}
