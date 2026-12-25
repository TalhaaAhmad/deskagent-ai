"""The AI's tools and its loop, with a scripted AI."""

import pytest
from sqlalchemy import func, select

from app.agent import loop, tools
from app.db.models import Product, ToolLog
from app.llm.base import LLMReply, ToolCall
from app.services import catalogue, guide, reference
from tests.helpers import at, draft_for, new_chat


def test_the_mock_ai_knows_every_item_by_all_its_names(db):
    """Also after somebody adds an item whose name is close to another."""
    known = reference.get(db)
    items = [*known.services, *known.products]
    for item in items:
        for name in (item["name"], *item["also"]):
            assert item["name"] in [found["name"] for found in catalogue.named(items, f"mujhe {name} chahiye")], name
    assert [item["name"] for item in catalogue.named(items, "capasitor chahiye")] == ["AC capacitor"]
    assert catalogue.named(items, "AC theek nahi hai") == []


def test_the_ai_knows_only_active_items_with_their_price(db):
    db.get(Product, 1).active = False
    db.get(Product, 2).price = 1350
    db.commit()
    products = {product["id"]: product for product in reference.get(db).products}
    assert 1 not in products and products[2]["price"] == 1350


def test_the_help_guide_finds_the_closest_answers(db):
    def first(query):
        return guide.search(db, query)[0]["question"]

    assert "not cooling" in first("AC cooling problem")
    assert "leaking" in first("water leak from AC")
    assert "pay" in first("payment")
    assert "warranty" in first("guarantee or warranty after repair")
    assert guide.search(db, "aeroplane tickets") == []


class Script:
    """An AI that gives these replies in order. A dictionary of tools means: call them. Words are its reply."""

    def __init__(self, *replies):
        self.replies, self.seen, self.system = list(replies), [], None

    def reply(self, system, messages, tools):
        self.seen.append(messages[-1])
        self.system = system
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, str):
            return LLMReply(text=reply)
        return LLMReply(tool_calls=[ToolCall(str(n), name, args) for n, (name, args) in enumerate(reply.items())])


def say(text, show="nothing", *suggestions, **more):
    return {"reply_to_customer": {"text": text, "show": show, "suggestions": list(suggestions), **more}}


def ask(db, llm, *said, known=(), facts=()):
    chat = tools.Chat(new_chat(db)["id"], list(said), facts=set(facts))
    logs = []
    answer, _ = loop.answer(llm, db, chat, ["Rules"], [{"role": "customer", "text": said[-1]}], list(known), logs)
    return answer.text, logs


def use(db, name, args, *said):
    return tools.KIT.run(db, tools.Chat(new_chat(db)["id"], list(said)), name, args)[0]


def test_loop_uses_a_tool_and_logs_it(db):
    llm = Script({"search_help": {"query": "warranty"}}, say("30 din ki warranty hai."))
    text, logs = ask(db, llm, "warranty hai?")
    assert text == "30 din ki warranty hai."
    assert "30 day" in llm.seen[1]["result"]["data"][0]["answer"]
    assert [log.tool for log in logs] == ["search_help"]


def test_loop_always_stops(db):
    logs = []
    with pytest.raises(loop.TooManySteps):
        chat = tools.Chat(new_chat(db)["id"], ["hi"])
        loop.answer(Script({"no_such_tool": {}}), db, chat, ["Rules"], [{"role": "customer", "text": "hi"}], [], logs)
    assert len(logs) == loop.MAX_STEPS


def test_the_ai_reads_a_result_before_it_answers(db):
    """A reply next to a lookup is a guess. A reply next to a saved draft is fine, and saves a wait."""
    guess = {"quote": {"service_ids": [1]}, **say("Main check karti hoon.")}
    llm = Script(guess, say("AC service Rs 3,000."))
    assert ask(db, llm, "kitne ki hai?")[0] == "AC service Rs 3,000."
    assert "other tools first" in llm.seen[1]["result"]["error"]["message"]

    saved = {"create_draft": draft_for(name=None, phone=None, address=None), **say("Naam aur number?")}
    llm = Script(saved, "Not needed")
    assert ask(db, llm, "AC service karwani hai, Hayatabad Phase 3")[0] == "Naam aur number?"
    assert len(llm.seen) == 1


def test_a_failed_draft_is_never_hidden_by_the_reply(db):
    wrong = {"create_draft": draft_for(service_id=99), **say("Ho gaya, naam batayein.")}
    assert ask(db, Script(wrong, say("Ye service nahi hai.")), "kuch")[0] == "Ye service nahi hai."


def test_a_made_up_price_never_reaches_the_customer(db):
    llm = Script(say("AC service Rs 1,999 ki hai."), say("Main qeemat check karti hoon."))
    assert ask(db, llm, "AC service kitne ki hai?")[0] == "Main qeemat check karti hoon."
    assert "1999" in llm.seen[1]["result"]["error"]["message"]
    assert "1,999" not in ask(db, Script("AC service Rs 1,999 ki hai."), "AC service kitne ki hai?")[0]


