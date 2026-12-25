"""What happens to each customer message, from the text box to the reply."""

import logging
from collections.abc import Callable
from datetime import date
from threading import Lock

from sqlalchemy.orm import Session

from app import times
from app.agent import danger, loop, prompts, tools
from app.config import settings
from app.errors import ApiError
from app.llm.base import LLM, AIUnavailable
from app.services import conversations, requests, slots

log = logging.getLogger("deskagent")

HISTORY = 30  # messages the AI sees
HANDED_OVER = {"state": "handed_over", "days": [], "draft": None, "change": None}

# Chats being answered now. Works while the backend runs as one process.
_busy: set[int] = set()
_busy_lock = Lock()


def reply(
    db: Session, llm: LLM, conversation_id: int, client_message_id: str, text: str, action: dict | None = None
) -> dict:
    """Answer one message at a time in each chat, and return the ChatReply shape.

    action is what the customer tapped. Code answers it, so it is quick and never needs the AI.
    """
    with _busy_lock:
        if conversation_id in _busy:
            raise ApiError("too_many_requests", "Pichle message ka jawab aa raha hai. Thora intezar karein.")
        _busy.add(conversation_id)
    try:
        return _reply(db, llm, conversation_id, client_message_id, text, action or {})
    finally:
        with _busy_lock:
            _busy.discard(conversation_id)


def _reply(db: Session, llm: LLM, conversation_id: int, client_message_id: str, text: str, action: dict) -> dict:
    tapped = action.get("type")
    dangerous = danger.is_danger(f"{text}\n{action.get('problem', '')}")
    handler = conversations.handled_by(db, conversation_id)

    # A form with a mistake is refused before its message is saved, so the customer can correct it.
    # Saving the same details twice changes nothing.
    draft = None
    if handler == "ai" and not dangerous:
        if tapped == "details":
            draft = requests.set_details(db, conversation_id, action["customer"], action["problem"])
        elif tapped == "set_quantity":
            draft = requests.set_quantity(db, conversation_id, action["product_id"], action["quantity"])

    limit = None if dangerous else settings.rate_limit_per_hour  # a danger message always gets through
    if earlier := conversations.receive(db, conversation_id, client_message_id, text, limit):
        return earlier

    def finish(words: str | None, screen: dict) -> dict:
        return conversations.answer(db, conversation_id, client_message_id, words, screen)

    if dangerous and handler != "person":
        conversations.hand_over(db, conversation_id, "danger")
        return finish(danger.MESSAGE, HANDED_OVER)
    if handler != "ai":
        return finish(None, HANDED_OVER)

    if tapped == "to_person":
        conversations.hand_over(db, conversation_id, "customer_asked")
        return finish(conversations.HANDED_OVER, HANDED_OVER)
    if tapped == "change_time":
        screen = conversations.next_screen(db, conversation_id, asked_times=True)
        if screen["state"] == "choosing_slot":
            return finish("Theek hai. Technician kis waqt aaye?", screen)
    if tapped == "choose_slot":
        try:
            draft = requests.choose_time(db, conversation_id, action["start_at"])
        except ApiError as problem:
            day = _day(action["start_at"])
            return finish(problem.message, conversations.next_screen(db, conversation_id, day, asked_times=True))
    if draft:
        screen = conversations.next_screen(db, conversation_id)
        if tapped == "set_quantity":
            return finish(None, screen)
        # The AI may have asked something the form answers, such as the brand of the AC. Then it goes on itself.
        asked = tapped == "details" and conversations.last_reply_asks(db, conversation_id)
        if screen["state"] != "collecting" and not asked:
            return finish(_after_form(screen), screen)

    return _ask_ai(db, llm, conversation_id, finish)


def _after_form(screen: dict) -> str:
    if screen["state"] == "choosing_slot":
        return f"Shukriya, {screen['draft']['customer']['name']}. Technician kis waqt aaye?"
    thing = "booking pakki" if screen["draft"]["booking"] else "order pakka"
    return f"Sab theek hai? Confirm karne tak {thing} nahi {'hogi' if screen['draft']['booking'] else 'hoga'}."


def _ask_ai(db: Session, llm: LLM, conversation_id: int, finish: Callable[[str | None, dict], dict]) -> dict:
    history = conversations.messages(db, conversation_id)
    draft = requests.open_draft(db, conversation_id)
    chat = tools.Chat(conversation_id, [m["text"] for m in history if m["sender"] == "customer"])
    system = prompts.system(times.now().date(), slots.known_areas(db), draft)
    known = [draft, *(m["text"] for m in history if m["sender"] != "customer")]
    messages = [
        {"role": "customer" if m["sender"] == "customer" else "ai", "text": m["text"]} for m in history[-HISTORY:]
    ]
    try:
        answer = loop.answer(llm, db, chat, system, messages, known)
    except AIUnavailable as problem:
        log.warning("The AI is unavailable: %s", problem)
        raise ApiError("ai_unavailable", "Assistant is waqt jawab nahi de raha. Dobara koshish karein.") from problem
    except loop.TooManySteps:
        conversations.hand_over(db, conversation_id, "unclear")
        return finish(conversations.HANDED_OVER, HANDED_OVER)

    if answer.last("hand_to_person"):
        return finish(answer.text, HANDED_OVER)
    # Show times when the customer asked about them, unless a draft with a time was saved afterwards.
    checked = answer.last("check_slots")
    latest = answer.last("check_slots", "create_draft")
    day = date.fromisoformat(checked[1]["date"]) if checked else None
    return finish(
        answer.text, conversations.next_screen(db, conversation_id, day, asked_times=bool(checked) and latest is checked)
    )


def _day(moment: str) -> date | None:
    try:
        return times.from_api(moment).date()
    except ValueError:
        return None
