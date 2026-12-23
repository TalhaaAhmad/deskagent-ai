"""The one interface to any AI provider. Nothing outside this folder knows which one is used."""

from dataclasses import dataclass, field
from typing import Protocol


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


class AIUnavailable(Exception):
    """The provider failed or timed out. The API answers ai_unavailable."""


class LLM(Protocol):
    def reply(self, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        """messages is a list of:

        {"role": "customer", "text": "..."}
        {"role": "ai", "text": "...", "tool_calls": [ToolCall, ...]}
        {"role": "tool", "tool_call_id": "...", "name": "...", "result": {...}}

        tools is a list of {"name", "description", "parameters"}, where parameters is a JSON schema.
        """
        ...
