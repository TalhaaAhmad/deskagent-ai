"""What the owner sets up: the catalogue, the answers and the schedule."""

import pytest

from app.db.models import Booking, Product
from app.services import guide, reference, requests, slots
from tests.helpers import at, confirm, save
from tests.test_requests import code

SERVICE = {"name": "Fridge repair", "skill": "ac", "duration_min": 60, "price": 1700, "visit_fee": 500}
PRODUCT = {"name": "Fan regulator", "price": 650, "stock": 3}
KARIM = {"name": "Karim", "phone": "0300 0000009", "skills": ["ac"], "areas": ["Saddar"]}


def error(response, status=422):
    assert response.status_code == status, response.text
    return response.json()["error"]


def names(client, kind):
    return [item["name"] for item in client.get("/api/catalogue").json()[kind]]


# The catalogue


def test_a_new_service_is_offered_at_once(client):
    assert "Fridge repair" not in names(client, "services")  # and now it is kept in memory
    body = {**SERVICE, "other_names": ["Fridge theek", " fridge theek ", "Freezer"]}
    response = client.post("/api/owner/services", json=body)
    assert response.status_code == 201
    saved = response.json()
    assert saved["other_names"] == ["Fridge theek", "Freezer"] and saved["active"] is True
    assert client.get("/api/owner/services").json()["items"][-1] == saved
    assert "Fridge repair" in names(client, "services")


def test_only_what_is_sent_changes(client):
    before = client.get("/api/owner/services").json()["items"][0]
    after = client.patch("/api/owner/services/1", json={"price": 2700}).json()
    assert after.pop("updated_at").endswith("+05:00")
    assert after == {**{k: v for k, v in before.items() if k != "updated_at"}, "price": 2700}
    assert client.get("/api/catalogue").json()["services"][0]["price"] == 2700


def test_a_paused_item_is_not_offered_but_stays_in_the_list(client, db):
    client.patch("/api/owner/services/1", json={"active": False})
    client.patch("/api/owner/products/1", json={"active": False})
    assert "AC service" not in names(client, "services") and "Gree remote" not in names(client, "products")
    assert client.get("/api/owner/services").json()["total"] == 10
    assert code(save, db, at(15)) == "invalid_input"


def test_a_new_price_is_shown_before_an_old_draft_is_confirmed(client, db):
    draft = save(db, at(15))
    client.patch("/api/owner/services/1", json={"price": 2700})
    assert code(requests.confirm, db, draft["id"], draft["version"]) == "price_changed"


@pytest.mark.parametrize(
    "wrong",
    [
        {"price": -1},
        {"visit_fee": -1},
        {"price": 1.5},
        {"price": None},
        {"name": "  "},
        {"name": "ac gas refill"},  # another service has it
        {"duration_min": 45},  # visits start on the half hour
        {"duration_min": 0},
        {"skill": "painting"},
        {"other_names": ["  "]},
        {"total": 5},
    ],
)
def test_a_wrong_service_is_refused_beside_its_field(client, wrong):
    before = client.get("/api/owner/services").json()
    assert list(error(client.patch("/api/owner/services/1", json=wrong))["fields"]) == list(wrong)
    assert client.get("/api/owner/services").json() == before


def test_products_can_be_added_and_edited(client):
    saved = client.post("/api/owner/products", json=PRODUCT).json()
    assert (saved["size"], saved["other_names"], saved["stock"]) == (None, [], 3)
    path = f"/api/owner/products/{saved['id']}"
    assert client.patch(path, json={"size": "Large", "stock": 0}).json()["size"] == "Large"
    assert client.get("/api/catalogue").json()["products"][-1]["in_stock"] is False
    assert client.patch(path, json={"size": None}).json()["size"] is None
    assert "stock" in error(client.patch(path, json={"stock": -1}))["fields"]
    assert error(client.patch("/api/owner/products/999", json={"stock": 1}), 404)["code"] == "not_found"


def test_one_product_can_come_in_two_sizes(client):
    assert client.post("/api/owner/products", json={**PRODUCT, "size": "Small"}).status_code == 201
    assert client.post("/api/owner/products", json={**PRODUCT, "size": "Large"}).status_code == 201
    assert "name" in error(client.post("/api/owner/products", json={**PRODUCT, "size": "large"}))["fields"]


def test_adding_stock_never_loses_an_order(client, db):
    """The owner's screen still shows 6 when a customer buys one."""
    confirm(db, service_id=None, items={1: 1})
    assert client.patch("/api/owner/products/1", json={"add_stock": 1}).json()["stock"] == 6
    client.patch("/api/owner/products/1", json={"stock": 0})
    assert "stock" in error(client.patch("/api/owner/products/1", json={"add_stock": -1}))["fields"]


# The answers


