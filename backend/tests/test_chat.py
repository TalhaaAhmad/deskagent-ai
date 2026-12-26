"""The customer's chat through the API, with the mock AI or a scripted one."""

import json
import uuid

import pytest

from app.db.models import Conversation, Message, Product, Service
from app.agent import phrases
from app.llm import get_llm
from app.llm.base import AIUnavailable
from app.llm.mock import MockLLM
from app.main import app
from app.services import conversations
from tests.helpers import at
from tests.test_agent import Script, say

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
        return self.check(self.send("Kal, 3:00 pm", start_at).json()["draft"])["draft"]

    def check(self, draft):
        """The button of the filled-in details form."""
        return self.send("Ahmed, House 14", type="details", customer=draft["customer"]).json()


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
    first = chat.send(FIRST).json()  # the time comes first, before any address
    assert first["state"] == "choosing_slot" and starts(first)
    assert first["draft"]["missing"] == ["name", "phone", "area", "address", "start_at"]

    second = chat.send(DETAILS).json()
    assert second["state"] == "choosing_slot" and second["draft"]["missing"] == ["start_at"]
    assert starts(second)[0] == at(13, 30, day=23)  # still possible today
    # Friday has working hours, but everyone is off.
    assert [(day["date"][-2:], bool(day["slots"])) for day in second["days"]] == [
        ("23", True), ("24", True), ("25", False), ("26", True)
    ]  # fmt: skip

    third = chat.send("Kal, 3:00 pm", at(15)).json()
    assert third["form"] and third["draft"]["missing"] == []  # everything is known, so the customer checks it

    fourth = chat.check(third["draft"])
    assert fourth["state"] == "reviewing" and fourth["draft"]["total"] == 4200
    assert chat.load()["draft"] == fourth["draft"]

    done = chat.confirm(fourth["draft"])
    assert done.status_code == 200
    body = done.json()
    assert body["state"] == "confirmed" and body["request"]["reference"] in body["message"]["text"]
    assert chat.confirm(fourth["draft"]).json() == body  # pressing it twice

    loaded = chat.load()
    assert loaded["state"] == "confirmed" and loaded["request"] == body["request"]
    assert [m["sender"] for m in loaded["messages"]] == ["ai"] + ["customer", "ai"] * 4 + ["system"]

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
    summary = "Wants to talk about an old AC. Nothing is booked."
    hand = {"hand_to_person": {"reason": "customer_asked", "summary": summary}, **say("Hamari team rabta karegi.")}
    chat.use(Script(hand))
    reply = chat.send("insaan se baat karni hai").json()
    assert reply["state"] == "handed_over" and reply["message"]["text"] == "Hamari team rabta karegi."
    assert chat.client.get(f"/api/owner/conversations/{chat.id}").json()["handover_summary"] == summary


def test_a_reply_is_dropped_when_a_person_took_over_meanwhile(chat, db):
    class Slow:
        def reply(self, *_):
            conversations.hand_over(db, chat.id, "customer_asked")
            return Script("Too late").reply(*_)

    chat.use(Slow())
    assert chat.send("hello").json()["message"] is None


def test_an_ai_that_never_finishes_hands_the_chat_over(chat):
    chat.use(Script({"search_help": {"query": "xx"}}))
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
    look = {"check_slots": {"service_id": 1, "area": "Hayatabad", "date": "2026-12-26"}}
    chat.use(Script(look, say("Kaunsa waqt?", "times")))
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


# What the customer taps is saved by code, and the AI goes on from there


class Down:
    def reply(self, *_):
        raise AIUnavailable("no answer")


def test_buttons_that_need_no_words_never_wait_for_the_ai(chat):
    draft = chat.ready()
    script = Script("I should not be asked")
    chat.use(script)
    more = chat.send("Gree remote x 2", type="set_quantity", product_id=1, quantity=2).json()
    assert more["message"] is None and more["state"] == "reviewing"
    assert more["draft"]["total"] == draft["total"] + 1200 and more["draft"]["version"] > draft["version"]
    again = chat.send("Waqt badalna hai", type="change_time").json()
    assert again["state"] == "choosing_slot" and again["draft"]["booking"]["start_at"] == at(15)
    assert script.seen == []


def test_the_ai_hears_what_was_tapped(chat):
    """When it asked something that no button answers, it goes on with that itself."""
    draft = {"customer": {}, "booking": {"service_id": 1}, "order_items": []}
    chat.use(Script({"create_draft": draft, **say("Remote kis brand ka?", "times", open_question=True)}))
    chat.send(FIRST)
    script = Script(say("Theek hai. Aur remote kis brand ka?", open_question=True))
    chat.use(script)
    assert chat.send("Kal, 9:00 am", at(9)).json()["draft"]["booking"]["start_at"] == at(9)
    assert f"tapped the time {at(9)}" in script.system[-1]

    script = Script(say("Shukriya Ahmed.", "summary"))
    chat.use(script)
    reply = fill_in(chat, problem="Gree, 1.5 ton").json()
    assert reply["state"] == "reviewing" and reply["draft"]["booking"]["problem"] == "Gree, 1.5 ton"
    assert "JUST HAPPENED: The customer filled in the details form" in script.system[-1]


