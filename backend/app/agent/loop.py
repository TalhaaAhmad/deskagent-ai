"""Let an AI use its tools until it answers, and check that answer before anyone sees it."""

from collections.abc import Callable
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agent import checks, tools
from app.agent.kit import Input, Kit, explain, fail
from app.db.models import ToolLog
from app.llm.base import LLM

MAX_STEPS = 10
MAX_CORRECTIONS = 2


class TooManySteps(Exception):
    """The AI kept calling tools and never answered."""


def answer(
    llm: LLM,
    db: Session,
    state: Any,
    system: list[str],
    messages: list[dict],
    known: list,
    logs: list[ToolLog],
    on_step: Callable[[str], None] = lambda _: None,
    kit: Kit = tools.KIT,
) -> tuple[Input, bool]:
    """The checked reply, and whether the AI used its reply tool, and so chose itself what to show.

    state is what the server knows. The tools change it.
    known holds the catalogue, drafts and earlier replies whose prices the AI may repeat.
    logs is filled with every tool call, for the caller to save.
    """
    messages, results, corrections = list(messages), [], 0
    said = {amount for text in known if isinstance(text, str) for amount in checks.amounts_in(text)}
    for _ in range(MAX_STEPS):
        db.rollback()  # nothing is unsaved here. This frees the connection while the AI thinks
        reply = llm.reply(system, messages, kit.descriptions())
        messages.append({"role": "ai", "text": reply.text, "tool_calls": reply.tool_calls, "raw": reply.raw})

        others = []
        for call in reply.tool_calls:
            if call.name != kit.reply_name:
                on_step(kit.steps.get(call.name, ""))
                result, log = kit.run(db, state, call.name, call.arguments)
                logs.append(log)
                others.append((call.name, result))
                results.append(result)
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "result": result})
        finals = [call for call in reply.tool_calls if call.name == kit.reply_name]
        if reply.tool_calls and not finals:
            continue

        # The AI answered: with the tool, or in plain words. Then the code decides what to show.
        allowed = checks.known_amounts([known, results]) | said
        try:
            found = kit.reply.model_validate(finals[0].arguments if finals else {"text": reply.text.strip()})
            if any(name not in kit.with_reply or not result["ok"] for name, result in others):
                problems = [f"Read the results of the other tools first, and then call {kit.reply_name} again."]
            else:
                problems = kit.check(state, found, allowed)
        except ValidationError as problem:
            found, problems = None, [explain(problem)]
        if not problems:
            return found, bool(finals)
        corrections += 1
        if corrections > MAX_CORRECTIONS:
            return kit.reply(text=kit.sorry), False
        note = f"Nobody saw this reply. {' '.join(problems)}"
        for call in finals:
            result = fail("invalid_input", note)
            messages.append({"role": "tool", "tool_call_id": call.id, "name": kit.reply_name, "result": result})
        if not finals:
            messages.append({"role": "note", "text": f"{note} Write it again."})
    raise TooManySteps
