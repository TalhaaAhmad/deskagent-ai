from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Customer, Product, Request, Service
from app.errors import ApiError
from app.services import requests, slots
from tests.helpers import at, confirm, draft_for, new_chat, save


def code(call, *args, **kwargs):
    """The code of the ApiError this raises, or "ok"."""
    try:
        call(*args, **kwargs)
    except ApiError as problem:
        return problem.code
    return "ok"


# Drafts


def test_the_server_works_out_the_total(db):
    draft = save(db, at(15), items={1: 1})
    assert draft["total"] == 2500 + 500 + 1200
    assert draft["missing"] == []
    assert draft["customer"]["phone"] == "03000000000"
    assert draft["customer"]["area"] == "Hayatabad"
    assert draft["booking"]["end_at"] == at(16, 30)


def test_missing_details_are_listed(db):
    assert save(db, name=None, address="")["missing"] == ["name", "address", "start_at"]
    assert save(db, service_id=None, items={2: 2}, phone=None)["missing"] == ["phone"]


def test_a_second_save_changes_the_same_draft(db):
    chat = new_chat(db)["id"]
    first = requests.save_draft(db, chat, draft_for(items={1: 1}))
    again = requests.save_draft(db, chat, draft_for(items={1: 1}))
    changed = requests.save_draft(db, chat, draft_for(at(15), items={1: 2}, name=None))
    assert first["id"] == again["id"] == changed["id"]
    assert (first["version"], again["version"], changed["version"]) == (1, 1, 2)
    assert changed["customer"]["name"] == "Ahmed"  # an empty detail keeps the saved one
    assert changed["order_items"][0]["line_total"] == 2400


@pytest.mark.parametrize(
    "bad",
    [
        {"phone": "12345"},
        {"area": "Lahore"},
        {"service_id": 99},
        {"items": {99: 1}},
        {"items": {1: 0}},
        {"items": {1: -1}},
        {"service_id": None},
        {"start_at": "kal"},
        {"start_at": at(15, 10)},
    ],
)
def test_wrong_details_are_refused(db, bad):
    chat = new_chat(db)["id"]
    assert code(requests.save_draft, db, chat, draft_for(**bad)) == "invalid_input"
    assert requests.open_draft(db, chat) is None


def test_a_draft_needs_a_free_time_and_enough_stock(db):
    assert code(save, db, at(17)) == "slot_taken"  # would end after closing
    assert code(save, db, at(10, day=22)) == "slot_taken"  # yesterday
    assert code(save, db, items={1: 7}) == "out_of_stock"


@pytest.mark.parametrize("phone", ["0300-0000000", "+92 300 0000000", "00923000000000", "923000000000"])
def test_phone_numbers_can_be_written_in_different_ways(phone):
    assert requests.clean_phone(phone) == "03000000000"


# Confirming


def test_confirm_saves_the_request_and_takes_the_stock_once(db):
    draft = save(db, at(15), items={1: 2})
    first = requests.confirm(db, draft["id"], draft["version"])
    again = requests.confirm(db, draft["id"], draft["version"])
    assert first == again
    assert first["status"] == "confirmed" and first["type"] == "both"
    assert first["needs"] == ["technician", "packing"]
    assert first["total"] == draft["total"]
    assert db.scalar(select(Product.stock).where(Product.id == 1)) == 4


def test_an_old_or_unfinished_draft_is_not_confirmed(db):
    draft = save(db, at(15))
    assert code(requests.confirm, db, draft["id"], draft["version"] + 1) == "draft_changed"
    unfinished = save(db)
    assert code(requests.confirm, db, unfinished["id"], unfinished["version"]) == "draft_incomplete"


def test_a_new_price_is_shown_before_confirming(db):
    draft = save(db, at(15))
    db.get(Service, 1).price = 2700
    db.commit()
    assert code(requests.confirm, db, draft["id"], draft["version"]) == "price_changed"


def test_a_failed_confirmation_saves_nothing(db):
    draft = save(db, at(15), items={2: 1, 3: 2})
    db.get(Product, 3).stock = 1
    db.commit()
    assert code(requests.confirm, db, draft["id"], draft["version"]) == "out_of_stock"
    db.expire_all()
    assert db.get(Product, 2).stock == 14
    assert db.get(Request, draft["id"]).status == "draft"


def race(engine, drafts):
    """Confirm all of them at the same moment."""

    def go(draft):
        with Session(engine) as mine:
            return code(requests.confirm, mine, draft["id"], draft["version"])

    with ThreadPoolExecutor(len(drafts)) as pool:
        return sorted(pool.map(go, drafts))


@pytest.mark.xdist_group("race")
def test_the_last_slot_goes_to_one_customer(engine, db):
    confirm(db, at(15))  # leaves room for one more
    drafts = [save(db, at(15)) for _ in range(3)]
    assert race(engine, drafts) == ["ok", "slot_taken", "slot_taken"]


@pytest.mark.xdist_group("race")
def test_the_last_item_goes_to_one_customer(engine, db):
    db.get(Product, 1).stock = 1
    db.commit()
    drafts = [save(db, service_id=None, items={1: 1}) for _ in range(3)]
    assert race(engine, drafts) == ["ok", "out_of_stock", "out_of_stock"]
    db.expire_all()
    assert db.get(Product, 1).stock == 0


