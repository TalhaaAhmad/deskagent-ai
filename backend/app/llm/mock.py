"""A pretend AI that needs no key. It searches the catalogue, then says what it found."""

from app.llm.base import LLMReply, ToolCall


class MockLLM:
    def reply(self, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        last = messages[-1]
        if last["role"] == "customer":
            return LLMReply(tool_calls=[ToolCall("mock-1", "search_catalog", {"query": last["text"], "kind": "any"})])

        items = last["result"].get("data") or []
        if not items:
            return LLMReply(text="[Mock AI] Mujhe samajh nahi aaya. Aap ko kya chahiye?")
        return LLMReply(text="[Mock AI] Ye mila: " + ", ".join(item["name"] for item in items))
