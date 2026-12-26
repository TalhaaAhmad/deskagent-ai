"""The owner's AI: what it can see, what it may prepare, and that it never does anything itself."""

import json
from datetime import date

import pytest

from app.agent import owner, owner_tools
from app.db.models import ToolLog
from app.llm import get_llm
from app.main import app
from app.services import conversations, figures, requests
from tests.helpers import at, confirm, new_chat
from tests.test_agent import Script


def say(text, *suggestions, **more):
    return {"reply_to_owner": {"text": text, "suggestions": list(suggestions), **more}}


def ask(client, *replies, messages=None):
    script = Script(*replies)
    app.dependency_overrides[get_llm] = lambda: script
    body = {"messages": messages or [{"sender": "owner", "text": "Kya haal hai?"}]}
    response = client.post("/api/owner/assistant/live", json=body)
    return [json.loads(line) for line in response.text.splitlines()], script


def test_a_day_says_who_is_free_when(db):
    visit = confirm(db, at(9))
    requests.assign(db, visit["id"], 1, visit["version"])
    waiting = confirm(db, at(9))
    thursday = owner_tools.day(db, date(2026, 12, 24))
    people = {person["id"]: person for person in thursday["technicians"]}
    assert people[1]["free"] == ["10:30-18:00"] and people[1]["visits"] == 1
    assert people[2]["free"] == ["09:00-13:00"]  # off after 1 pm
    open_visit = next(v for v in thursday["visits"] if v["id"] == waiting["id"])
    assert [person["id"] for person in open_visit["can_take_it"]] == [2, 3]
    assert all(not person["free"] for person in owner_tools.day(db, date(2026, 12, 25))["technicians"])


def test_the_figures_leave_out_cancelled_requests(db):
    confirm(db, at(9), items={1: 2})
    gone = confirm(db, at(12))
    requests.set_status(db, gone["id"], "cancelled", gone["version"])
    found = figures.between(db, date(2026, 12, 21), date(2026, 12, 23))
    assert found["sales"] == {"requests": 1, "total": 5400} and found["cancelled"] == {"requests": 1, "total": 3000}
    assert found["best_services"] == [{"name": "AC service", "visits": 1, "total": 3000}]
    assert found["best_products"] == [{"name": "Gree remote", "sold": 2, "total": 2400}]
    assert figures.between(db, date(2026, 12, 1), date(2026, 12, 2))["sales"] == {"requests": 0, "total": 0}


@pytest.mark.parametrize("claim", ["I've assigned Ali to it.", "I have cancelled 2401.", "Main ne Ali ko assign kar diya hai."])
def test_the_ai_cannot_say_it_did_something(client, claim):
    lines, script = ask(client, say(claim), say("The button will do it."))
    assert lines[-1]["reply"]["text"] == "The button will do it."
    assert "only prepared" in script.seen[1]["result"]["error"]["message"]


def test_a_made_up_amount_never_reaches_the_owner(client):
    assert "9,999" not in ask(client, say("You sold Rs 9,999."))[0][-1]["reply"]["text"]


def test_the_ai_knows_today_the_team_and_what_was_pressed(client, db):
    chat = new_chat(db)["id"]
    db.execute(conversations.insert(conversations.Message).values(conversation_id=chat, sender="customer", text="jal raha"))
    conversations.hand_over(db, chat, "danger", "A burning smell.")
    messages = [
        {"sender": "owner", "text": "Assign karo"},
        {"sender": "ai", "text": "Button daba dein."},
        {"sender": "app", "text": "The owner pressed it. It worked."},
        {"sender": "owner", "text": "Ab?"},
    ]
    _, script = ask(client, say("Sab theek."), messages=messages)
    _rules, known, now = script.system
    assert "TECHNICIANS" in known and "Gree remote" in known
    assert "A burning smell." in now and "Thursday is 2026-12-24" in now


def test_only_the_owner_can_ask(visitor):
    body = {"messages": [{"sender": "owner", "text": "Hello"}]}
    assert visitor.post("/api/owner/assistant/live", json=body).status_code == 401


