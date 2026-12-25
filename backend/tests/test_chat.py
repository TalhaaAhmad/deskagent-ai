"""The customer's chat through the API, with the mock AI or a scripted one."""

import uuid

import pytest

from app.db.models import Conversation, Message, Product, Service
from app.llm import get_llm
from app.llm.base import AIUnavailable
from app.llm.mock import MockLLM
from app.main import app
from app.services import conversations
from tests.helpers import at
from tests.test_agent import Script

FIRST = "AC service karwani hai, aur naya remote bhi chahiye"
DETAILS = "Ahmed. House 14, Street 6, Hayatabad Phase 3. 0300 0000000"


class Chat:
    """The customer's browser."""

    def __init__(self, client):
        self.client = client
        self.use(MockLLM())
        started = client.post("/api/conversations", json={"channel": "web"})
        assert started.status_code == 201
        self.id, self.token = started.json()["id"], started.json()["token"]

    def use(self, llm):
        app.dependency_overrides[get_llm] = lambda: llm

    def call(self, method, path, **kwargs):
        return self.client.request(method, f"/api{path}", headers={"X-Chat-Token": self.token}, **kwargs)

    def send(self, text, start_at=None, message_id=None, **action):
        action = {"type": "choose_slot", "start_at": start_at} if start_at else action or None
        body = {"client_message_id": message_id or str(uuid.uuid4()), "text": text, "action": action}
        return self.call("POST", f"/conversations/{self.id}/messages", json=body)

    def load(self):
        return self.call("GET", f"/conversations/{self.id}").json()

    def confirm(self, draft):
        return self.call("POST", f"/drafts/{draft['id']}/confirm", json={"version": draft["version"]})

    def ready(self, start_at=at(15)):
        """Everything up to the slip."""
        self.send(FIRST)
        self.send(DETAILS)
        return self.send("Kal, 3:00 pm", start_at).json()["draft"]


def starts(reply):
    return [slot["start_at"] for day in reply["days"] for slot in day["slots"]]


def fill_in(chat, problem="", **changes):
    customer = {"name": "Ahmed", "phone": "0300 0000000", "area": "Hayatabad", "address": "House 14, Street 6"}
    customer |= changes
    return chat.send("Ahmed, 0300 0000000", type="details", customer=customer, problem=problem)


@pytest.fixture
def chat(client):
    return Chat(client)


def test_a_booking_and_an_order_from_first_word_to_confirmed(chat):
    first = chat.send(FIRST).json()
    assert first["state"] == "collecting" and "naam" in first["message"]["text"]

    second = chat.send(DETAILS).json()
    assert second["state"] == "choosing_slot" and second["draft"]["missing"] == ["start_at"]
    assert starts(second)[0] == at(13, 30, day=23)  # still possible today
    # Friday has working hours, but everyone is off.
    assert [(day["date"][-2:], bool(day["slots"])) for day in second["days"]] == [
        ("23", True), ("24", True), ("25", False), ("26", True)
    ]  # fmt: skip

    third = chat.send("Kal, 3:00 pm", at(15)).json()
    assert third["state"] == "reviewing"
    assert third["draft"]["total"] == 4200 and third["draft"]["missing"] == []
    assert chat.load()["draft"] == third["draft"]

    done = chat.confirm(third["draft"])
    assert done.status_code == 200
    body = done.json()
    assert body["state"] == "confirmed" and body["request"]["reference"] in body["message"]["text"]
    assert chat.confirm(third["draft"]).json() == body  # pressing it twice

    loaded = chat.load()
    assert loaded["state"] == "confirmed" and loaded["request"] == body["request"]
    assert [m["sender"] for m in loaded["messages"]] == ["ai"] + ["customer", "ai"] * 3 + ["system"]

    listed = chat.client.get("/api/owner/requests").json()
    assert listed["items"][0]["summary"] == "AC service, Gree remote"
    technicians = chat.client.get(f"/api/owner/requests/{body['request']['id']}/technicians").json()["items"]
    given = chat.client.put(
        f"/api/owner/requests/{body['request']['id']}/technician",
        json={"technician_id": technicians[0]["id"], "version": body["request"]["version"]},
    ).json()
    assert given["technician"] == technicians[0] and given["needs"] == ["packing"]


def test_a_wrong_token_looks_like_no_chat(chat):
    draft = chat.ready()
    chat.token = "wrong"
    for response in (chat.send("hello"), chat.confirm(draft), chat.call("GET", f"/conversations/{chat.id}")):
        assert response.status_code == 404 and response.json()["error"]["code"] == "not_found"


def test_only_a_hash_of_the_token_is_stored(chat, db):
    assert chat.token not in db.get(Conversation, chat.id).token_hash