def test_the_ai_uses_an_answer_until_it_is_switched_off(client, db):
    total = client.get("/api/owner/faqs").json()["total"]
    body = {"question": "Do you repair refrigerators?", "answer": "Not yet."}
    saved = client.post("/api/owner/faqs", json=body).json()
    assert saved == {**body, "id": saved["id"], "active": True}
    assert guide.search(db, "repair refrigerators")[0]["answer"] == "Not yet."
    path = f"/api/owner/faqs/{saved['id']}"
    assert client.patch(path, json={"answer": "Yes, since today."}).json()["question"] == body["question"]
    assert guide.search(db, "repair refrigerators")[0]["answer"] == "Yes, since today."
    client.patch(path, json={"active": False})
    assert body["question"] not in [article["question"] for article in reference.get(db).guide]
    assert client.get("/api/owner/faqs").json()["total"] == total + 1
    assert "answer" in error(client.patch(path, json={"answer": ""}))["fields"]


# Technicians


def test_a_new_technician_brings_a_new_area(client):
    saved = client.post("/api/owner/technicians", json={**KARIM, "areas": ["Saddar", "Regi"]}).json()
    assert (saved["phone"], saved["active"]) == ("03000000009", True)
    assert client.get("/api/owner/technicians").json()["items"][-1] == saved
    assert "Regi" in client.get("/api/catalogue").json()["areas"]


@pytest.mark.parametrize(
    "wrong", [{"phone": "123"}, {"skills": []}, {"skills": ["cook"]}, {"areas": []}, {"areas": [""]}, {"name": ""}]
)
def test_a_wrong_technician_is_refused_beside_the_field(client, wrong):
    assert list(error(client.post("/api/owner/technicians", json={**KARIM, **wrong}))["fields"]) == list(wrong)
    assert list(error(client.patch("/api/owner/technicians/1", json=wrong))["fields"]) == list(wrong)


def test_a_technician_with_a_visit_keeps_what_it_needs(client, db):
    visit = confirm(db, at(15))
    requests.assign(db, visit["id"], 1, visit["version"])
    for lost in ({"active": False}, {"skills": ["geyser"]}, {"areas": ["Gulbahar"]}):
        problem = error(client.patch("/api/owner/technicians/1", json=lost), 409)
        assert problem["code"] == "technician_busy" and visit["reference"] in problem["message"]
    assert client.patch("/api/owner/technicians/1", json={"name": "Bilal Khan"}).status_code == 200
    assert client.patch("/api/owner/technicians/3", json={"active": False}).status_code == 200


# Working hours and time off


def entry(technician_id=1, start=at(9), end=at(18), blocked=True):
    return {"technician_id": technician_id, "start_at": start, "end_at": end, "blocked": blocked}


def add(client, *args, **kwargs):
    return client.post("/api/owner/availability", json=entry(*args, **kwargs))


def free(db, day=24):
    return [slot["start_at"] for slot in slots.free_slots(db, 1, "Hayatabad", slots.date(2026, 12, day))]


def test_the_list_holds_the_days_that_were_asked_for(client):
    body = client.get("/api/owner/availability?from=2026-12-24&to=2026-12-24").json()
    assert body["total"] == len(body["items"]) == 4  # three working days, and Imran leaves at 1 pm
    assert [item for item in body["items"] if item["blocked"]] == [
        {"id": body["items"][-1]["id"], "technician_id": 2, "start_at": at(13), "end_at": at(18), "blocked": True}
    ]
    for wrong in ("from=2026-12-24&to=2026-12-23", "from=2026-01-01&to=2026-12-31", "from=2026-12-24"):
        assert "to" in error(client.get(f"/api/owner/availability?{wrong}"))["fields"]


def test_time_off_takes_the_times_away_and_removing_it_brings_them_back(client, db):
    before = free(db)
    assert at(9) in before and at(15) in before
    morning = add(client, 2, at(9), at(13)).json()["id"]  # Imran is already off from 1 pm
    others = [add(client, id).json()["id"] for id in (1, 3)]
    assert free(db) == []
    for id in (morning, *others):
        assert client.delete(f"/api/owner/availability/{id}").status_code == 204
    assert free(db) == before


def test_time_off_waits_until_the_visit_is_moved(client, db):
    visit = confirm(db, at(15))
    requests.assign(db, visit["id"], 1, visit["version"])
    problem = error(add(client, 1, at(16), at(18)), 409)
    assert problem["code"] == "technician_busy" and visit["reference"] in problem["message"]
    assert add(client, 1, at(9), at(15)).status_code == 201  # it ends when the visit starts
    items = client.get("/api/owner/availability?from=2026-12-24&to=2026-12-24").json()["items"]
    [hours] = [item["id"] for item in items if item["technician_id"] == 1 and not item["blocked"]]
    assert error(client.delete(f"/api/owner/availability/{hours}"), 409)["code"] == "technician_busy"


