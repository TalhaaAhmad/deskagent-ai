"""Let the AI use its tools until it answers the customer, and check that answer before anyone sees it."""

from collections.abc import Callable

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agent import checks, tools
from app.db.models import ToolLog
from app.llm.base import LLM

MAX_STEPS = 10
MAX_CORRECTIONS = 2
SORRY = "Maazrat, main samajh nahi saka. Kya aap dobara bata sakte hain?"


class TooManySteps(Exception):
    """The AI kept calling tools. Hand the chat to a person."""


def _cannot_show(chat: tools.Chat, show: str) -> str | None:
    """Why this can't be shown now, in words the AI can act on."""
    draft = chat.draft
    if show == "summary" and (not draft or draft["missing"]):
        return f"There is no complete draft to show. Missing: {draft['missing'] if draft else 'everything'}."
    if show == "times" and not chat.days and not (draft and draft["booking"] and draft["customer"]["area"]):
        return "There are no times to show. Call check_slots first."
    if show == "details_form" and not draft:
        return "There is no draft yet. Call create_draft first."
    if show == "change" and not chat.change:
        return "There is no change to show. Call propose_change first."
    return None


# These save something. The AI may already write its reply in the same step, which saves the customer a wait.
WITH_REPLY = ("create_draft", "hand_to_person")


def _problems(
    chat: tools.Chat, answer: tools.ReplyToCustomer, others: list[tuple[str, dict]], allowed: set[int]
) -> list[str]:
    if any(name not in WITH_REPLY or not result["ok"] for name, result in others):
        return [f"Read the results of the other tools first, and then call {tools.REPLY} again."]
    facts = chat.facts - {"confirmed"} if chat.draft else chat.facts  # there is something new to confirm
    problems = [*checks.reply_problems(answer.text, allowed, facts), _cannot_show(chat, answer.show)]
    return [problem for problem in problems if problem]


def answer(
    llm: LLM,
    db: Session,
    chat: tools.Chat,
    system: list[str],
    messages: list[dict],
    known: list,
    logs: list[ToolLog],
    on_step: Callable[[str], None] = lambda _: None,
) -> tuple[tools.ReplyToCustomer, bool]:
    """The checked reply, and whether the AI chose itself what to show.

    known holds the catalogue, drafts and earlier replies whose prices the AI may repeat.
    logs is filled with every tool call, for the caller to save.
    """
    messages, results, corrections = list(messages), [], 0
    said = {amount for text in known if isinstance(text, str) for amount in checks.amounts_in(text)}
    for _ in range(MAX_STEPS):
        db.rollback()  # nothing is unsaved here. This frees the connection while the AI thinks
        reply = llm.reply(system, messages, tools.descriptions())
        messages.append({"role": "ai", "text": reply.text, "tool_calls": reply.tool_calls, "raw": reply.raw})

        others = []
        for call in reply.tool_calls:
            if call.name != tools.REPLY:
                on_step(tools.STEPS.get(call.name, ""))
                result, log = tools.run(db, chat, call.name, call.arguments)
                logs.append(log)
                others.append((call.name, result))
                results.append(result)
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "result": result})
        finals = [call for call in reply.tool_calls if call.name == tools.REPLY]
        final = finals[0] if finals else None
        if reply.tool_calls and not final:
            continue

        # The AI answered: with the tool, or in plain words. Then the code decides what to show.
        allowed = checks.known_amounts([known, results]) | said
        try:
            found = tools.ReplyToCustomer.model_validate(final.arguments if final else {"text": reply.text.strip()})
            problems = _problems(chat, found, others, allowed)
        except ValidationError as problem:
            found, problems = None, [tools.explain(problem)]
        if not problems:
            return found, final is not None
        corrections += 1
        if corrections > MAX_CORRECTIONS:
            return tools.ReplyToCustomer(text=SORRY), False
        note = f"The customer didn't see this. {' '.join(problems)}"
        if final:
            result = tools.fail("invalid_input", note)
            for call in finals:
                messages.append({"role": "tool", "tool_call_id": call.id, "name": tools.REPLY, "result": result})
        else:
            messages.append({"role": "note", "text": f"{note} Write the reply again for the customer."})
    raise TooManySteps