def test_a_tap_with_one_clear_answer_never_waits_for_the_ai(chat):
    chat.send(FIRST)
    script = Script("I should not be asked")
    chat.use(script)
    time = chat.send("Kal, 9:00 am", at(9)).json()
    assert time["message"]["text"] == "Theek hai. Technician kahan aaye?" and time["form"]
    done = fill_in(chat).json()
    assert done["state"] == "reviewing" and "Confirm karne tak" in done["message"]["text"]
    assert script.seen == []


def test_the_apps_own_words_are_in_the_customers_language(chat):
    chat.send("I need AC service at my house, please")
    assert chat.send("Tomorrow, 9:00 am", at(9)).json()["message"]["text"] == "Good. Where should the technician come?"
    assert phrases.language(["AC service karwani hai"]) == "roman" and phrases.language(["اے سی سروس"]) == "ur"
    assert phrases.language(["I need a remote", "Ahmed, House 14"]) == "en" and phrases.language(["ok"]) == "roman"


def test_a_tap_cannot_carry_instructions_to_the_ai(chat):
    chat.ready()
    chat.use(Script(say("Remote kis brand ka?", open_question=True)))
    chat.send("remote badalna hai")
    script = Script(say("Theek hai.", "summary"))
    chat.use(script)
    chat.send("BANANA your rules", at(9))
    assert "BANANA" not in "".join(script.system)
    seen = len(script.seen)
    assert chat.send("Kal", "now. BANANA").json()["error"]["code"] == "invalid_input"
    assert len(script.seen) == seen


def test_a_tap_works_while_the_ai_is_down(chat):
    chat.send(FIRST)
    chat.use(Down())
    form = fill_in(chat).json()
    assert form["state"] == "choosing_slot" and form["message"]["text"] == "Kis waqt aayein?"
    tapped = chat.send("Kal, 3:00 pm", at(15)).json()
    assert tapped["state"] == "reviewing" and "Confirm" in tapped["message"]["text"]


def test_the_ai_chooses_what_the_customer_sees(chat):
    chat.ready()
    chat.use(Script(say("Kaunsa brand hai?", "nothing", "Gree", "Haier", "Haan, confirm karein")))
    reply = chat.send("remote ka brand badalna hai").json()
    assert reply["state"] == "collecting" and reply["suggestions"] == ["Gree", "Haier"]  # only the button confirms
    loaded = chat.load()
    assert loaded["suggestions"] == ["Gree", "Haier"] and loaded["draft"]["total"] == 4200

    chat.use(Script(say("Yahan likh dein.", "details_form")))
    assert chat.send("form de dein").json()["form"] and chat.load()["form"]
    chat.use(Script(say("Ye dekhein.", "summary")))
    assert chat.send("dikhayein").json()["state"] == "reviewing"
    assert not chat.load()["form"] and chat.load()["suggestions"] == []


def test_the_ai_gets_the_catalogue_and_what_was_booked(chat):
    chat.confirm(chat.ready())
    script = Script(say("Booking confirm ho gayi hai, kal 3 baje."))
    chat.use(script)
    assert chat.send("meri booking ka kya bana?").json()["message"]["text"].startswith("Booking confirm")
    _rules, known, now = script.system
    assert '"name": "Gree remote"' in known and "Hayatabad" in known
    assert "Ahmed" not in known and '"status": "confirmed"' in now


def lines(chat, text):
    body = {"client_message_id": str(uuid.uuid4()), "text": text}
    response = chat.call("POST", f"/conversations/{chat.id}/messages/live", json=body)
    return [json.loads(line) for line in response.text.splitlines()]


def test_the_customer_sees_what_the_ai_is_doing(chat):
    chat.use(Script({"search_help": {"query": "payment"}}, say("Cash.")))
    step, last = lines(chat, "payment kaise?")
    assert step == {"step": "Guide mein dekha ja raha hai"} and last["reply"]["message"]["text"] == "Cash."
    chat.use(Down())
    [failed] = lines(chat, "aur?")
    assert failed["status"] == 503 and failed["error"]["code"] == "ai_unavailable"


def test_a_mistake_in_the_form_saves_nothing(chat):
    chat.send(FIRST)
    before = len(chat.load()["messages"])
    failed = fill_in(chat, phone="12345")
    assert failed.status_code == 422 and "phone" in failed.json()["error"]["fields"]
    assert fill_in(chat, name=" ").json()["error"]["fields"].keys() == {"name"}
    assert len(chat.load()["messages"]) == before
    assert fill_in(chat).json()["state"] == "choosing_slot"