def test_the_same_message_twice_gets_the_same_reply(chat):
    message_id = str(uuid.uuid4())
    assert chat.send(FIRST, message_id=message_id).json() == chat.send(FIRST, message_id=message_id).json()
    assert len(chat.load()["messages"]) == 3


def test_a_message_can_be_sent_again_after_the_ai_fails(chat):
    class Down:
        def reply(self, *_):
            raise AIUnavailable("no answer")

    message_id = str(uuid.uuid4())
    chat.use(Down())
    failed = chat.send(FIRST, message_id=message_id)
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "ai_unavailable"
    chat.use(MockLLM())
    assert chat.send(FIRST, message_id=message_id).status_code == 200
    assert len(chat.load()["messages"]) == 3


def test_danger_never_reaches_the_ai(chat, db):
    script = Script("I should not be asked")
    chat.use(script)
    reply = chat.send("AC se jalne ki boo aa rahi hai").json()
    assert reply["state"] == "handed_over" and "main switch" in reply["message"]["text"]
    assert script.seen == []
    assert db.get(Conversation, chat.id).handover_reason == "danger"


def test_the_ai_is_silent_after_a_handover(chat):
    draft = chat.ready()
    first = chat.call("POST", f"/conversations/{chat.id}/handover").json()
    assert first["state"] == "handed_over"
    assert chat.call("POST", f"/conversations/{chat.id}/handover").json() == first
    script = Script("I should not be asked")
    chat.use(script)
    assert chat.send("koi hai?").json()["message"] is None
    assert script.seen == []
    assert chat.confirm(draft).json()["error"]["code"] == "not_allowed_now"


def test_the_ai_can_hand_over(chat):
    chat.use(Script({"hand_to_person": {"reason": "customer_asked"}}, "Hamari team rabta karegi."))
    reply = chat.send("insaan se baat karni hai").json()
    assert reply["state"] == "handed_over" and reply["message"]["text"] == "Hamari team rabta karegi."


def test_a_reply_is_dropped_when_a_person_took_over_meanwhile(chat, db):
    class Slow:
        def reply(self, *_):
            conversations.hand_over(db, chat.id, "customer_asked")
            return Script("Too late").reply(*_)

    chat.use(Slow())
    assert chat.send("hello").json()["message"] is None


def test_an_ai_that_never_finishes_hands_the_chat_over(chat):
    chat.use(Script({"search_catalog": {"query": "x"}}))
    assert chat.send("hmm").json()["state"] == "handed_over"


def test_a_taken_time_shows_other_times(client, chat):
    others = [Chat(client) for _ in range(2)]
    draft = chat.ready()
    for other in others:  # two of the two technicians free at 3 pm
        assert other.confirm(other.ready()).status_code == 200
    failed = chat.confirm(draft)
    body = failed.json()
    assert failed.status_code == 409 and body["error"]["code"] == "slot_taken"
    assert body["state"] == "choosing_slot" and body["draft"]["missing"] == ["start_at"]
    assert at(15) not in starts(body) and starts(body)[0] == at(9)
    again = chat.send("Kal, 9:00 am", at(9)).json()
    assert again["state"] == "reviewing" and again["draft"]["customer"]["name"] == "Ahmed"


def test_choosing_a_time_that_was_just_taken(chat):
    chat.send(FIRST)
    chat.send(DETAILS)
    reply = chat.send("Kal, 5:00 pm", at(17)).json()  # too late in the day
    assert reply["state"] == "choosing_slot" and starts(reply)[0] == at(9)


def test_a_new_price_needs_a_new_look(chat, db):
    draft = chat.ready()
    db.get(Service, 1).price = 2700
    db.commit()
    body = chat.confirm(draft).json()
    assert body["error"]["code"] == "price_changed" and body["state"] == "reviewing"
    assert body["draft"]["total"] == 4400
    assert chat.confirm(draft).json()["error"]["code"] == "draft_changed"
    assert chat.confirm(body["draft"]).status_code == 200


def test_sold_out_before_confirming(chat, db):
    draft = chat.ready()
    db.get(Product, 1).stock = 0
    db.commit()
    body = chat.confirm(draft).json()
    assert body["error"]["code"] == "out_of_stock" and body["state"] == "reviewing"
    assert chat.load()["messages"][-1]["text"] == body["error"]["message"]
    without = chat.send("Gree remote x 0", type="set_quantity", product_id=1, quantity=0).json()["draft"]
    assert chat.confirm(without).json()["request"]["total"] == 3000


def test_asking_for_another_day_shows_its_times(chat):
    chat.ready()
    chat.use(Script({"check_slots": {"service_id": 1, "area": "Hayatabad", "date": "2026-12-26"}}, "Kaunsa waqt?"))
    reply = chat.send("Doosra din dekhein").json()
    assert reply["state"] == "choosing_slot" and starts(reply)[0] == at(9, day=26)
    assert chat.load()["days"] == reply["days"]


