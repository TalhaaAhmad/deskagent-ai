"""The customer's details: their spelling."""

import pytest

from app.agent import checks
from app.services import requests
from app.services.addresses import tidy
from tests.conftest import TODAY
from tests.helpers import at, draft_for, new_chat
from tests.test_chat import FIRST, Chat, fill_in


@pytest.fixture
def chat(client):
    return Chat(client)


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
