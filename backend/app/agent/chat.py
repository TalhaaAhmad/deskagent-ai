"""What happens to each customer message, from the text box to the reply."""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

from sqlalchemy.orm import Session

from app import times
from app.agent import danger, loop, phrases, prompts, tools
from app.config import settings
from app.db.models import ToolLog
from app.errors import ApiError
from app.llm.base import LLM, AIUnavailable
from app.services import changes, conversations, reference, requests, slots

log = logging.getLogger("deskagent")

HISTORY = 30  # messages the AI sees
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
    recording_id: int | None = None,
) -> dict:
    """Answer one message at a time in each chat, and return the ChatReply shape.

    action is what the customer tapped. recording_id is set for a voice message, and text is what was said. on_step hears what the AI is doing meanwhile.
    """
    with _busy_lock:
        if conversation_id in _busy:
            raise ApiError("too_many_requests", "Pichle message ka jawab aa raha hai. Thora intezar karein.")
        _busy.add(conversation_id)
    try:
        return _reply(db, llm, conversation_id, client_message_id, text, action or {}, on_step, recording_id)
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
    recording_id: int | None,
) -> dict:
    turn = conversations.begin(db, conversation_id, client_message_id)
    if turn.earlier_reply:
        return turn.earlier_reply
    dangerous = danger.is_danger(f"{text}\n{action.get('problem', '')}")
    if not turn.is_saved and not dangerous and turn.recent >= settings.rate_limit_per_hour:
        raise ApiError("too_many_requests", "Bohat zyada messages. Thori der baad dobara koshish karein.")

    said = [m["text"] for m in turn.messages if m["sender"] == "customer"]
    tongue = phrases.language([*said, "" if action else text])

    # What was tapped is saved in code. A form with a mistake is refused before its message is saved.
    draft = requests.open_draft(db, conversation_id) if turn.has_draft else None
    tapped = Tapped(draft)
    if turn.status == "ai" and not dangerous and action:
        tapped = _tapped(db, conversation_id, action, draft)
        draft = tapped.draft
    if not turn.is_saved:
        turn.messages.append(conversations.save_message(db, conversation_id, client_message_id, text, recording_id))

    def finish(words: str | None, screen: dict, logs: list[ToolLog] = (), **more) -> dict:
        more["work"] = more.get("work") or phrases.work_done(tongue, logs)
        more["voice"] = recording_id is not None
        return conversations.finish(
            db, conversation_id, client_message_id, words, screen, logs, tap=action.get("type"), **more
        )

    done_word, handed_over = phrases.DONE[tongue], conversations.handed_over_screen()

    if dangerous and turn.status != "person":
        conversations.hand_over(db, conversation_id, "danger", f"Possible danger. The customer wrote: {text}"[:500])
        return finish(danger.MESSAGE, handed_over, work=done_word["hand_to_person"], card="danger")
    if turn.status != "ai":
        return finish(None, handed_over)
    if action.get("type") == "to_person":
        conversations.hand_over(db, conversation_id, "customer_asked", f"The customer asked for the team: {text}"[:500])
        return finish(conversations.HANDED_OVER, handed_over, work=done_word["hand_to_person"])

    # The team sent exactly this offer, so a clear yes is as good as the button.
    if not action and draft and draft["offered"] and not draft["missing"] and phrases.is_yes(text):
        return conversations.accept_offer(db, conversation_id, client_message_id, draft)
    # The filled-in form asked if the details are right, so here too a clear yes is as good as its button.
    if not action and conversations.to_check(draft) and phrases.is_yes(text):
        asked = conversations.last_answer(db, conversation_id)
        if asked.get("form") and not asked.get("open_question"):
            draft = requests.details_are_right(db, conversation_id)
            words, work = _next(draft)
            return finish(phrases.SAY[tongue][words], conversations.screen(db, draft), work=done_word[work])

    # A tap with one clear answer never waits for the AI. If it asked something else, it goes on with that itself.
    last = conversations.last_answer(db, conversation_id) if action or turn.state in WITH_CHANGE else {}
    if action.get("type") in SHOW_ALL:
        name = SHOW_ALL[action["type"]]
        work = done_word["stock"] if name == "products" else None
        offer = _everything(db, name, draft)
        return finish(phrases.SAY[tongue][name], conversations.screen(db, draft, name, **offer), work=work)
    if action.get("type") in SHOW_AGAIN and draft:
        return finish(None, conversations.screen(db, draft, SHOW_AGAIN[action["type"]], **_in_draft(db, action, draft)))
    if action.get("type") == "keep" and last.get("change"):
        kept = phrases.SAY[tongue]["kept"].format(number=last["change"]["reference"])
        request = requests.latest_request(db, conversation_id)
        return finish(kept, conversations.screen(db, None, "booking" if request else "nothing", request=request))
    if tapped.answer and not last.get("open_question") and not tapped.has_words:
        words, work = tapped.answer
        screen = conversations.screen(db, draft, days=tapped.days)
        return finish(phrases.SAY[tongue][words], screen, work=done_word[work])

    known = reference.get(db)
    done = requests.of_chat(db, conversation_id) if turn.has_requests else []
    change = changes.open_change(db, conversation_id) if turn.state in WITH_CHANGE and last.get("change") else None
    said = [m["text"] for m in turn.messages if m["sender"] == "customer"]
    chat = tools.Chat(conversation_id, said, draft, days=tapped.days, change=change)
    chat.known, chat.has_requests = known, bool(done)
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
            prompts.system(times.now(), known, draft, done, change, tapped.happened, turn.owner_note),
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
            return finish(phrases.SAY[tongue][_next(chat.draft)[0]], screen, logs)
        raise ApiError("ai_unavailable", "Assistant is waqt jawab nahi de raha. Dobara koshish karein.") from problem
    except loop.TooManySteps:
        conversations.hand_over(db, conversation_id, "unclear", "The assistant couldn't work out what to do.")
        return finish(conversations.HANDED_OVER, handed_over, logs)

    if chat.handed_over == "danger":
        return finish(danger.MESSAGE, handed_over, logs, card="danger")
    if chat.handed_over:
        return finish(answer.text, handed_over, logs)
    suggestions = [words for words in answer.suggestions if not SAYS_CONFIRM.search(words)][:4]
    offer = _offer(db, conversation_id, answer, known, chat.draft) if chosen else {}
    show = answer.show if chosen else None
    screen = conversations.screen(db, chat.draft, show, chat.days, chat.change, suggestions, **offer)
    return finish(answer.text, screen, logs, open_question=answer.open_question or bool(suggestions))


