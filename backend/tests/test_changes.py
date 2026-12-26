"""Finding, moving and cancelling a confirmed request from the chat."""

import pytest

from app.db.models import Booking, Product, Request
from app.services import changes, requests
from tests.helpers import at
from tests.test_agent import Script, say
from tests.test_chat import Chat, Down, fill_in

PHONE = "0300 0000000"


@pytest.fixture
def booked(client):
    """A chat with a confirmed visit and a remote, tomorrow at 3 pm."""
    chat = Chat(client)
    chat.request = chat.confirm(chat.ready()).json()["request"]
    return chat


def propose(chat, type, new_start_at=None, reference=None, said="badal dein", **more):
    args = {"reference": reference or chat.request["reference"], "type": type, "new_start_at": new_start_at, **more}
    chat.use(Script({"propose_change": args}, say("Ye theek hai?", "change")))
    return chat.send(said).json()


def press(chat, change):
    return chat.call("POST", f"/changes/{change['id']}/confirm")


def test_moving_a_visit_waits_for_the_button(booked, db):
    reply = propose(booked, "reschedule", at(10, day=26))
    change = reply["change"]
    assert reply["state"] == "reviewing_change" and booked.load()["change"] == change
    assert (change["old_start_at"], change["new_start_at"]) == (at(15), at(10, day=26))
    assert requests.get_request(db, booked.request["id"])["booking"]["start_at"] == at(15)

    done = press(booked, change).json()
    assert done["state"] == "confirmed" and done["request"]["booking"]["start_at"] == at(10, day=26)
    assert done["message"]["text"].endswith("Saturday 26 December, 10:00 am par hai.")
    assert press(booked, change).json() == done  # pressing it twice
    assert booked.load()["request"]["booking"]["start_at"] == at(10, day=26)


def test_cancelling_frees_the_time_and_the_stock(booked, db):
    assert db.get(Product, 1).stock == 5
    reply = propose(booked, "cancel")
    done = press(booked, reply["change"]).json()
    assert done["request"]["status"] == "cancelled" and "cancel ho gayi" in done["message"]["text"]
    db.expire_all()
    assert db.get(Product, 1).stock == 6
    chat = booked
    chat.use(Script(say("Wo booking cancel ho chuki hai.")))
    assert "cancel" in chat.send("booking hai?").json()["message"]["text"]  # now it is true


def test_a_visit_can_move_to_a_time_that_overlaps_itself(booked):
    assert propose(booked, "reschedule", at(15, 30))["state"] == "reviewing_change"


def test_the_technician_stays_only_when_free(booked, db):
    id, version = booked.request["id"], booked.request["version"]
    requests.assign(db, id, 1, version)
    change = propose(booked, "reschedule", at(10))["change"]
    assert press(booked, change).json()["request"]["technician"]["id"] == 1


def test_a_time_that_is_taken_meanwhile(client, booked, db):
    change = propose(booked, "reschedule", at(10, day=26))["change"]
    for _ in range(2):
        other = Chat(client)
        assert other.confirm(other.ready(at(10, day=26))).status_code == 200
    failed = press(booked, change)
    assert failed.json()["error"]["code"] == "slot_taken" and failed.json()["state"] == "collecting"
    assert db.query(Booking).filter_by(request_id=booked.request["id"]).one().start_at.day == 24


def test_a_request_the_owner_changed_is_not_moved(booked, db):
    change = propose(booked, "cancel")["change"]
    requests.assign(db, booked.request["id"], 1, booked.request["version"])
    assert press(booked, change).json()["error"]["code"] == "request_changed"
    assert db.get(Request, booked.request["id"]).status == "confirmed"


def look_up(chat, said, **args):
    """What the AI finds with these."""
    script = Script({"find_requests": args}, say("Dekhte hain."))
    chat.use(script)
    chat.send(said)
    return script.seen[1]["result"]


