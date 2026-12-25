"""What happens to each customer message, from the text box to the reply."""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

from sqlalchemy.orm import Session

from app import times
from app.agent import danger, loop, prompts, tools
from app.config import settings
from app.db.models import ToolLog
from app.errors import ApiError
from app.llm.base import LLM, AIUnavailable
from app.services import changes, conversations, reference, requests, slots

log = logging.getLogger("deskagent")

HISTORY = 30  # messages the AI sees
HANDED_OVER = {"state": "handed_over", "days": [], "draft": None, "change": None, "suggestions": [], "form": False}
SAYS_CONFIRM = re.compile(r"\bconfirm", re.IGNORECASE)  # only the button confirms, so no suggestion may say it

# Chats being answered now. Works while the backend runs as one process.
_busy: set[int] = set()
_busy_lock = Lock()


def reply(
    db: Session,
    llm: LLM,
    conversation_id: int,
    client_message_id: str,
    text: str,
    action: dict | None = None,
    on_step: Callable[[str], None] = lambda _: None,
) -> dict:
    """Answer one message at a time in each chat, and return the ChatReply shape.

    action is what the customer tapped. on_step hears what the AI is doing meanwhile.
    """
    with _busy_lock:
        if conversation_id in _busy:
            raise ApiError("too_many_requests", "Pichle message ka jawab aa raha hai. Thora intezar karein.")
        _busy.add(conversation_id)
    try:
        return _reply(db, llm, conversation_id, client_message_id, text, action or {}, on_step)
    finally:
        with _busy_lock:
            _busy.discard(conversation_id)


def _reply(
    db: Session,
    llm: LLM,
    conversation_id: int,
    client_message_id: str,
    text: str,
    action: dict,
    on_step: Callable[[str], None],
) -> dict:
    turn = conversations.begin(db, conversation_id, client_message_id)
    if turn.earlier_reply:
        return turn.earlier_reply
    dangerous = danger.is_danger(f"{text}\n{action.get('problem', '')}")
    if not turn.is_saved and not dangerous and turn.recent >= settings.rate_limit_per_hour:
        raise ApiError("too_many_requests", "Bohat zyada messages. Thori der baad dobara koshish karein.")

    # What was tapped is saved in code. A form with a mistake is refused before its message is saved.
    draft = requests.open_draft(db, conversation_id) if turn.has_draft else None
    tapped = Tapped(draft)
    if turn.status == "ai" and not dangerous and action:
        tapped = _tapped(db, conversation_id, action, draft)
        draft = tapped.draft
    if not turn.is_saved:
        turn.messages.append(conversations.save_message(db, conversation_id, client_message_id, text))

    def finish(words: str | None, screen: dict, logs: list[ToolLog] = ()) -> dict:
        return conversations.finish(db, conversation_id, client_message_id, words, screen, logs)

    if dangerous and turn.status != "person":
        conversations.hand_over(db, conversation_id, "danger", f"Possible danger. The customer wrote: {text}"[:500])
        return finish(danger.MESSAGE, HANDED_OVER)
    if turn.status != "ai":
        return finish(None, HANDED_OVER)
    if action.get("type") == "to_person":
        conversations.hand_over(db, conversation_id, "customer_asked", f"The customer asked for the team: {text}"[:500])
        return finish(conversations.HANDED_OVER, HANDED_OVER)
    if action.get("type") in ("set_quantity", "change_time") and draft:  # nothing to say, so don't wait for the AI
        show = "times" if action["type"] == "change_time" else None
        return finish(None, conversations.screen(db, draft, show))

    known = reference.get(db)
    done = requests.of_chat(db, conversation_id) if turn.has_requests else []
    change = changes.open_change(db, conversation_id) if turn.state == "reviewing_change" else None
    said = [m["text"] for m in turn.messages if m["sender"] == "customer"]
    chat = tools.Chat(conversation_id, said, draft, days=tapped.days, change=change)
    chat.customer = done[0]["customer"] if done else None
    chat.facts = {request["status"] for request in done}
    if any(m["sender"] == "system" and m["text"].startswith("Waqt badal gaya") for m in turn.messages):
        chat.facts.add("moved")
    earlier = [m["text"] for m in turn.messages if m["sender"] != "customer"]
    logs: list[ToolLog] = []
    try:
        answer, chosen = loop.answer(
            llm,
            db,
            chat,
            prompts.system(times.now(), known, draft, done, change, tapped.happened),
            [
                {"role": "customer" if m["sender"] == "customer" else "ai", "text": m["text"]}
                for m in turn.messages[-HISTORY:]
            ],
            [known.services, known.products, draft, done, *earlier],
            logs,
            on_step,
        )
    except AIUnavailable as problem:
        log.warning("The AI is unavailable: %s", problem)
        if tapped.saved:  # the tap itself worked, so go on without the AI
            screen = conversations.screen(db, chat.draft)
            return finish(_without_ai(screen), screen, logs)
        raise ApiError("ai_unavailable", "Assistant is waqt jawab nahi de raha. Dobara koshish karein.") from problem
    except loop.TooManySteps:
        conversations.hand_over(db, conversation_id, "unclear", "The assistant couldn't work out what to do.")
        return finish(conversations.HANDED_OVER, HANDED_OVER, logs)

    if chat.handed_over:
        return finish(danger.MESSAGE if chat.handed_over == "danger" else answer.text, HANDED_OVER, logs)
    suggestions = [words for words in answer.suggestions if not SAYS_CONFIRM.search(words)][:4]
    screen = conversations.screen(db, chat.draft, answer.show if chosen else None, chat.days, chat.change, suggestions)
    return finish(answer.text, screen, logs)