SHOW_ALL = {"show_services": "services", "show_products": "products"}
# What a small button shows again, without a word from the AI.
SHOW_AGAIN = {
    "set_quantity": None,
    "change_time": "times",
    "change_details": "details_form",
    "change_products": "products",
}
WITH_CHANGE = ("reviewing_change", "choosing_slot")
FEW = 3  # when so many are left, the customer is told


def _product(item: dict, quantity: int) -> dict:
    left = item["stock"] if 0 < item["stock"] <= FEW else None
    return {**item, "in_stock": item["stock"] > 0, "left": left, "quantity": quantity}


def _offer(db: Session, conversation_id: int, answer: tools.ReplyToCustomer, known, draft: dict | None) -> dict:
    """The AI chose what to show. The names, prices and stock come from here."""
    if answer.show == "booking":
        return {"request": requests.latest_request(db, conversation_id)}
    if answer.show not in ("products", "services"):
        return {}
    return _fill(known, answer.show, answer.ids, draft)


def _fill(known: reference.Reference, name: str, ids: list[int], draft: dict | None) -> dict:
    items = {item["id"]: item for item in getattr(known, name)}
    chosen = [items[id] for id in dict.fromkeys(ids)]
    if name == "services":
        return {"services": [{**item, "duration_min": item["minutes"]} for item in chosen]}
    wanted = {item["product_id"]: item["quantity"] for item in (draft or {}).get("order_items", [])}
    return {"products": [_product(item, wanted.get(item["id"], 0)) for item in chosen]}