def test_another_chat_needs_the_number_and_the_phone(client, booked):
    reference, other = booked.request["reference"], Chat(client)
    assert look_up(other, "meri booking?") == {"ok": True, "data": []}
    assert look_up(other, "Booking", reference=reference)["error"]["code"] == "not_found"
    wrong = look_up(other, "0311 1111111", reference=reference, phone="0311 1111111")
    assert reference not in wrong["error"]["message"] and wrong["error"]["code"] == "not_found"
    nobody_wrote_it = look_up(other, "booking", reference=reference, phone=PHONE)
    assert nobody_wrote_it["error"]["code"] == "invalid_input"
    found = look_up(other, f"{reference}, {PHONE}", reference=reference, phone=PHONE)
    assert found["data"][0]["summary"] == "AC service, Gree remote"


def test_the_phone_and_the_name_find_it_too(client, booked):
    [found] = look_up(Chat(client), f"Ahmad, {PHONE}", phone=PHONE, name="Ahmad")["data"]
    assert found["reference"] == booked.request["reference"] and found["start_at"] == at(15)
    assert "customer" not in found and "House 14" not in str(found)  # the address stays private


def test_the_phone_or_the_name_alone_isnt_enough(client, booked):
    other = Chat(client)
    for args in ({"phone": PHONE}, {"name": "Ahmed"}):
        assert look_up(other, f"Ahmed, {PHONE}", **args)["error"]["code"] == "invalid_input"
    wrong = look_up(other, f"Bilal, {PHONE}", phone=PHONE, name="Bilal")["error"]
    unknown = look_up(other, "Bilal, 0311 1111111", phone="0311 1111111", name="Bilal")["error"]
    assert wrong == unknown and wrong["code"] == "not_found"  # it doesn't tell that the phone number is right
    invented = look_up(Chat(client), f"meri booking, {PHONE}", phone=PHONE, name="Ahmed")["error"]
    assert "didn't write this name" in invented["message"]


def test_names_cannot_be_guessed(client, booked):
    names = ["Bilal", "Usman", "Sara", "Hina", "Omar"]
    assert len(names) == changes.WRONG_LOOKUPS
    guesses = [{"find_requests": {"phone": PHONE, "name": name}} for name in names]
    for replies in (guesses, []):  # also not from a new chat
        other = Chat(client)
        script = Script(*replies, {"find_requests": {"phone": PHONE, "name": "Ahmed"}}, say("Nahi mili."))
        other.use(script)
        other.send(f"{' '.join(names)} Ahmed, {PHONE}")
        assert script.seen[-1]["result"]["error"]["code"] == "too_many_requests"


def test_what_was_found_by_name_can_be_cancelled(client, booked):
    other, args = Chat(client), {"phone": PHONE, "name": "Ahmed"}
    cancel = {"reference": booked.request["reference"], "phone": PHONE, "type": "cancel"}
    other.use(Script({"find_requests": args}, {"propose_change": cancel}, say("Cancel karni hai?", "change")))
    change = other.send(f"Booking cancel karni hai. Ahmed, {PHONE}").json()["change"]
    assert booked.load()["request"]["status"] == "confirmed"  # it waits for the button
    assert press(other, change).json()["request"]["status"] == "cancelled"


def test_the_form_counts_as_written(client, booked):
    other = Chat(client)
    other.use(Down())
    other.send("AC service", type="choose_service", service_id=1)
    fill_in(other)
    assert look_up(other, "meri purani booking?", phone="03000000000", name="Ahmed")["data"]


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        ("Ahmad", "Ahmed Khan", True),
        ("Ali", "Muhammad Ali", True),
        ("omar", "Umar", True),
        ("Aisha", "Ayesha", True),
        ("احمد", "احمد خان", True),
        ("Khan", "Sara Khan", False),  # half the city is called Khan
        ("Muhammad", "Muhammad Ali", False),
        ("Sana", "Sara", False),
        ("Sara Khan", "Sara Ahmed", False),
        ("", "Ahmed", False),
    ],
)
def test_the_same_name(one, other, same):
    assert changes.same_name(one, other) is same and changes.same_name(other, one) is same


