import pytest
from sqlalchemy import func, select

from app.agent import loop, tools
from app.db.models import Product, Service, ToolLog
from app.errors import ApiError
from app.llm.base import LLMReply, ToolCall
from app.services import catalogue
from tests.helpers import at, draft_for, new_chat


def names(items):
    """The items the customer named, without the similar ones."""
    return [item["name"] for item in items if item["exact"]]


def similar(items):
    return [item["name"] for item in items if not item["exact"]]


def test_search_finds_both_items_in_one_message(db):
    text = "AC service karwani hai, aur naya remote bhi chahiye"
    assert names(catalogue.search(db, text)) == ["AC service", "Gree remote"]


def test_search_accepts_local_names_and_small_mistakes(db):
    assert names(catalogue.search(db, "ac ki safaai")) == ["AC service"]
    assert names(catalogue.search(db, "capasitor chahiye", "product")) == ["AC capacitor"]


def test_every_name_finds_its_own_item(db):
    """Also after somebody adds an item whose name is close to another."""
    for row in [*db.scalars(select(Service)), *db.scalars(select(Product))]:
        for name in (row.name, *row.other_names):
            assert row.name in names(catalogue.search(db, f"mujhe {name} chahiye")), name


def test_a_plain_remote_is_the_gree_one(db):
    assert names(catalogue.search(db, "naya remote chahiye")) == ["Gree remote"]
    assert "Haier remote" in names(catalogue.search(db, "Haier ka remote chahiye", "product"))


def test_similar_items_are_suggested_too(db):
    assert "Geyser repair" in similar(catalogue.search(db, "my geyser is not heating"))
    assert similar(catalogue.search(db, "gas refill")) == ["AC gas refill"]
    remotes = similar(catalogue.search(db, "naya remote chahiye"))
    assert {"Haier remote", "Dawlance remote", "Orient remote"} <= set(remotes)
    assert catalogue.search(db, "AC theek nahi hai") == []  # says nothing about what is wrong
    assert catalogue.search(db, "fridge ka compressor chahiye") == []


def test_search_ignores_paused_items(db):
    db.get(Product, 1).active = False
    db.commit()
    found = catalogue.search(db, "remote", "product")
    assert "Gree remote" not in [item["name"] for item in found]


class Script:
    """An AI that gives these replies in order. A dictionary of tools means: call them."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def reply(self, system, messages, tools):
        self.seen.append(messages[-1])
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, str):
            return LLMReply(text=reply)
        return LLMReply(tool_calls=[ToolCall(str(n), name, args) for n, (name, args) in enumerate(reply.items())])


def ask(db, llm, *said, known=()):
    chat = tools.Chat(new_chat(db)["id"], list(said))
    return loop.answer(llm, db, chat, ["Rules"], [{"role": "customer", "text": said[-1]}], list(known))


def use(db, name, args, *said):
    return tools.run(db, tools.Chat(new_chat(db)["id"], list(said)), name, args)[0]


def test_loop_uses_a_tool_and_logs_it(db):
    llm = Script({"search_catalog": {"query": "remote"}}, "Gree remote mil gaya.")
    answer = ask(db, llm, "remote chahiye")
    assert answer.text == "Gree remote mil gaya."
    assert llm.seen[1]["result"]["data"][0]["name"] == "Gree remote"
    assert db.scalars(select(ToolLog.tool)).all() == ["search_catalog"]


def test_loop_always_stops(db):
    with pytest.raises(loop.TooManySteps):
        ask(db, Script({"no_such_tool": {}}), "hi")
    assert db.scalar(select(func.count()).select_from(ToolLog)) == loop.MAX_STEPS


def test_a_made_up_price_never_reaches_the_customer(db):
    llm = Script("AC service Rs 1,999 ki hai.", "Main qeemat check karti hoon.")
    assert ask(db, llm, "AC service kitne ki hai?").text == "Main qeemat check karti hoon."
    assert llm.seen[1]["role"] == "note"
    assert "1,999" not in ask(db, Script("AC service Rs 1,999 ki hai."), "AC service kitne ki hai?").text


def test_real_prices_and_their_sum_are_allowed(db):
    text = "Service Rs 2,500 aur visit fee Rs 500, total Rs 3,000."
    assert ask(db, Script({"get_price": {"kind": "service", "id": 1}}, text), "kitne ki hai?").text == text
    assert ask(db, Script("Total Rs 4,200 hai."), "total?", known=[{"total": 4200}]).text == "Total Rs 4,200 hai."


def test_the_ai_cannot_say_it_confirmed(db):
    assert "confirm" not in ask(db, Script("Aap ki booking confirm ho gayi hai."), "haan confirm").text


def test_no_tool_confirms_or_accepts_a_price():
    def names(schema):
        return set(schema.get("properties", {})).union(*[names(part) for part in schema.get("$defs", {}).values()])

    for tool in tools.descriptions():
        assert "confirm" not in tool["name"]
        assert not names(tool["parameters"]) & {"price", "unit_price", "visit_fee", "discount", "total", "conversation_id"}
        assert tool["parameters"]["additionalProperties"] is False


def test_create_draft_refuses_a_price_from_the_ai(db):
    args = draft_for()
    args["booking"]["price"] = 1
    result = use(db, "create_draft", args, "Ahmed 0300 0000000 House 14, Street 6, Hayatabad Phase 3")
    assert result["error"]["code"] == "invalid_input" and "price" in result["error"]["message"]


def test_create_draft_saves_only_what_the_customer_wrote(db):
    said = "Ahmed. House 14, Street 6, Hayatabad Phase 3. 0300 0000000. Kal 3 baje, do remote"
    result = use(db, "create_draft", draft_for(at(15), items={1: 2}), said)
    assert result["ok"] and result["data"]["total"] == 5400

    for wrong in ({"phone": "0311 1111111"}, {"name": "Bilal"}, {"address": "House 99, Hayatabad"}, {"items": {1: 3}}):
        details = {"start_at": at(15), **wrong}
        result = use(db, "create_draft", draft_for(**details), said)
        assert result["error"]["code"] == "invalid_input", wrong
    result = use(db, "create_draft", draft_for(at(15, day=26)), said)
    assert "date" in result["error"]["message"]


def test_tools_explain_mistakes_to_the_ai(db):
    assert use(db, "get_price", {"kind": "service", "id": 99})["error"]["code"] == "invalid_input"
    assert use(db, "check_slots", {"service_id": 1, "area": "Hayatabad"})["error"]["message"].startswith("date")
    assert use(db, "check_stock", {"product_id": 3, "quantity": 5})["data"] == {"available": False, "stock": 2}
    with pytest.raises(ApiError):
        catalogue.get_price(db, "product", 99)