def _everything(db: Session, name: str, draft: dict | None) -> dict:
    """The whole catalogue, for a customer who wants to look, or while the AI is down."""
    known = reference.get(db)
    in_stock = [item["id"] for item in known.products if item["stock"] > 0]
    ids = in_stock if name == "products" else [item["id"] for item in known.services]
    return _fill(known, name, ids, draft)


def _in_draft(db: Session, action: dict, draft: dict) -> dict:
    """For changing the products that were chosen: those in the draft."""
    if action["type"] != "change_products":
        return {}
    wanted = {item["product_id"]: item["quantity"] for item in draft["order_items"]}
    return {"products": [_product(p, wanted[p["id"]]) for p in reference.get(db).products if p["id"] in wanted]}


@dataclass
class Tapped:
    """What a tap did, before the AI goes on from there."""

    draft: dict | None
    happened: str = ""  # for the AI
    saved: bool = False
    days: list[dict] | None = None  # free times instead of one that was just taken
    answer: tuple[str, str] | None = None  # what to say and what was done, see phrases.py. None: only the AI can answer
    has_words: bool = False  # the customer also wrote something the AI should read


def _next(draft: dict) -> tuple[str, str]:
    """The next question, in the order of the design: the time, the address, whether it is right, and a last look."""
    if "start_at" in draft["missing"]:
        return "time", "free_times"
    if draft["missing"]:
        return ("address", "create_draft") if draft["booking"] else ("delivery", "stock")
    if conversations.to_check(draft):
        return "details", "create_draft"
    return "check", "total"


def _tapped(db: Session, conversation_id: int, action: dict, draft: dict | None) -> Tapped:
    """What happened goes into the AI's instructions, so it never holds words from the customer."""
    kind = action["type"]
    if kind == "details" and draft:
        had_time = draft["booking"] and draft["booking"]["start_at"]
        wrote = action["problem"].strip()
        draft = requests.set_details(db, conversation_id, action["customer"], action["problem"])
        lost_time = had_time and not draft["booking"]["start_at"]
        answer = ("elsewhere", "free_times") if lost_time else _next(draft)
        happened = "The customer filled in the details form. It is saved in the draft."
        if lost_time:
            happened += " The chosen time isn't free in their area. Say so, and show times."
        return Tapped(draft, happened, True, answer=answer, has_words=bool(wrote))
    if kind == "choose_service":
        draft = requests.set_service(db, conversation_id, action["service_id"])
        return Tapped(draft, "The customer chose a service from the list. It is in the draft.", True, answer=_next(draft))
    if kind == "choose_products":
        draft = requests.set_products(db, conversation_id, action["items"])
        return Tapped(draft, "The customer chose products from the list. They are in the draft.", True, answer=_next(draft))
    if kind == "set_quantity" and draft:
        return Tapped(requests.set_quantity(db, conversation_id, action["product_id"], action["quantity"]), "", True)
    if kind != "choose_slot":
        return Tapped(draft)
    start_at = times.to_api(requests.clean_start(action["start_at"]))  # refuses anything that isn't a time
    if not draft or not draft["booking"]:  # a time for a booking that moves
        return Tapped(draft, f"The customer tapped the free time {start_at}. It isn't saved anywhere yet.")
    try:
        draft = requests.choose_time(db, conversation_id, start_at)
        happened = f"The customer tapped the time {start_at}. It is saved in the draft."
        return Tapped(draft, happened, True, answer=_next(draft))
    except ApiError as problem:
        if problem.code != "slot_taken":
            raise
        booking, area = draft["booking"], draft["customer"]["area"]
        days = slots.next_free_days(db, booking["service_id"], area, times.from_api(start_at).date())
        happened = f"The customer tapped {start_at}, but it was just taken. Say so, and show times: the free ones are ready."
        return Tapped(draft, happened, days=days, answer=("taken", "free_times"))
