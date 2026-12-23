"""The real AI provider. Not connected yet: this is SET-03, owned by Talha."""

from app.llm.base import AIUnavailable, LLMReply


class LiveLLM:
    def reply(self, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        raise AIUnavailable("The live AI is not connected yet. Set AI_MODE=mock.")
