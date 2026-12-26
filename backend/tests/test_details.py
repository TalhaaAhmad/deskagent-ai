"""The customer's details: their spelling, and the look the customer takes at them before the summary."""

import pytest

from app.agent import checks, phrases
from app.services import requests
from app.services.addresses import tidy
from tests.conftest import TODAY
from tests.helpers import at, draft_for, new_chat
from tests.test_agent import Script, say
from tests.test_chat import DETAILS, FIRST, Chat, Down, fill_in


@pytest.fixture
def chat(client):
    return Chat(client)


def all_known(chat):
    """The customer typed everything, and then tapped a time."""
    chat.send(FIRST)
    chat.send(DETAILS)
    return chat.send("Kal, 3:00 pm", at(15)).json()


# Spelling


@pytest.mark.parametrize(
    ("typed", "right"),
    [
        ("hose numbar 14, strat 6, Hayatabad fase 3", "House number 14, Street 6, Hayatabad Phase 3"),
        ("house nember 14 stret 6", "House number 14 Street 6"),
        ("huse nambar 5, start 2, blok B", "House number 5, Street 2, Block B"),
        ("flet 5, flor 2, oposite bank, neer masjid", "Flat 5, Floor 2, opposite bank, near masjid"),
        ("polt 7, secter F-5, Charsadda raod", "Plot 7, Sector F-5, Charsadda Road"),
        ("appartment 3", "Apartment 3"),
    ],
)
def test_misspelled_address_words_are_corrected(typed, right):
    assert tidy(typed) == right and tidy(right) == right


@pytest.mark.parametrize(
    "address",
    [
        "House 14, Street 6, Hayatabad Phase 3",
        "Faiz Street 3, Hostel 4, Store 6, Noor Plaza",
        "Horse Market, Black Hall, Stadium, Hussain Chowk",
        "gali 4, makan no 5, H.No 14, St 6",
        "مکان نمبر 14، گلی 6",
    ],
)
def test_names_and_other_words_stay(address):
    assert tidy(address) == address


def test_the_form_and_the_ai_save_the_same_spelling(chat, db):
    chat.send(FIRST)
    assert fill_in(chat, address="hose numbar 14, strat 6").json()["draft"]["customer"]["address"] == "House number 14, Street 6"
    draft = draft_for(at(15), address="hose numbar 14, strat 6")
    assert requests.save_draft(db, new_chat(db)["id"], draft)["customer"]["address"] == "House number 14, Street 6"


def test_a_misspelled_house_number_is_no_quantity():
    draft = {"customer": {}, "order_items": [{"product_id": 1, "quantity": 5}]}
    assert checks.draft_problems(draft, None, ["Gree remote, hose numbar 5 strat 5"], TODAY)
    assert not checks.draft_problems(draft, None, ["5 Gree remote, hose numbar 14"], TODAY)


# Checking


def test_what_was_typed_comes_back_in_the_form(chat):
    known = all_known(chat)
    assert known["state"] == "collecting" and known["form"] and known["message"]["card"] == "details"
    assert known["message"]["text"] == phrases.SAY["roman"]["details"]
    assert known["draft"]["missing"] == [] and not known["draft"]["details_checked"]
    assert known["draft"]["customer"]["name"] == "Ahmed" and known["draft"]["customer"]["phone"] == "03000000000"
    assert chat.load()["form"]  # also after a refresh

    ready = chat.check(known["draft"])
    assert ready["state"] == "reviewing" and ready["draft"]["details_checked"]


def test_who_fills_in_the_form_checks_nothing_twice(chat):
    chat.send(FIRST)
    chat.send("Kal, 3:00 pm", at(15))
    assert fill_in(chat).json()["state"] == "reviewing"


@pytest.mark.parametrize("answer", ["Haan", "Ji sab sahi hai", "yes, that's right", "جی سب صحیح ہے"])
def test_a_clear_yes_under_the_form_is_enough(chat, answer):
    all_known(chat)
    chat.use(Down())  # it needs no AI
    ready = chat.send(answer).json()
    assert ready["state"] == "reviewing" and ready["draft"]["details_checked"]
    assert chat.load()["request"] is None  # nothing is booked by it


def test_a_yes_to_another_question_isnt_a_check(chat):
    all_known(chat)
    chat.use(Script(say("Filter bhi chahiye?", "details_form", open_question=True), say("Theek hai.", "summary")))
    chat.send("aur kya lagega?")
    asked = chat.send("Haan").json()
    assert asked["form"] and not asked["draft"]["details_checked"]


def test_the_ai_cant_skip_the_check(chat):
    all_known(chat)
    chat.use(Script(say("Ek nazar dekh lein.", "summary")))
    shown = chat.send("kitne paise honge?").json()
    assert shown["state"] == "collecting" and shown["form"] and shown["message"]["card"] == "details"


def test_new_details_are_checked_again(chat):
    chat.ready()
    assert chat.send("Kal, 9:00 am", at(9)).json()["state"] == "reviewing"  # another time isn't another address
    customer = {"address": "hose numbar 20, strat 6"}
    draft = {"customer": customer, "booking": {"service_id": 1, "start_at": at(9)}, "order_items": []}
    chat.use(Script({"create_draft": draft, **say("Dekh lein.", "summary")}))
    moved = chat.send("pata badal dein, hose numbar 20 strat 6").json()
    assert moved["form"] and moved["draft"]["customer"]["address"] == "House number 20, Street 6"


def test_the_next_request_in_the_chat_uses_what_was_checked(chat):
    chat.confirm(chat.ready())
    chat.use(Script({"create_draft": {"order_items": [{"product_id": 2}]}, **say("Dekh lein.", "summary")}))
    again = chat.send("ek AC filter bhi bhej dein").json()
    assert again["state"] == "reviewing" and again["draft"]["customer"]["name"] == "Ahmed"