def test_too_many_messages(chat, db):
    db.add_all(Message(conversation_id=chat.id, sender="customer", text="x") for _ in range(60))
    db.commit()
    assert chat.send("hello").status_code == 429
    assert chat.send("AC se dhuan aa raha hai").json()["state"] == "handed_over"  # danger always gets through


@pytest.mark.parametrize("text", ["", "   ", "x" * 1001])
def test_wrong_messages_are_refused(chat, text):
    assert chat.send(text).json()["error"]["code"] == "invalid_input"


# What the customer taps is answered by code


def test_the_details_form_and_buttons_never_ask_the_ai(chat):
    chat.send(FIRST)
    script = Script("I should not be asked")
    chat.use(script)

    reply = fill_in(chat, problem="Gree, 1.5 ton").json()
    assert reply["state"] == "choosing_slot" and "Ahmed" in reply["message"]["text"]
    assert reply["draft"]["booking"]["problem"] == "Gree, 1.5 ton"

    draft = chat.send("Kal, 3:00 pm", at(15)).json()["draft"]
    more = chat.send("Gree remote x 2", type="set_quantity", product_id=1, quantity=2).json()
    assert more["message"] is None and more["state"] == "reviewing"
    assert more["draft"]["total"] == draft["total"] + 1200 and more["draft"]["version"] > draft["version"]

    again = chat.send("Waqt badalna hai", type="change_time").json()
    assert again["state"] == "choosing_slot" and again["draft"]["booking"]["start_at"] == at(15)
    assert chat.send("Kal, 9:00 am", at(9)).json()["draft"]["booking"]["start_at"] == at(9)
    assert script.seen == []


def test_a_mistake_in_the_form_saves_nothing(chat):
    chat.send(FIRST)
    before = len(chat.load()["messages"])
    failed = fill_in(chat, phone="12345")
    assert failed.status_code == 422 and "phone" in failed.json()["error"]["fields"]
    assert fill_in(chat, name=" ").json()["error"]["fields"].keys() == {"name"}
    assert len(chat.load()["messages"]) == before
    assert fill_in(chat).json()["state"] == "choosing_slot"


def test_moving_to_another_area_asks_for_the_time_again(chat):
    chat.ready()
    assert fill_in(chat, area="Saddar").json()["state"] == "choosing_slot"


def test_too_many_items_is_explained(chat):
    chat.ready()
    failed = chat.send("Gree remote x 9", type="set_quantity", product_id=1, quantity=9)
    assert failed.json()["error"]["code"] == "out_of_stock"
    assert chat.load()["draft"]["order_items"][0]["quantity"] == 1


def test_danger_in_the_form_is_noticed(chat):
    chat.send(FIRST)
    assert fill_in(chat, problem="AC se dhuan nikal raha hai").json()["state"] == "handed_over"


def test_an_order_needs_no_time(chat):
    chat.send("remote chahiye")
    reply = fill_in(chat).json()
    assert reply["state"] == "reviewing" and "order" in reply["message"]["text"]


def test_a_button_can_ask_for_a_person(chat):
    draft = chat.ready()
    chat.confirm(draft)
    reply = chat.send("Booking ka waqt badalna hai", type="to_person").json()
    assert reply["state"] == "handed_over" and reply["message"]["text"] == conversations.HANDED_OVER
    assert chat.load()["request"]["status"] == "confirmed"  # still there to look at


def test_the_catalogue_for_customers_hides_the_stock(chat, db):
    db.get(Product, 2).stock = 0
    db.get(Service, 1).active = False
    db.commit()
    body = chat.client.get("/api/catalogue").json()
    assert "AC service" not in [service["name"] for service in body["services"]]
    assert [product["in_stock"] for product in body["products"][:3]] == [True, False, True]
    assert "stock" not in body["products"][0]
    assert body["areas"] == ["Gulbahar", "Hayatabad", "Saddar", "University Town"]


def test_the_form_can_answer_the_ais_question(chat):
    draft = {"customer": {}, "booking": {"service_id": 1}, "order_items": []}
    chat.use(Script({"create_draft": draft}, "Remote ke liye: aap ka AC kis brand ka hai?"))
    chat.send(FIRST)
    chat.use(Script({"create_draft": {**draft, "order_items": [{"product_id": 1}]}}, "Gree remote bhi shamil hai."))
    reply = fill_in(chat, problem="Gree, 1.5 ton").json()
    assert reply["message"]["text"] == "Gree remote bhi shamil hai."
    assert reply["state"] == "choosing_slot" and reply["draft"]["order_items"][0]["product_name"] == "Gree remote"
    assert reply["draft"]["booking"]["problem"] == "" and reply["draft"]["customer"]["name"] == "Ahmed"
