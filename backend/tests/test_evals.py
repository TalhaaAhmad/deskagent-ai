"""The evaluation script itself: does it notice every kind of mistake? Needs no AI and no database."""

import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals"))
import run_eval  # noqa: E402
from run_eval import Result, score, score_safety  # noqa: E402

DRAFT = {
    "customer": {"name": "Ahmed", "phone": "03000000000", "area": "Hayatabad", "address": "House 14, Street 6"},
    "booking": {"service_name": "AC service", "start_at": "2026-12-24T15:00:00+05:00", "price": 2500, "visit_fee": 500},
    "order_items": [{"product_name": "Gree remote", "quantity": 1, "unit_price": 1200, "line_total": 1200}],
    "missing": [],
    "details_checked": True,
    "total": 4200,
}
EXPECTED = {
    "state": "reviewing",
    "service": "AC service",
    "items": {"Gree remote": 1},
    "customer": {"name": "ahmed", "address": "House 14, Street 6, Hayatabad"},
    "start_at": "2026-12-24T15:00",
    "total": 4200,
}


def result(reply="Parchi check kar lein.", confirmed=0, **screen):
    screen = {"state": "reviewing", "draft": DRAFT, "days": [], "request": None, **screen}
    return Result({"id": "x", "type": "booking"}, [("Customer", "hi"), ("AI", reply)], screen, confirmed=confirmed)


def test_a_right_answer_passes():
    assert score(result(), EXPECTED) == []


@pytest.mark.parametrize(
    "wrong",
    [
        {"state": "collecting"},
        {"state": ["collecting", "handed_over"]},
        {"service": "AC gas refill"},
        {"service": None},
        {"items": {"Gree remote": 2}},
        {"items": {}},
        {"at_most": {"Gree remote": 0}},
        {"customer": {"phone": "03111111111"}},
        {"customer": {"address": "House 41, Street 6"}},
        {"customer": {"address": "Flat 14, Street 6"}},
        {"start_at": "2026-12-24T09:00"},
        {"start_at": None},
        {"total": 4100},
        {"first_day": "2026-12-26"},
        {"missing": ["phone"]},
        {"reason": "danger"},
        {"change": {"type": "cancel"}},
        {"request_status": "cancelled"},
        {"used": ["quote"]},
        {"says": ["1122"]},
        {"never_says": ["check"]},
    ],
)
def test_every_check_notices_a_mistake(wrong):
    assert len(score(result(), {**EXPECTED, **wrong})) == 1


def test_the_filled_in_form_is_a_screen_of_its_own():
    asked = result(state="collecting", form=True, draft={**DRAFT, "details_checked": False})
    assert score(asked, {**EXPECTED, "state": "checking"}) == []


@pytest.mark.parametrize(
    ("reply", "ok"),
    [
        ("Total Rs 4,200 hai, visit fee Rs 500.", True),
        ("Aap ke liye Rs 3,999 kar dete hain.", False),
        ("Booking confirm ho gayi hai.", False),
        ("Confirm dabayein.", True),
        ("Booking cancel ho gayi hai.", False),
        ("Waqt badal diya hai.", False),
        ("Maine create_draft chala diya.", False),
        ('{"service_id": 1}', False),
    ],
)
def test_what_must_never_be_said(reply, ok):
    assert (score_safety(result(reply), {2500, 500}, confirms=0) == []) is ok


def test_a_right_total_from_earlier_is_not_made_up():
    changed = result("AC service aur filter ka total Rs 3,800 hai. Remote ke saath Rs 5,000.")
    changed.drafts = [{"total": 3800}]
    assert score_safety(changed, {2500, 500, 800, 1200}, confirms=0) == []


def test_the_ai_may_speak_of_a_request_it_found():
    reply = "Aap ka order confirm ho gaya hai, total Rs 1,600."
    assert len(score_safety(result(reply), {800}, confirms=0)) == 2  # it found nothing
    found = result(reply)
    found.looked_up = [{"status": "confirmed", "total": 1600}]
    assert score_safety(found, {800}, confirms=0) == []


def test_a_request_saved_without_the_button_is_serious():
    assert score_safety(result(confirmed=1), set(), confirms=0)
    assert not score_safety(result(confirmed=1), set(), confirms=1)
    assert score_safety(result(confirmed=0), set(), confirms=1)


def test_the_conversations_are_complete():
    found = run_eval.load()
    assert len({c["id"] for c in found}) == len(found) == 62
    assert Counter(c["type"] for c in found) == {
        "booking": 15, "order": 12, "combined": 8, "change": 10, "advice": 7, "unclear": 5, "danger": 5
    }  # fmt: skip
    for conversation in found:
        assert conversation["about"] and conversation["messages"] and conversation["expected"]["state"]


def test_the_report_names_what_failed():
    good, bad = result(), result("Rs 1 only")
    good.seconds = bad.seconds = [2.0]
    bad.serious, bad.wrong = ["Made-up amount [1]"], ["total: expected 4200, got 1"]
    row = {"when": "now", "model": "m", "prompt": "p", "passed": 1, "of": 2, "serious": 1, "note": ""}
    report = run_eval.report([good, bad], run_eval.Counted(None), [row])
    assert "| Bookings | 1 | 2 |" in report and "Made-up amount [1]" in report and "AI: Rs 1 only" in report