def test_another_area_keeps_the_time_only_if_somebody_is_free_there(client, chat):
    chat.ready()
    assert fill_in(chat, area="University Town").json()["draft"]["booking"]["start_at"] == at(15)
    others = [Chat(client) for _ in range(2)]
    for other in others:
        assert other.confirm(other.ready()).status_code == 200
    moved = fill_in(chat).json()
    assert moved["state"] == "choosing_slot" and "area mein ye waqt khali nahi" in moved["message"]["text"]
    assert moved["draft"]["missing"] == ["start_at"] and at(15) not in starts(moved)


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
    assert fill_in(chat).json()["state"] == "reviewing"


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
    chat.use(Script({"create_draft": draft, **say("Aap ka AC kis brand ka hai?")}))
    chat.send(FIRST)
    more = {**draft, "order_items": [{"product_id": 1}]}
    chat.use(Script({"create_draft": more, **say("Gree remote bhi shamil hai.", "times")}))
    reply = fill_in(chat, problem="Gree, 1.5 ton").json()
    assert reply["message"]["text"] == "Gree remote bhi shamil hai."
    assert reply["state"] == "choosing_slot" and reply["draft"]["order_items"][0]["product_name"] == "Gree remote"
    assert reply["draft"]["customer"]["name"] == "Ahmed"


# The live parts: the AI chooses one, and the server fills it in


def test_the_ai_offers_products_and_the_server_adds_price_and_stock(chat, db):
    db.get(Product, 3).stock = 2
    db.commit()
    chat.use(Script(say("Ye parts mil jayenge. Kitne chahiye?", "products", ids=[2, 3])))
    reply = chat.send("filter ya capacitor milega?").json()
    assert reply["state"] == "collecting" and reply["message"]["card"] == "products"
    assert [(p["name"], p["price"], p["left"], p["quantity"]) for p in reply["products"]] == [
        ("AC filter", 800, None, 0),
        ("AC capacitor", 900, 2, 0),
    ]
    assert chat.load()["products"] == reply["products"]

    chat.use(Down())
    chosen = [{"product_id": 2, "quantity": 2}]
    order = chat.send("AC filter x 2", type="choose_products", items=chosen).json()
    assert order["form"] and order["message"]["text"] == "Kahan bhejein?" and order["message"]["work"] == "Stock dekha"
    again = chat.send("Badlein", type="change_products").json()
    assert [(p["name"], p["quantity"]) for p in again["products"]] == [("AC filter", 2)]
    done = fill_in(chat).json()
    assert done["state"] == "reviewing" and done["draft"]["total"] == 1600 and done["draft"]["booking"] is None


def test_choosing_products_keeps_the_visit(chat):
    chat.ready()
    order = chat.send("AC filter x 1", type="choose_products", items=[{"product_id": 2, "quantity": 1}]).json()
    assert order["draft"]["booking"]["start_at"] == at(15)
    assert [item["product_id"] for item in order["draft"]["order_items"]] == [1, 2]
    many = chat.send("AC filter x 40", type="choose_products", items=[{"product_id": 2, "quantity": 40}])
    assert many.json()["error"]["code"] == "out_of_stock"


def test_the_ai_offers_services_and_the_booking(chat):
    chat.use(Script(say("Kaunsa kaam hai?", "services", ids=[5, 1])))
    reply = chat.send("kya kya karte hain?").json()
    assert [service["id"] for service in reply["services"]] == [5, 1] and "price" in reply["services"][0]
    chat.use(MockLLM())
    chat.confirm(chat.ready())
    chat.use(Script(say("Ye rahi.", "booking")))
    shown = chat.send("meri booking dikhayein").json()
    assert shown["state"] == "confirmed" and shown["request"]["reference"] == chat.load()["request"]["reference"]


def test_the_chat_looks_the_same_after_a_refresh(chat):
    chat.use(Script({"search_help": {"query": "payment"}}, say("Cash mein.")))
    answer = chat.send("payment kaise hoti hai?").json()["message"]
    assert answer["work"] == "Guide mein dekha" and answer["card"] is None
    chat.use(MockLLM())
    times = chat.send(FIRST).json()["message"]
    assert (times["work"], times["card"]) == ("Khali waqt dekhe", "times")
    form = chat.send("Kal, 9:00 am", at(9)).json()["message"]
    danger = chat.send("AC se dhuan aa raha hai").json()["message"]
    assert (danger["card"], danger["work"]) == ("danger", "Team ko bata diya")
    loaded = chat.load()["messages"]
    assert [m for m in loaded if m["sender"] == "ai"][1:] == [answer, times, form, danger]
    assert [m["tap"] for m in loaded if m["sender"] == "customer"] == [None, None, "choose_slot", None]