def test_no_tool_of_the_owners_ai_changes_anything():
    names = set(owner_tools.TOOLS)
    looks = {"get_day", "find_requests", "get_request", "list_chats", "read_chat", "get_figures"}
    assert names == looks | {"get_setup", "get_schedule", "find_times", "prepare_plan"}


def test_after_the_owners_yes_the_ai_may_say_that_it_is_done(client):
    messages = [
        {"sender": "owner", "text": "Send Usman"},
        {"sender": "ai", "text": "This sends Usman."},
        {"sender": "app", "text": f"{owner.DONE}: Send Usman to Rabia"},
    ]
    assert ask(client, say("I've assigned Usman."), messages=messages)[0][-1]["reply"]["text"] == "I've assigned Usman."


@pytest.mark.parametrize("claim", ["Done: Bilal now has Sara's visit.", "It's done.", "Ho gaya, Bilal jayenge."])
def test_an_earlier_yes_doesnt_count_for_the_same_request_again(client, claim):
    """The visit may have changed since, so the AI has to look again instead of trusting the conversation."""
    asked = {"sender": "owner", "text": "Send Bilal to Sara's visit"}
    messages = [
        asked,
        {"sender": "ai", "text": "This gives Sara's visit to Bilal."},
        {"sender": "app", "text": f"{owner.DONE}: Send Bilal to Sara"},
        asked,
    ]
    lines, script = ask(client, say(claim), say("Sara's visit has nobody now."), messages=messages)
    assert lines[-1]["reply"]["text"] == "Sara's visit has nobody now."
    assert "Look up how it is now" in script.seen[1]["result"]["error"]["message"]


def test_the_ai_knows_what_the_owner_looks_at(client, db):
    script = Script(say("Theek hai."))
    app.dependency_overrides[get_llm] = lambda: script
    body = {"messages": [{"sender": "owner", "text": "Book this"}], "page": {"name": "chats", "id": 11}}
    client.post("/api/owner/assistant/live", json=body)
    assert "The owner is looking at the Chats page, with the chat with the id 11 open." in script.system[-1]


# What the owner sees under the answer: the AI chooses it, and the server fills it in


def shown(client, **show):
    lines, _ = ask(client, say("Dekhein.", **show))
    return lines[-1]["reply"]["card"]


def test_the_team_card_shows_a_day_and_who_can_take_the_open_visits(client, db):
    mine = confirm(db, at(9))
    requests.assign(db, mine["id"], 1, mine["version"])
    waiting = confirm(db, at(15))
    team = shown(client, show="team", day="2026-12-24")["team"]
    people = {person["name"]: person["parts"] for person in team["people"]}
    assert (team["opens_at"], team["closes_at"]) == (at(9), at(18))
    assert people["Bilal"] == [
        {"start_at": at(9), "end_at": at(10, 30), "visit": "AC service"},
        {"start_at": at(10, 30), "end_at": at(18), "visit": None},
    ]
    assert people["Imran"] == [{"start_at": at(9), "end_at": at(13), "visit": None}]
    [visit] = team["to_assign"]
    assert visit["id"] == waiting["id"] and [person["name"] for person in visit["free"]] == ["Bilal", "Usman"]


def test_the_other_cards_come_from_the_database(client, db):
    order = confirm(db, service_id=None, items={1: 2})
    assert [row["id"] for row in shown(client, show="orders")["orders"]] == [order["id"]]
    assert [p["stock"] for p in shown(client, show="stock", ids=[2, 1])["stock"]] == [14, 4]
    assert shown(client, show="requests", ids=[order["id"], 999])["requests"][0]["reference"] == order["reference"]
    figures = shown(client, show="figures", first="2026-12-21", last="2026-12-23")["figures"]
    assert figures["sales"] == {"requests": 1, "total": 2400} and figures["best_products"][0]["sold"] == 2
    assert shown(client) is None


@pytest.mark.parametrize("wrong", [{"show": "team"}, {"show": "figures"}, {"show": "stock", "ids": [999]}, {"show": "requests"}])
def test_a_card_that_cannot_be_filled_is_sent_back(client, wrong):
    lines, script = ask(client, say("Dekhein.", **wrong), say("Theek hai."))
    assert lines[-1]["reply"]["text"] == "Theek hai." and "Nobody saw this reply" in script.seen[-1]["result"]["error"]["message"]
