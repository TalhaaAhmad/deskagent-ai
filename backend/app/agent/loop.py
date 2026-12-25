"""Let the AI call tools until it has a reply for the customer."""

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.agent import checks, tools
from app.db.connection import transaction
from app.llm.base import LLM

MAX_STEPS = 8


class TooManySteps(Exception):
    """The AI kept calling tools. Hand the chat to a person."""


@dataclass
class Answer:
    text: str
    used: list[tuple[str, dict, dict]] = field(default_factory=list)  # (tool, arguments, result)

    def last(self, *names: str) -> tuple[str, dict, dict] | None:
        """The last time one of these tools worked."""
        return next((use for use in reversed(self.used) if use[0] in names and use[2]["ok"]), None)


def answer(llm: LLM, db: Session, chat: tools.Chat, system: list[str], messages: list[dict], known: list) -> Answer:
    """known holds drafts and earlier replies whose prices the AI may repeat."""
    messages, used, logs, retried = list(messages), [], [], False
    try:
        for _ in range(MAX_STEPS):
            db.rollback()  # nothing is unsaved here. This frees the connection while the AI thinks
            reply = llm.reply(system, messages, tools.descriptions())
            if not reply.tool_calls:
                allowed = checks.known_amounts([known, [result for _, _, result in used]])
                allowed |= {amount for text in known if isinstance(text, str) for amount in checks.amounts_in(text)}
                problems = checks.reply_problems(reply.text, allowed)
                if not problems and reply.text.strip():
                    return Answer(reply.text.strip(), used)
                if retried:
                    return Answer("Maazrat, main samajh nahi saka. Kya aap dobara bata sakte hain?", used)
                retried = True
                messages.append({"role": "ai", "text": reply.text, "tool_calls": [], "raw": reply.raw})
                note = " ".join(problems) or "The reply was empty."
                messages.append({"role": "note", "text": f"{note} Write the reply again for the customer."})
                continue
            messages.append({"role": "ai", "text": reply.text, "tool_calls": reply.tool_calls, "raw": reply.raw})
            for call in reply.tool_calls:
                result, log = tools.run(db, chat, call.name, call.arguments)
                logs.append(log)
                used.append((call.name, call.arguments, result))
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "result": result})
        raise TooManySteps
    finally:
        if logs:
            db.rollback()
            with transaction(db):
                db.add_all(logs)
