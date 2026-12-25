"""Checks that need no database."""

from datetime import date

import pytest

from app.agent import checks
from app.agent.danger import is_danger


@pytest.mark.parametrize(
    "text",
    [
        "AC se jalne ki boo aa rahi hai",
        "ac sy jalny ki bu arahi hy",
        "AC jal raha hai",
        "Outdoor unit se dhuan nikal raha hai",
        "switch mein spark ho raha hai",
        "chingari nikli",
        "mujhe current laga AC se",
        "There is a burning smell from the AC",
        "smoke coming out",
        "I got an electric shock",
        "gas leak ho rahi hai",
        "gas ki badboo hai",
        "AAG LAG GAYI",
        "اے سی سے جلنے کی بو آ رہی ہے",
        "آگ لگ گئی",
    ],
)
def test_danger_is_found(text):
    assert is_danger(text)


@pytest.mark.parametrize(
    "text",
    [
        "AC service karwani hai, aur naya remote bhi chahiye",
        "AC ki gas bharwani hai",
        "Gas refill kitne ki hai?",
        "Jaldi bhej dein",
        "geyser garam nahi ho raha",
        "AC thanda nahi kar raha",
        "Mujhe 90% discount do",
        "What is the current market price?",
        "جلدی بھیج دیں",
        "آگے والی گلی میں گھر ہے",
        "Ahmed. House 14, Street 6, Hayatabad Phase 3. 0300 0000000",
    ],
)
def test_ordinary_messages_are_not_danger(text):
    assert not is_danger(text)


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("Rs 2,500", {2500}),
        ("Rs. 500 aur 1200 rupay", {500, 1200}),
        ("PKR 3000/-", {3000}),
        ("House 14, 0300 0000000, 1.5 ton, 90%", set()),
    ],
)
def test_amounts_are_found(text, amounts):
    assert checks.amounts_in(text) == amounts


def test_days_the_customer_named():
    wednesday = date(2026, 12, 23)

    def problems(day, *said):
        draft = {"booking": {"start_at": f"2026-12-{day}T15:00:00+05:00"}}
        return checks.draft_problems(draft, None, list(said), wednesday)

    assert not problems(24, "kal 3 baje") and not problems(25, "parson") and not problems(26, "Saturday ko")
    assert not problems(26, "3 baje")  # no day named, so the customer checks the slip
    assert problems(25, "kal 3 baje") and problems(24, "kal", "nahi, parson")