@pytest.mark.xdist_group("race")
def test_pressing_confirm_twice_at_once_makes_one_request(engine, db):
    draft = save(db, service_id=None, items={1: 1})
    assert race(engine, [draft, draft]) == ["ok", "ok"]
    db.expire_all()
    assert db.get(Product, 1).stock == 5


def test_a_second_request_in_the_same_chat_keeps_the_first(db):
    chat = new_chat(db)["id"]
    first = requests.save_draft(db, chat, draft_for(at(15)))
    requests.confirm(db, first["id"], first["version"])
    second = requests.save_draft(db, chat, {"customer": {"address": "Shop 2, Hayatabad"}, "order_items": [{"product_id": 1, "quantity": 1}]})
    assert second["id"] != first["id"]
    assert second["customer"]["name"] == "Ahmed" and second["missing"] == []
    assert requests.get_request(db, first["id"])["customer"]["address"].startswith("House 14")
    assert db.scalar(select(func.count()).select_from(Customer)) == 2


# The owner


def test_the_list_can_be_filtered_and_searched(db):
    both = confirm(db, at(15), items={1: 1})
    order = confirm(db, service_id=None, items={2: 2}, name="Nadia", phone="03111111111")
    save(db, at(9))  # a draft is never listed

    def ids(**filters):
        found = requests.list_requests(db, **filters)
        assert found["total"] == len(found["items"])
        assert found["counts"] == {"all": 2, "assign": 1, "pack": 1, "finish": 0, "done": 0}
        return [item["id"] for item in found["items"]]

    assert ids() == [order["id"], both["id"]]
    assert ids(step="assign") == [both["id"]]
    assert ids(step="pack") == [order["id"]]
    assert set(ids(step="you")) == {both["id"], order["id"]}  # everything that waits for the owner
    assert ids(search="nad") == ids(search="0311 1111") == ids(search=order["reference"]) == [order["id"]]
    assert ids(search="%") == ids(step="done") == []
    assert requests.list_requests(db)["items"][0]["summary"] == "AC filter x2"


def test_only_free_technicians_can_be_assigned(db):
    first, second = confirm(db, at(15)), confirm(db, at(15, 30))
    assert [t["name"] for t in slots.free_technicians(db, first["id"])] == ["Bilal", "Usman"]
    done = requests.assign(db, first["id"], 1, first["version"])
    assert done["technician"] == {"id": 1, "name": "Bilal"} and done["needs"] == []

    assert code(requests.assign, db, second["id"], 1, second["version"]) == "technician_busy"
    assert code(requests.assign, db, second["id"], 2, second["version"]) == "technician_busy"  # off that afternoon
    assert code(requests.assign, db, first["id"], 3, first["version"]) == "request_changed"
    assert requests.assign(db, first["id"], None, done["version"])["needs"] == ["technician"]


def test_an_order_or_a_draft_cannot_have_a_technician(db):
    order, draft = confirm(db, service_id=None, items={1: 1}), save(db, at(15))
    assert code(requests.assign, db, order["id"], 1, order["version"]) == "not_allowed_now"
    assert code(requests.assign, db, draft["id"], 1, draft["version"]) == "not_found"


def test_one_step_leads_to_the_next(db):
    request = confirm(db, at(15), items={1: 2})
    assert request["next_step"] == "assign"
    assert code(requests.set_status, db, request["id"], "completed", request["version"]) == "not_allowed_now"
    request = requests.assign(db, request["id"], 1, request["version"])
    assert request["next_step"] == "pack"
    request = requests.pack(db, request["id"], request["version"])
    assert request["next_step"] == "finish"
    assert code(requests.pack, db, request["id"], request["version"]) == "not_allowed_now"
    request = requests.set_status(db, request["id"], "completed", request["version"])
    assert request["next_step"] == "done" and request["technician"]["name"] == "Bilal"
    assert code(requests.set_status, db, request["id"], "cancelled", request["version"]) == "not_allowed_now"
    listed = requests.list_requests(db)
    assert listed["items"][0]["next_step"] == "done" and listed["counts"]["done"] == 1


def test_cancelling_frees_the_time_and_returns_the_stock(db):
    request = confirm(db, at(15), items={1: 2})
    request = requests.assign(db, request["id"], 1, request["version"])
    cancelled = requests.set_status(db, request["id"], "cancelled", request["version"])
    assert cancelled["technician"] is None and cancelled["needs"] == []
    db.expire_all()
    assert db.get(Product, 1).stock == 6
    confirm(db, at(15)), confirm(db, at(15))  # both free technicians can be booked again


def test_packed_items_are_not_returned_to_stock(db):
    request = confirm(db, service_id=None, items={1: 2})
    request = requests.pack(db, request["id"], request["version"])
    requests.set_status(db, request["id"], "cancelled", request["version"])
    db.expire_all()
    assert db.get(Product, 1).stock == 4


def test_a_visit_completed_early_still_fills_its_time(db):
    early = confirm(db, at(15))
    early = requests.assign(db, early["id"], 1, early["version"])
    requests.set_status(db, early["id"], "completed", early["version"])
    other = confirm(db, at(15))
    assert [t["name"] for t in slots.free_technicians(db, other["id"])] == ["Usman"]
    assert code(requests.assign, db, other["id"], 1, other["version"]) == "technician_busy"
    assert code(save, db, at(15)) == "slot_taken"  # Imran is off, and the other two are taken