def test_new_working_hours_can_be_booked(client, db):
    assert free(db, 27) == []  # a Sunday
    assert add(client, 1, at(10, day=27), at(13, day=27), blocked=False).json()["blocked"] is False
    assert free(db, 27) == [at(10, day=27), at(11, 30, day=27)]


@pytest.mark.parametrize(
    "wrong, field",
    [
        ({"start": at(12), "end": at(12)}, "end_at"),
        ({"start": at(9, day=27), "end": at(18, day=28), "blocked": False}, "end_at"),
        ({"start": at(9, 15, day=27), "end": at(18, day=27), "blocked": False}, "start_at"),
        ({"start": "tomorrow"}, "start_at"),
    ],
)
def test_wrong_times_are_refused(client, wrong, field):
    assert field in error(add(client, **wrong))["fields"]


def test_the_same_time_is_never_added_twice(client):
    assert error(add(client, blocked=False), 409)["code"] == "not_allowed_now"
    assert add(client).status_code == 201
    assert "Remove that first" in error(add(client, 1, at(10), at(11)), 409)["message"]
    assert error(add(client, 99), 404)["code"] == "not_found"
    assert error(client.delete("/api/owner/availability/9999"), 404)["code"] == "not_found"


def set_days(client, ids, start=None, end=None, first="2026-12-24", last=None):
    hours = {"start": start, "end": end} if start else None
    body = {"technician_ids": ids, "first": first, "last": last or first, "hours": hours}
    return client.put("/api/owner/availability/days", json=body)


def of(response, id):
    return [
        (item["start_at"], item["end_at"], item["blocked"])
        for item in response.json()["items"]
        if item["technician_id"] == id
    ]


def test_a_day_gets_new_hours_in_one_step(client, db):
    saved = set_days(client, [2], "13:00", "18:00")  # Imran was off from 1 pm
    assert of(saved, 2) == [(at(13), at(18), False)] and len(saved.json()["items"]) == 3
    everyone = set_days(client, [1, 2, 3])
    assert everyone.json()["items"] == [] and free(db) == []
    set_days(client, [1], "09:00", "13:00")
    assert free(db) == [at(9), at(10, 30)]


def test_new_hours_skip_sundays_unless_it_is_the_day_that_was_chosen(client, db):
    saved = set_days(client, [1], "10:00", "13:00", first="2026-12-26", last="2026-12-28")
    assert [start for start, _, _ in of(saved, 1)] == [at(10, day=26), at(10, day=28)]
    assert len(of(set_days(client, [1], "10:00", "13:00", first="2026-12-27"), 1)) == 1


def test_a_long_time_off_keeps_its_other_days(client):
    assert add(client, 1, at(0, day=28), at(0, day=31)).status_code == 201
    assert set_days(client, [1], "09:00", "18:00", first="2026-12-29").status_code == 200
    body = client.get("/api/owner/availability?from=2026-12-28&to=2026-12-30")
    off = [(start, end) for start, end, blocked in of(body, 1) if blocked]
    assert off == [(at(0, day=28), at(0, day=29)), (at(0, day=30), at(0, day=31))]


def test_no_day_changes_while_a_visit_needs_the_time(client, db):
    visit = confirm(db, at(15))
    requests.assign(db, visit["id"], 1, visit["version"])
    before = client.get("/api/owner/availability?from=2026-12-24&to=2026-12-24").json()
    problem = error(set_days(client, [2, 1], "09:00", "13:00"), 409)
    assert problem["code"] == "technician_busy" and visit["reference"] in problem["message"]
    assert client.get("/api/owner/availability?from=2026-12-24&to=2026-12-24").json() == before  # Imran's day too
    assert set_days(client, [1], "15:00", "18:00").status_code == 200  # the visit still fits


@pytest.mark.parametrize(
    "wrong, field",
    [
        ({"start": "13:00", "end": "09:00"}, "end"),
        ({"start": "09:15", "end": "18:00"}, "start_at"),
        ({"last": "2026-12-23"}, "last"),
        ({"last": "2027-12-23"}, "last"),
        ({"ids": []}, "technician_ids"),
    ],
)
def test_wrong_days_are_refused(client, wrong, field):
    assert field in error(set_days(client, **{"ids": [1], **wrong}))["fields"]


# Editing a request


def edit(client, request, **changes):
    """changes may hold another version."""
    return client.patch(f"/api/owner/requests/{request['id']}", json={"version": request["version"], **changes})


