"""Compares what the AI wants to save or say with what the customer wrote and what the tools returned.

Every function returns problems as sentences the AI can read, or nothing when all is well.
"""

import re
from datetime import date, timedelta

from app import times
from app.services.addresses import tidy
from app.services.requests import clean_phone

NUMBER_WORDS = {
    2: "do two pair jora", 3: "teen tin three", 4: "char chaar four", 5: "panch paanch five",
    6: "chay chhe chhay che six", 7: "saat sat seven", 8: "aath ath eight", 9: "nau no nine", 10: "das dus ten",
}  # fmt: skip
WEEKDAYS = [
    "monday mon peer pir somwar", "tuesday tue mangal", "wednesday wed budh", "thursday thu jumerat jumeraat",
    "friday fri jumma juma jummah", "saturday sat", "sunday sun itwar itwaar",
]  # fmt: skip
# Numbers that are not quantities: 3 baje, 3:00, 1.5 ton, House 14, Phase 3
OTHER_NUMBERS = re.compile(
    r"\b\w+\s*(?:baj\w*|am\b|pm\b|ton\b|o'?clock)|\d+:\d+|\d+\.\d+"
    r"|\b(?:house|makan|ghar|flat|plot|shop|street|st|gali|road|phase|sector|block|floor|no|number)\W*\d+",
    re.IGNORECASE,
)
URDU_SCRIPT = re.compile(r"[\u0600-\u06ff]")


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _days_meant(text: str, today: date) -> set[date]:
    """The days a message could mean. "kal" and "parson" are in the future for a booking."""
    words, days = _words(text), set()
    for n, names in enumerate(({"aaj", "today"}, {"kal", "tomorrow"}, {"parson", "parso"})):
        if words & names:
            days.add(today + timedelta(days=n))
    for weekday, names in enumerate(WEEKDAYS):
        if words & set(names.split()):
            days.update(today + timedelta(days=n) for n in range(15) if (today + timedelta(days=n)).weekday() == weekday)
    return days


def wrote_name(name: str, everything: str) -> bool:
    """Every word of it. In Urdu script the AI writes the name in its own letters, so that can't be compared."""
    return bool(URDU_SCRIPT.search(everything)) or _words(name) <= _words(everything)


def draft_problems(draft: dict, saved: dict | None, said: list[str], today: date) -> list[str]:
    """Details in the draft that the customer never wrote. saved is the draft before this one."""
    everything = "\n".join(said)
    words, digits = _words(everything), [re.sub(r"\D", "", text) for text in said]
    customer = draft.get("customer") or {}
    before = (saved or {}).get("customer") or {}
    problems = []

    phone = customer.get("phone")
    if phone and clean_phone(phone) != before.get("phone"):
        if not any((clean_phone(phone) or phone)[-10:] in text for text in digits):
            problems.append("The customer didn't write this phone number.")

    name = customer.get("name")
    if name and name != before.get("name") and not wrote_name(name, everything):
        problems.append("The customer didn't write this name.")

    address = customer.get("address")
    if address and address != before.get("address"):
        if not set(re.findall(r"\d+", address)) <= set(re.findall(r"\d+", everything)):
            problems.append("The address has a number that the customer didn't write.")

    quantities = {item["product_id"]: item["quantity"] for item in (saved or {}).get("order_items", [])}
    counted = _words(OTHER_NUMBERS.sub(" ", tidy(everything)))
    for item in draft.get("order_items") or []:
        quantity = item["quantity"]
        if quantity > 1 and quantity != quantities.get(item["product_id"]):
            if not counted & {str(quantity), *NUMBER_WORDS.get(quantity, "").split()}:
                problems.append(f"The customer didn't ask for {quantity}. Use 1, or ask how many.")

    start = (draft.get("booking") or {}).get("start_at")
    if start and start != ((saved or {}).get("booking") or {}).get("start_at"):
        meant = next((days for text in reversed(said) if (days := _days_meant(text, today))), None)
        try:
            if meant and times.from_api(start).date() not in meant:
                problems.append("The date doesn't match the day the customer named.")
        except ValueError:
            pass  # save_draft explains a wrong time better
    return problems


# Checking the reply

MONEY = re.compile(
    r"(?:\brs\.?|\bpkr|\brupees?|₨|روپے)\s*(\d[\d,]*)|(\d[\d,]*)\s*(?:/-|rs\b|pkr\b|rupees?\b|rup\w+\b|روپے)",
    re.IGNORECASE,
)
HAPPENED = r"(ho\s*(ga[iy]\w*|chuk\w*)|kar\s*d[ie]\w*)"
CLAIMS_CONFIRMED = re.compile(
    rf"\bconfirm(ed)?\s+({HAPPENED}|hai\b)|\b(is|has been|are)\s+(now\s+)?(confirmed|booked)\b|\bbook\s+{HAPPENED}",
    re.IGNORECASE,
)
# "cancel kar dein?" is a question, and "kar diya jayega" is still to come.
DONE = r"(ho\s*(ga[iy]\w*|chuk\w*)|(kar\s*)?(di|diya|dee)\b)(?!\s*ja)"
CLAIMS = {
    "confirmed": CLAIMS_CONFIRMED,
    "cancelled": re.compile(rf"\bcancel(led)?\s+{DONE}|\b(is|has been)\s+(now\s+)?cancell?ed\b", re.IGNORECASE),
    "moved": re.compile(
        r"\bbadal\s+(ga[iy]\w*|chuk\w*|(di|diya|dee)\b)(?!\s*ja)|\b(is|has been)\s+(now\s+)?(rescheduled|moved|changed)\b",
        re.IGNORECASE,
    ),
}


def amounts_in(text: str) -> set[int]:
    return {int(number.replace(",", "")) for pair in MONEY.findall(text) for number in pair if number.strip(",")}


def known_amounts(found) -> set[int]:
    """Every price in these tool results, drafts and items, and each service with its visit fee.

    Nothing else is added up, so a total has to come from a draft or a quote.
    """
    if isinstance(found, dict):
        amounts = {found[key] for key in ("price", "visit_fee", "unit_price", "line_total", "total") if found.get(key)}
        if found.get("price") and found.get("visit_fee"):
            amounts.add(found["price"] + found["visit_fee"])
        return amounts.union(*map(known_amounts, found.values()))
    return set().union(*map(known_amounts, found)) if isinstance(found, (list, tuple)) else set()


def reply_problems(text: str, allowed: set[int], facts: set[str] = frozenset()) -> list[str]:
    """facts is what really happened: confirmed, cancelled or moved."""
    problems = []
    if unknown := amounts_in(text) - allowed:
        problems.append(f"No tool returned these amounts: {sorted(unknown)}. Use quote, or leave them out.")
    for fact, claim in CLAIMS.items():
        if fact not in facts and claim.search(text):
            problems.append(f"Nothing is {fact} yet. Only the customer's button does that.")
    return problems
