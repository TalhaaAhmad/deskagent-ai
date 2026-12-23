"""Let the AI call tools until it has a reply for the customer."""

from sqlalchemy.orm import Session

from app.agent import tools
from app.agent.prompts import SYSTEM
from app.llm.base import LLM

MAX_STEPS = 6


class TooManySteps(Exception):
    """The AI kept calling tools. Hand the chat to a person."""


def answer(llm: LLM, db: Session, conversation_id: int | None, messages: list[dict]) -> str:
    messages = list(messages)
    for _ in range(MAX_STEPS):
        reply = llm.reply(SYSTEM, messages, tools.descriptions())
        if not reply.tool_calls:
            return reply.text
        messages.append({"role": "ai", "text": reply.text, "tool_calls": reply.tool_calls})
        for call in reply.tool_calls:
            result = tools.run(db, conversation_id, call.name, call.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "result": result})
    raise TooManySteps
