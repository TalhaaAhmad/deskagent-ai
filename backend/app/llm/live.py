"""The real AI: Claude, from Anthropic. Needs LLM_API_KEY in backend/.env."""

import json

import anthropic

from app.config import settings
from app.llm.base import AIUnavailable, LLMReply, ToolCall

SECONDS = 45
MAX_TOKENS = 16000  # thinking counts too, so leave room
SMALL_MODEL = "claude-haiku-5-5"  # for rewrite(), which must be quick
EFFORT = "low"  # short chat replies. Raise it only if the evaluation gets better


def _content(message: dict) -> str | list:
    if message["role"] == "note":
        return f"[Automatic check by the app, not the customer] {message['text']}"
    # Claude needs its own blocks back unchanged, including its thinking, while it uses tools.
    return message.get("raw") or message["text"]


def _to_claude(messages: list[dict]) -> list[dict]:
    """Claude starts with the customer, and wants all results of one step together."""
    found = []
    for message in messages:
        if message["role"] == "tool":
            result = {
                "type": "tool_result",
                "tool_use_id": message["tool_call_id"],
                "content": json.dumps(message["result"], ensure_ascii=False),
                "is_error": not message["result"]["ok"],
            }
            if isinstance(found[-1]["content"], list) and found[-1]["role"] == "user":
                found[-1]["content"].append(result)
            else:
                found.append({"role": "user", "content": [result]})
        elif message["role"] != "ai":
            found.append({"role": "user", "content": _content(message)})
        elif found and _content(message):
            found.append({"role": "assistant", "content": _content(message)})
    return found


def _why(problem: anthropic.AnthropicError) -> str:
    """What to look at. Never the provider's own words, which could repeat something private."""
    if isinstance(problem, anthropic.AuthenticationError):
        return "Anthropic doesn't accept LLM_API_KEY"
    if isinstance(problem, anthropic.PermissionDeniedError):
        return "LLM_API_KEY may not use this model"
    if isinstance(problem, anthropic.NotFoundError):
        return "Anthropic doesn't know LLM_MODEL"
    if isinstance(problem, anthropic.RateLimitError):
        return "Too many requests to Anthropic"
    if isinstance(problem, anthropic.APIStatusError):
        return f"Anthropic answered with status {problem.status_code}"
    if isinstance(problem, anthropic.APIConnectionError):
        return "No connection to Anthropic, or no answer in time"
    return type(problem).__name__


class LiveLLM:
    def __init__(self, client: anthropic.Anthropic | None = None, model: str = settings.llm_model):
        if client is None:
            if not settings.llm_api_key:
                raise AIUnavailable("AI_MODE is live, but LLM_API_KEY is empty in backend/.env")
            client = anthropic.Anthropic(api_key=settings.llm_api_key, timeout=SECONDS, max_retries=1)
        self.client, self.model = client, model

    def reply(self, system: list[str], messages: list[dict], tools: list[dict]) -> LLMReply:
        *lasting, now = system
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                output_config={"effort": EFFORT},
                # If a safety filter declines by mistake, Anthropic asks another model in the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                # The tools, rules and catalogue are the same in every chat, so they are cached apart from the rest.
                cache_control={"type": "ephemeral"},
                system=[
                    *({"type": "text", "text": text, "cache_control": {"type": "ephemeral"}} for text in lasting),
                    {"type": "text", "text": now},
                ],
                messages=_to_claude(messages),
                tools=[
                    {"name": tool["name"], "description": tool["description"], "input_schema": tool["parameters"]}
                    for tool in tools
                ],
            )
        except anthropic.AnthropicError as problem:
            raise AIUnavailable(_why(problem)) from None
        if response.stop_reason not in ("end_turn", "tool_use"):  # cut off or declined, so run nothing
            raise AIUnavailable(f"Claude stopped early: {response.stop_reason}")
        return LLMReply(
            text="".join(block.text for block in response.content if block.type == "text"),
            tool_calls=[ToolCall(b.id, b.name, dict(b.input)) for b in response.content if b.type == "tool_use"],
            tokens={
                "input": response.usage.input_tokens,
                "cache_write": response.usage.cache_creation_input_tokens or 0,
                "cache_read": response.usage.cache_read_input_tokens or 0,
                "output": response.usage.output_tokens,
            },
            raw=response.content,
        )

    def rewrite(self, rules: str, text: str) -> str:
        try:
            response = self.client.messages.create(
                model=SMALL_MODEL,
                max_tokens=2000,
                thinking={"type": "disabled"},
                output_config={"effort": "low"},
                system=rules,
                messages=[{"role": "user", "content": text}],
            )
        except anthropic.AnthropicError as problem:
            raise AIUnavailable(_why(problem)) from None
        if response.stop_reason != "end_turn":
            raise AIUnavailable(f"Claude stopped early: {response.stop_reason}")
        return "".join(block.text for block in response.content if block.type == "text").strip()
