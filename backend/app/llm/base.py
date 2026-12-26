"""The one interface to any AI provider. Nothing outside this folder knows which one is used."""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMReply:
    """Either tool calls to run, or the text for the customer."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tokens: dict[str, int] = field(default_factory=dict)  # input, cache_write, cache_read, output
    raw: Any = None  # the provider's own version of this reply. Send it back unchanged


class AIUnavailable(Exception):
    """The provider failed or timed out. The API answers ai_unavailable."""


class LLM(Protocol):
    def reply(self, system: list[str], messages: list[dict], tools: list[dict]) -> LLMReply:
        """system is what lasts first, such as our rules and the catalogue, and what is true now last. messages is a list of:

        {"role": "customer", "text": "..."}
        {"role": "ai", "text": "...", "tool_calls": [ToolCall, ...], "raw": ...}
        {"role": "tool", "tool_call_id": "...", "name": "...", "result": {...}}
        {"role": "note", "text": "..."}   from our own checks, never from the customer

        tools is a list of {"name", "description", "parameters"}, where parameters is a JSON schema.
        """
        ...

    def rewrite(self, rules: str, text: str) -> str:
        """The same text, written in another way. A quick job for a small model, without tools."""
        ...
