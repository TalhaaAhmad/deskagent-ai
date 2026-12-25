from app.db.models import Technician
from app.services import requests
from tests.helpers import at, confirm
from tests.test_chat import Chat


def today(client, day="2026-12-24"):
    return client.get(f"/api/owner/today?date={day}").json()


def test_a_quiet_day(client):
    body = client.get("/api/owner/today").json()
    assert body["date"] == "2026-12-23" and body["is_today"]
    assert (body["opens_at"], body["closes_at"]) == (at(9, day=23), at(18, day=23))
    assert body["counts"] == {"visits": 0, "unassigned": 0, "orders_to_pack": 0, "waiting_chats": 0}
    assert [person["name"] for person in body["technicians"]] == ["Bilal", "Imran", "Usman"]
    assert client.get("/api/owner/today?date=soon").status_code == 422


def test_days_off(client, db):
    friday, sunday = today(client, "2026-12-25"), today(client, "2026-12-27")
    assert all(person["off"] for person in friday["technicians"]) and friday["opens_at"]
    assert all(person["off"] for person in sunday["technicians"]) and sunday["opens_at"] is None
    # Imran is off only in the afternoon of the 24th, so he still works that day.
    assert not any(person["off"] for person in today(client)["technicians"])
    db.get(Technician, 3).active = False
    db.commit()
    assert len(today(client)["technicians"]) == 2


def test_the_day_shows_its_visits(client, db):
    late, early = confirm(db, at(15)), confirm(db, at(9))
    confirm(db, at(9, day=26))
    gone = confirm(db, at(12))
    requests.set_status(db, gone["id"], "cancelled", gone["version"])
    done = requests.assign(db, early["id"], 1, early["version"])
    requests.set_status(db, early["id"], "completed", done["version"])

    body = today(client)
    assert [visit["id"] for visit in body["visits"]] == [early["id"], late["id"]]
    first, second = body["visits"]
    assert first["status"] == "completed" and first["technician"]["name"] == "Bilal"
    assert (second["end_at"], second["area"]) == (at(16, 30), "Hayatabad")
    assert body["counts"]["visits"] == 2 and body["counts"]["unassigned"] == 1


def test_visits_to_assign_include_the_coming_days(client, db):
    saturday, thursday = confirm(db, at(9, day=26)), confirm(db, at(15))
    waiting = today(client)["to_assign"]
    assert [visit["id"] for visit in waiting] == [thursday["id"], saturday["id"]]
    assert [person["name"] for person in waiting[0]["free"]] == ["Bilal", "Usman"]  # Imran is off that afternoon
    assert [person["name"] for person in waiting[1]["free"]] == ["Bilal", "Imran"]  # Usman is off on Saturday

    path = f"/api/owner/requests/{thursday['id']}/technician"
    body = {"technician_id": waiting[0]["free"][0]["id"], "version": waiting[0]["version"]}
    assert client.put(path, json=body).status_code == 200
    assert [visit["id"] for visit in today(client)["to_assign"]] == [saturday["id"]]


def test_a_busy_technician_is_not_offered(client, db):
    first = confirm(db, at(15))
    requests.assign(db, first["id"], 1, first["version"])
    confirm(db, at(16))
    assert [person["name"] for person in today(client)["to_assign"][0]["free"]] == ["Usman"]


def test_orders_to_pack(client, db):
    delivery = confirm(db, service_id=None, items={2: 2, 1: 1})
    with_visit = confirm(db, at(15), items={3: 1})
    confirm(db, at(9))
    orders = today(client)["orders_to_pack"]
    assert [order["id"] for order in orders] == [with_visit["id"], delivery["id"]]
    assert [order["parts"] for order in orders] == ["AC capacitor", "AC filter x2, Gree remote"]
    path = f"/api/owner/requests/{delivery['id']}/pack"
    assert client.post(path, json={"version": orders[1]["version"]}).status_code == 200
    assert today(client)["counts"]["orders_to_pack"] == 1


def test_waiting_chats_with_danger_first(client):
    asked, smoke, quiet = Chat(client), Chat(client), Chat(client)
    asked.send("Bhai koi hai?")
    asked.call("POST", f"/conversations/{asked.id}/handover")
    smoke.send("AC se dhuan nikal raha hai")
    quiet.send("AC service karwani hai")
    assert [chat["id"] for chat in today(client)["waiting_chats"]] == [smoke.id, asked.id]