@dataclass
class Tapped:
    """What a tap did, before the AI goes on from there."""

    draft: dict | None
    happened: str = ""  # for the AI
    saved: bool = False
    days: list[dict] | None = None  # free times instead of one that was just taken


def _tapped(db: Session, conversation_id: int, action: dict, draft: dict | None) -> Tapped:
    """What happened goes into the AI's instructions, so it never holds words from the customer."""
    kind = action["type"]
    if kind == "details" and draft:
        draft = requests.set_details(db, conversation_id, action["customer"], action["problem"])
        return Tapped(draft, "The customer filled in the details form. It is saved in the draft.", True)
    if kind == "set_quantity" and draft:
        return Tapped(requests.set_quantity(db, conversation_id, action["product_id"], action["quantity"]), "", True)
    if kind != "choose_slot":
        return Tapped(draft)
    start_at = times.to_api(requests.clean_start(action["start_at"]))  # refuses anything that isn't a time
    if not draft or not draft["booking"]:  # a time for a booking that moves
        return Tapped(draft, f"The customer tapped the free time {start_at}. It isn't saved anywhere yet.")
    try:
        draft = requests.choose_time(db, conversation_id, start_at)
        return Tapped(draft, f"The customer tapped the time {start_at}. It is saved in the draft.", True)
    except ApiError as problem:
        if problem.code != "slot_taken":
            raise
        booking, area = draft["booking"], draft["customer"]["area"]
        days = slots.next_free_days(db, booking["service_id"], area, times.from_api(start_at).date())
        happened = f"The customer tapped {start_at}, but it was just taken. Say so, and show times: the free ones are ready."
        return Tapped(draft, happened, days=days)


def _without_ai(screen: dict) -> str:
    """After a tap, while the AI doesn't answer."""
    draft = screen["draft"]
    if screen["state"] == "choosing_slot":
        return f"Shukriya, {draft['customer']['name']}. Technician kis waqt aaye?"
    if screen["state"] == "reviewing":
        thing, end = ("booking pakki", "hogi") if draft["booking"] else ("order pakka", "hoga")
        return f"Sab theek hai? Confirm karne tak {thing} nahi {end}."
    return "Ye save ho gaya hai. Baqi details bhi bata dein."
