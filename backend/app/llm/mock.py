"""A pretend AI that needs no key. It follows one script: find the item, save the draft, ask for what is missing.

It understands details written like this: Ahmed. House 14, Street 6, Hayatabad. 0300 0000000
"""

import json
import re

from app.llm.base import LLMReply, ToolCall
from app.services.catalogue import named

ASK = {
    "name": "Apna naam, phone number aur poora address bata dein.",
    "phone": "Apna phone number bata dein.",
    "area": "Aap kis area mein hain?",
    "address": "Apna poora address bata dein.",
    "start_at": "Technician kis waqt aaye?",
}
PHONE = re.compile(r"(?:\+92|0)[\d\s-]{9,13}\d")


def _details(text: str, areas: list[str]) -> dict:
    phone = PHONE.search(text)
    parts = [part.strip() for part in PHONE.sub("", text).split(". ") if part.strip(" .")]
    address = next((part for part in parts if re.search(r"\d", part)), None)
    return {
        "name": next((part for part in parts if part != address and phone), None),
        "phone": phone and phone.group(),
        "address": address,
        "area": next((area for area in areas if area.lower() in text.lower()), None),
    }


class MockLLM:
    def rewrite(self, rules: str, text: str) -> str:
        return text

    def reply(self, system: list[str], messages: list[dict], tools: list[dict]) -> LLMReply:
        last = messages[-1]
        if last["role"] == "customer":
            return self._save(system, last["text"])
        if last["role"] == "tool" and last["result"]["ok"]:
            missing = last["result"]["data"]["missing"]
            if "start_at" in missing:
                missing = ["start_at"]
            return self._say(ASK[missing[0]] if missing else "Ek nazar dekh lein.", missing)
        return self._say(last["result"]["error"]["message"] if last["role"] == "tool" else "Dobara bata dein.")

    def _say(self, text: str, missing: list[str] | None = None) -> LLMReply:
        """missing is None when there is no draft to show."""
        show = "nothing" if missing is None else "summary"
        if missing:
            show = "times" if missing == ["start_at"] else "details_form"
        arguments = {"text": f"[Mock AI] {text}", "show": show}
        return LLMReply(tool_calls=[ToolCall("mock-2", "reply_to_customer", arguments)])

    def _save(self, system: list[str], text: str) -> LLMReply:
        _rules, catalogue, now = system
        items = [json.loads(line) for line in catalogue.splitlines() if line.startswith("{")]
        areas = re.search(r"only these areas: (.*)\.", catalogue).group(1).split(", ")
        draft = json.loads(re.search(r"^CURRENT DRAFT: (.*)$", now, re.MULTILINE).group(1)) or {}
        booking = draft.get("booking") and {
            key: draft["booking"][key] for key in ("service_id", "start_at", "problem")
        }
        order = {item["product_id"]: item["quantity"] for item in draft.get("order_items", [])}
        for item in named(items, text):
            if item["kind"] == "service":
                booking = {"service_id": item["id"], "start_at": None, "problem": ""}
            else:
                order.setdefault(item["id"], 1)
        if not booking and not order:
            return self._say("Mujhe samajh nahi aaya. Aap ko kya chahiye?")
        arguments = {
            "customer": _details(text, areas),
            "booking": booking,
            "order_items": [{"product_id": id, "quantity": quantity} for id, quantity in order.items()],
        }
        return LLMReply(tool_calls=[ToolCall("mock-1", "create_draft", arguments)])
