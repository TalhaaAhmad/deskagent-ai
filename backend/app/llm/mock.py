"""A pretend AI that needs no key. It follows one script: find the item, save the draft, ask for what is missing.

It understands details written like this: Ahmed. House 14, Street 6, Hayatabad. 0300 0000000
"""

import json
import re

from app.llm.base import LLMReply, ToolCall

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
    def reply(self, system: list[str], messages: list[dict], tools: list[dict]) -> LLMReply:
        last = messages[-1]
        if last["role"] == "customer":
            return LLMReply(tool_calls=[ToolCall("mock-1", "search_catalog", {"query": last["text"]})])
        if last["role"] == "tool" and last["name"] == "search_catalog":
            return self._save(system[-1], messages, last["result"]["data"])
        if last["role"] == "tool" and last["result"]["ok"]:
            missing = last["result"]["data"]["missing"]
            return LLMReply(text="[Mock AI] " + (ASK[missing[0]] if missing else "Parchi check karke Confirm dabayein."))
        problem = last["result"]["error"]["message"] if last["role"] == "tool" else ""
        return LLMReply(text=f"[Mock AI] {problem or 'Dobara bata dein.'}")

    def _save(self, now: str, messages: list[dict], found: list[dict]) -> LLMReply:
        draft = json.loads(now.split("CURRENT DRAFT: ")[-1]) or {"customer": {}, "booking": None, "order_items": []}
        areas = re.search(r"only these areas: (.*)\.", now).group(1).split(", ")
        text = next(m["text"] for m in reversed(messages) if m["role"] == "customer")
        booking = draft["booking"] and {key: draft["booking"][key] for key in ("service_id", "start_at", "problem")}
        items = {item["product_id"]: item["quantity"] for item in draft["order_items"]}
        for item in (item for item in found if item["exact"]):
            if item["kind"] == "service":
                booking = {"service_id": item["id"], "start_at": None, "problem": ""}
            else:
                items[item["id"]] = 1
        if not booking and not items:
            return LLMReply(text="[Mock AI] Mujhe samajh nahi aaya. Aap ko kya chahiye?")
        arguments = {
            "customer": _details(text, areas),
            "booking": booking,
            "order_items": [{"product_id": id, "quantity": quantity} for id, quantity in items.items()],
        }
        return LLMReply(tool_calls=[ToolCall("mock-2", "create_draft", arguments)])