def test_a_visit_moves_and_keeps_its_technician_only_if_they_are_free(client, db):
    visit = confirm(db, at(15))
    visit = requests.assign(db, visit["id"], 1, visit["version"])
    moved = edit(client, visit, start_at=at(10)).json()
    assert (moved["booking"]["start_at"], moved["booking"]["end_at"]) == (at(10), at(11, 30))
    assert moved["technician"]["id"] == 1 and moved["version"] == visit["version"] + 1
    moved = edit(client, moved, start_at=at(10, day=26)).json()
    assert moved["technician"]["id"] == 1
    other = confirm(db, at(9, day=28))
    requests.assign(db, other["id"], 1, other["version"])
    moved = edit(client, moved, start_at=at(9, 30, day=28)).json()
    assert moved["technician"] is None and moved["next_step"] == "assign"


def test_details_are_corrected_everywhere(client, db):
    visit = confirm(db, at(15))
    body = edit(client, visit, address="House 2, Street 9", phone="+92 300 1111111", problem="").json()
    assert body["customer"] == {**visit["customer"], "address": "House 2, Street 9", "phone": "03001111111"}
    assert body["booking"]["problem"] == "" and body["total"] == visit["total"]
    assert db.query(Booking).one().address == "House 2, Street 9"
    assert edit(client, body, address="House 2, Street 9").json()["version"] == body["version"]  # nothing changed


def test_items_change_the_stock_and_the_total(client, db):
    order = confirm(db, at(15), items={1: 2})
    client.patch("/api/owner/products/1", json={"price": 5000})  # the customer agreed to 1200
    body = edit(client, order, order_items=[{"product_id": 1, "quantity": 3}, {"product_id": 2, "quantity": 1}]).json()
    assert [(i["product_id"], i["quantity"], i["unit_price"]) for i in body["order_items"]] == [(1, 3, 1200), (2, 1, 800)]
    assert body["total"] == 3000 + 3 * 1200 + 800
    db.expire_all()
    assert (db.get(Product, 1).stock, db.get(Product, 2).stock) == (3, 13)
    body = edit(client, body, order_items=[]).json()
    assert (body["total"], body["order_status"], body["type"]) == (3000, None, "visit")
    db.expire_all()
    assert (db.get(Product, 1).stock, db.get(Product, 2).stock) == (6, 14)


def test_an_order_can_grow_only_while_there_is_stock_and_it_is_open(client, db):
    order = confirm(db, service_id=None, items={1: 6})
    problem = error(edit(client, order, order_items=[{"product_id": 1, "quantity": 7}]), 409)
    assert problem["code"] == "out_of_stock" and "none in stock" in problem["message"]
    assert error(edit(client, order, order_items=[]))["code"] == "invalid_input"
    assert error(edit(client, order, order_items=[{"product_id": 99, "quantity": 1}]))["code"] == "invalid_input"
    packed = requests.pack(db, order["id"], order["version"])
    assert error(edit(client, packed, order_items=[{"product_id": 1, "quantity": 1}]), 409)["code"] == "not_allowed_now"
    assert edit(client, packed, address="House 7", order_items=[{"product_id": 1, "quantity": 6}]).status_code == 200
    db.expire_all()
    assert db.get(Product, 1).stock == 0


def test_an_edit_that_fails_changes_nothing(client, db):
    order = confirm(db, at(15), items={1: 1})
    both = {"address": "House 9", "order_items": [{"product_id": 1, "quantity": 9}]}
    assert error(edit(client, order, start_at=at(10), **both), 409)["code"] == "out_of_stock"
    assert requests.get_request(db, order["id"]) == order


@pytest.mark.parametrize(
    "wrong, status, expected",
    [
        ({"start_at": at(17)}, 409, "slot_taken"),
        ({"start_at": at(10, 10)}, 422, "invalid_input"),
        ({"phone": "123"}, 422, "invalid_input"),
        ({"address": " "}, 422, "invalid_input"),
        ({"total": 1}, 422, "invalid_input"),
        ({"order_items": [{"product_id": 1, "quantity": 0}]}, 422, "invalid_input"),
        ({"version": 99, "address": "House 1"}, 409, "request_changed"),
    ],
)
def test_wrong_edits_are_refused_in_english(client, db, wrong, status, expected):
    visit = confirm(db, at(15))
    problem = error(edit(client, visit, **wrong), status)
    assert problem["code"] == expected and "Ye " not in problem["message"]
    assert requests.get_request(db, visit["id"]) == visit


def test_a_finished_request_and_an_order_without_a_visit(client, db):
    order = confirm(db, service_id=None, items={1: 1})
    assert error(edit(client, order, start_at=at(10)), 409)["code"] == "not_allowed_now"
    ended = requests.set_status(db, order["id"], "cancelled", order["version"])
    assert error(edit(client, ended, address="House 1"), 409)["code"] == "not_allowed_now"