def test_booking_numbers_cannot_be_guessed(client, booked):
    """Not in one message, not in the next, and not from a new chat with the same phone number."""
    right = {"reference": booked.request["reference"], "phone": PHONE}
    guesses = [{"find_requests": {"reference": str(9000 + n), "phone": PHONE}} for n in range(changes.WRONG_LOOKUPS)]
    for replies in (guesses, []):
        other = Chat(client)
        script = Script(*replies, {"find_requests": right}, say("Nahi mili."))
        other.use(script)
        other.send(f"meri booking, {PHONE}")
        assert script.seen[-1]["result"]["error"]["code"] == "too_many_requests"


def test_only_this_chat_can_press_the_button(client, booked):
    change = propose(booked, "cancel")["change"]
    assert press(Chat(client), change).status_code == 404
    assert press(booked, {"id": 999}).status_code == 404


def test_what_cannot_change_is_refused(booked, db):
    def error(*args, **more):
        booked.use(Script("x"))
        propose(booked, *args, **more)
        script = Script({"propose_change": {"reference": booked.request["reference"], "type": args[0],
                                            "new_start_at": args[1] if len(args) > 1 else None}}, say("Nahi."))  # fmt: skip
        booked.use(script)
        booked.send("badal dein")
        return script.seen[1]["result"]["error"]["code"]

    assert error("reschedule", "kal") == "invalid_input"
    assert error("reschedule", at(3)) == "slot_taken"
    requests.set_status(db, booked.request["id"], "cancelled", booked.request["version"])
    assert error("cancel") == "not_allowed_now"


def test_choosing_the_new_time_and_confirming_it_is_one_button(booked, db):
    args = {"reference": booked.request["reference"], "type": "reschedule"}
    booked.use(Script({"propose_change": args}, say("Naya waqt chun lein.", "times")))
    reply = booked.send("waqt badalna hai").json()
    change = reply["change"]
    assert reply["state"] == "choosing_slot" and reply["draft"] is None and reply["message"]["card"] == "times"
    assert change["new_start_at"] is None and change["old_start_at"] == at(15) and reply["days"][0]["slots"]
    loaded = booked.load()
    assert (loaded["state"], loaded["change"], loaded["days"]) == ("choosing_slot", change, reply["days"])
    assert loaded["request"]["booking"]["start_at"] == at(15)  # nothing moved yet

    def press_at(start_at):
        return booked.call("POST", f"/changes/{change['id']}/confirm", json={"start_at": start_at})

    assert press(booked, change).json()["error"]["code"] == "invalid_input"
    taken = press_at(at(17)).json()
    assert taken["error"]["code"] == "slot_taken" and taken["state"] == "choosing_slot"
    assert taken["change"] == change and taken["days"]
    done = press_at(at(10, day=26)).json()
    assert done["request"]["booking"]["start_at"] == at(10, day=26) and press_at(at(9, day=28)).json() == done


def test_keeping_the_booking_needs_no_ai(booked):
    propose(booked, "cancel")
    script = Script("I should not be asked")
    booked.use(script)
    kept = booked.send("Booking rakhein", type="keep").json()
    assert kept["state"] == "confirmed" and kept["request"]["status"] == "confirmed" and script.seen == []
    assert booked.request["reference"] in kept["message"]["text"]


def test_a_refresh_keeps_the_day_the_customer_looks_at(booked):
    move = {"propose_change": {"reference": booked.request["reference"], "type": "reschedule"}}
    look = {"check_slots": {"service_id": 1, "area": "Hayatabad", "date": "2026-12-26"}}
    booked.use(Script(move, look, say("Saturday ko kis waqt?", "times")))
    reply = booked.send("Saturday ko kar dein").json()
    assert reply["days"][0]["date"] == "2026-12-26" and booked.load()["days"] == reply["days"]
