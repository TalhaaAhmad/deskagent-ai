"""The booking form, which works while the AI is off."""

import pytest

from app.db.models import Request
from app.services import conversations
from tests.helpers import AHMED, at, draft_for
from tests.test_requests import code

VISIT = {"service_id": 1, "start_at": at(15), "problem": "Gree"}


class Form:
    def __init__(self, visitor):
        self.api = visitor
        chat = visitor.post("/api/conversations", json={"channel": "form"}).json()
        self.id, self.headers = chat["id"], {"X-Chat-Token": chat["token"]}

    def send(self, booking=VISIT, order_items=(), **customer):
        body = {"customer": {**AHMED, **customer}, "booking": booking, "order_items": list(order_items)}
        return self.api.post(f"/api/conversations/{self.id}/drafts", json=body, headers=self.headers)

    def confirm(self, draft):
        path = f"/api/drafts/{draft['id']}/confirm"
        return self.api.post(path, json={"version": draft["version"]}, headers=self.headers)


@pytest.fixture
def form(client):
    return Form(client)


REMOTE = {"product_id": 1, "quantity": 2}


@pytest.mark.parametrize("booking, items, total", [(VISIT, [], 3000), (None, [REMOTE], 2400), (VISIT, [REMOTE], 5400)])
def test_a_visit_an_order_or_both(form, booking, items, total):
    response = form.send(booking, items)
    assert response.status_code == 201
    draft = response.json()
    assert (draft["total"], draft["missing"], draft["customer"]["phone"]) == (total, [], "03000000000")
    done = form.confirm(draft).json()
    assert done["state"] == "confirmed" and done["request"]["total"] == total


def test_the_team_can_read_what_the_form_asked_for(form):
    form.confirm(form.send(order_items=[REMOTE]).json())
    [chat] = form.api.get("/api/owner/conversations").json()["items"]
    assert chat["customer_name"] == "Ahmed" and chat["status"] == "finished"
    assert chat["last_message"].startswith("Booking form: AC service, Gree, Thu 24 Dec, 3:00 pm, Gree remote x 2, Ahmed")


def test_changing_the_form_changes_the_same_draft(form, db):
    first, second = form.send().json(), form.send(order_items=[REMOTE]).json()
    assert first["id"] == second["id"] and second["version"] == first["version"] + 1
    form.send(order_items=[REMOTE])  # nothing changed, so nothing is written again
    chat = form.api.get(f"/api/conversations/{form.id}", headers=form.headers).json()
    assert [message["sender"] for message in chat["messages"]] == ["ai", "customer", "customer"]
    assert db.query(Request).count() == 1


@pytest.mark.parametrize(
    "wrong, field",
    [
        ({"phone": "123"}, "phone"),
        ({"area": "Lahore"}, "area"),
        ({"name": ""}, "name"),
        ({"booking": None}, "booking"),
        ({"booking": {**VISIT, "start_at": ""}}, "start_at"),
        ({"booking": {**VISIT, "service_id": 99}}, "service_id"),
        ({"order_items": [{"product_id": 1, "quantity": 0}]}, "quantity"),
    ],
)
def test_mistakes_are_shown_beside_their_field(form, wrong, field):
    response = form.send(**wrong)
    assert response.status_code == 422 and field in response.json()["error"]["fields"]


def test_a_time_that_was_just_taken(form):
    for _ in range(2):
        other = Form(form.api)
        assert other.confirm(other.send().json()).status_code == 200
    assert form.send().json()["error"]["code"] == "slot_taken"


def test_only_the_customer_can_use_the_chat_and_not_too_often(form, db):
    stranger = Form(form.api)
    stranger.id = form.id
    assert stranger.send().status_code == 404
    conversations.fill_form(db, form.id, draft_for(at(15)), limit=1)
    assert code(conversations.fill_form, db, form.id, draft_for(at(15)), limit=1) == "too_many_requests"


def test_a_person_who_has_the_chat_keeps_it(form):
    form.api.post(f"/api/conversations/{form.id}/handover", headers=form.headers)
    assert form.send().json()["error"]["code"] == "not_allowed_now"


def test_free_times_come_in_the_shape_of_the_chat(visitor):
    days = visitor.get("/api/slots?service_id=1&area=Hayatabad&date=2026-12-24").json()["days"]
    assert days[0]["date"] == "2026-12-24" and {"start_at": at(15), "end_at": at(16, 30)} in days[0]["slots"]
    assert visitor.get("/api/slots?service_id=1&area=Hayatabad").json()["days"][0]["date"] == "2026-12-23"
    assert visitor.get("/api/slots?service_id=1&area=Hayatabad&date=9999-12-31").json()["days"] == []
    assert visitor.get("/api/slots?service_id=1&area=Lahore").json()["error"]["fields"].keys() == {"area"}
