"""Finding, moving and cancelling a confirmed request from the chat."""

import pytest

from app.db.models import Booking, Product, Request
from app.services import changes, requests
from tests.helpers import at
from tests.test_agent import Script, say
from tests.test_chat import Chat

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


def test_another_chat_needs_the_number_and_the_phone(client, booked):
    reference, other = booked.request["reference"], Chat(client)

    def result(said, **args):
        script = Script({"find_requests": args}, say("Dekhte hain."))
        other.use(script)
        other.send(said)
        return script.seen[1]["result"]

    assert result("meri booking?") == {"ok": True, "data": []}
    assert result("Booking", reference=reference)["error"]["code"] == "not_found"
    wrong = result("0311 1111111", reference=reference, phone="0311 1111111")
    assert reference not in wrong["error"]["message"] and wrong["error"]["code"] == "not_found"
    assert result("booking", reference=reference, phone=PHONE)["error"]["code"] == "invalid_input"  # nobody wrote it
    found = result(f"{reference}, {PHONE}", reference=reference, phone=PHONE)
    assert found["data"][0]["summary"] == "AC service, Gree remote"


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
