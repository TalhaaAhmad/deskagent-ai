"""The help guide: answers the owner approved, and safe checks a customer can do at home."""

import re

from sqlalchemy.orm import Session

from app.db.connection import transaction
from app.db.models import Faq
from app.services import reference, rows

RESULTS = 3
COMMON = set("a an the is are do does i my me you your it to of for in on and or how what can if when not be with".split())


def _stems(text: str) -> set[str]:
    """Words without common endings, so "cooling" finds "cool"."""
    words = set(re.findall(r"[a-z0-9]+", text.lower())) - COMMON
    return {re.sub(r"(ing|ed|es|s)$", "", word) if len(word) > 4 else word for word in words}


def search(db: Session, query: str) -> list[dict]:
    """The closest articles. A word in the question counts for more than one in the answer."""
    wanted = _stems(query)
    scored = []
    for article in reference.get(db).guide:
        score = 3 * len(wanted & _stems(article["question"])) + len(wanted & _stems(article["answer"]))
        if score:
            scored.append((score, article))
    scored.sort(key=lambda found: -found[0])
    return [article for _, article in scored[:RESULTS]]


def list_answers(db: Session, limit: int = 50, offset: int = 0) -> dict:
    """For the owner: also the ones that are switched off."""
    return rows.page(db, Faq, limit, offset)


def save_answer(db: Session, values: dict, id: int | None = None) -> dict:
    with transaction(db):
        saved = rows.save(db, rows.find(db, Faq, id) if id else Faq(), values)
    reference.forget()
    return saved