def test_real_prices_and_totals_are_allowed(db):
    known = reference.get(db)
    text = "Service Rs 2,500 aur visit fee Rs 500, total Rs 3,000."
    assert ask(db, Script(say(text)), "kitne ki hai?", known=[known.services])[0] == text
    assert ask(db, Script(say("Total Rs 4,200 hai.")), "total?", known=[{"total": 4200}])[0] == "Total Rs 4,200 hai."


def test_the_ai_never_adds_up_by_itself(db):
    """3,700 is a service and a remote without the visit fee: two real prices, and still a wrong total."""
    known = reference.get(db)
    assert "3,700" not in ask(db, Script(say("Total Rs 3,700.")), "total?", known=[known.services, known.products])[0]
    quote = {"quote": {"service_ids": [1], "order_items": [{"product_id": 1, "quantity": 2}]}}
    assert ask(db, Script(quote, say("Total Rs 5,400.")), "dono kitne ke?")[0] == "Total Rs 5,400."


@pytest.mark.parametrize(
    ("claim", "fact"),
    [
        ("Aap ki booking confirm ho gayi hai.", "confirmed"),
        ("Booking cancel ho gayi.", "cancelled"),
        ("Maine booking cancel kar di hai.", "cancelled"),
        ("Your booking has been cancelled.", "cancelled"),
        ("Waqt badal gaya hai.", "moved"),
        ("Aap ka time badal diya hai.", "moved"),
        ("Your visit has been rescheduled.", "moved"),
    ],
)
def test_the_ai_cannot_say_something_happened_when_it_did_not(db, claim, fact):
    assert ask(db, Script(say(claim)), "haan")[0] == tools.KIT.sorry
    assert ask(db, Script(say(claim)), "haan", facts=[fact])[0] == claim


@pytest.mark.parametrize("question", ["Booking cancel kar dein?", "Waqt badal dein?", "Ye cancel kar diya jayega."])
def test_the_ai_can_ask_before_it_happens(db, question):
    assert ask(db, Script(say(question)), "hmm")[0] == question


@pytest.mark.parametrize("show", ["summary", "times", "details_form", "change", "products", "services", "booking"])
def test_the_ai_cannot_show_what_is_not_there(db, show):
    llm = Script(say("Dekhein.", show), say("Aap ko kya chahiye?"))
    assert ask(db, llm, "hi")[0] == "Aap ko kya chahiye?"
    assert not llm.seen[1]["result"]["ok"]


def test_the_ai_hears_every_free_time_not_only_the_buttons(db):
    """The buttons are one visit apart, so 10:00 has no button. It is still free."""
    chat = tools.Chat(new_chat(db)["id"], [])
    result, _ = tools.KIT.run(db, chat, "check_slots", {"service_id": 1, "area": "Hayatabad", "date": "2026-12-26"})
    saturday = result["data"][0]
    assert saturday["weekday"] == "Saturday" and saturday["free_starts"][:4] == ["09:00", "09:30", "10:00", "10:30"]
    assert [slot["start_at"] for slot in chat.days[0]["slots"]][:2] == [at(9, day=26), at(10, 30, day=26)]


def test_a_draft_without_a_time_brings_the_free_times(db):
    said = "Ahmed. House 14, Street 6, Hayatabad Phase 3. 0300 0000000"
    ready = use(db, "create_draft", draft_for(), said)["data"]
    assert ready["free_times"][0]["free_starts"][0] == "13:30"
    assert "free_times" not in use(db, "create_draft", draft_for(at(15)), said)["data"]
    first = use(db, "create_draft", {"booking": {"service_id": 1}}, "AC service")["data"]  # before any address
    assert first["free_times"][0]["free_starts"] and "address" in first["missing"]


def test_a_taken_time_saves_the_rest_and_brings_the_free_ones(db):
    said = "Ahmed. House 14, Street 6, Hayatabad Phase 3. 0300 0000000. Kal shaam 5 baje"
    chat = tools.Chat(new_chat(db)["id"], [said])
    result, _ = tools.KIT.run(db, chat, "create_draft", draft_for(at(17)))  # too late in the day
    assert result["error"]["code"] == "slot_taken" and result["data"]["free_times"][0]["date"] == "2026-12-24"
    assert chat.draft["missing"] == ["start_at"] and chat.draft["customer"]["name"] == "Ahmed"


def test_a_reply_never_has_hindi_letters(db):
    assert ask(db, Script(say("Button dab\u093e dein.")), "ok")[0] == "Button daba dein."
    assert ask(db, Script(say("\u0920\u0940\u0915 hai."), say("Theek hai.")), "ok")[0] == "Theek hai."


def test_no_tool_confirms_or_accepts_a_price():
    def names(schema):
        return set(schema.get("properties", {})).union(*[names(part) for part in schema.get("$defs", {}).values()])

    for tool in tools.KIT.descriptions():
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
    assert use(db, "quote", {"service_ids": [99]})["error"]["code"] == "invalid_input"
    assert use(db, "quote", {"order_items": [{"product_id": 3, "quantity": 5}]})["error"]["code"] == "out_of_stock"
    assert use(db, "check_slots", {"service_id": 1, "area": "Hayatabad"})["error"]["message"].startswith("date")
    assert db.scalar(select(func.count()).select_from(ToolLog)) == 0  # the caller saves the log with the reply
