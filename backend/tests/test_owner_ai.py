"""The owner's AI: what it can see, what it may prepare, and that it never does anything itself."""

import json
from datetime import date

import pytest

from app.agent import owner_tools
from app.db.models import ToolLog
from app.llm import get_llm
from app.main import app
from app.services import conversations, figures, requests
from tests.helpers import at, confirm, new_chat
from tests.test_agent import Script


def say(text, *suggestions):
    return {"reply_to_owner": {"text": text, "suggestions": list(suggestions)}}


def use(db, name, **args):
    desk = owner_tools.Desk()
    return owner_tools.KIT.run(db, desk, name, args)[0], desk


def prepare(db, *actions):
    return use(db, "prepare_actions", actions=list(actions))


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


def test_preparing_changes_nothing_and_shows_facts(db):
    visit = confirm(db, at(15), items={1: 1})
    result, desk = prepare(db, {"type": "assign", "request_id": visit["id"], "technician_id": 1})
    assert result["ok"]
    [action] = desk.actions
    assert action["title"] == f"Ahmed, Request {visit['reference']}" and action["version"] == visit["version"]
    assert action["detail"] == "AC service, Gree remote" and action["technician"]["id"] == 1
    assert requests.get_request(db, visit["id"]) == visit


def test_what_is_impossible_is_never_prepared(db):
    visit = confirm(db, at(15), items={1: 1})
    order = confirm(db, service_id=None, items={1: 1})
    id = visit["id"]
    for code, *actions in (
        ("technician_busy", {"type": "assign", "request_id": id, "technician_id": 2}),  # off that afternoon
        ("technician_busy", {"type": "assign", "request_id": id}),
        ("not_allowed_now", {"type": "assign", "request_id": order["id"], "technician_id": 1}),
        ("not_allowed_now", {"type": "complete", "request_id": id}),
        ("not_found", {"type": "pack", "request_id": 999}),
        ("invalid_input", {"type": "pack"}),
        ("invalid_input", {"type": "pack", "request_id": id}, {"type": "cancel", "request_id": id}),
        ("not_found", {"type": "reply", "conversation_id": 999, "text": "Hello"}),
        ("invalid_input", {"type": "reply", "conversation_id": 1}),
    ):
        result, desk = prepare(db, *actions)
        assert result["error"]["code"] == code, actions
        assert desk.actions == []


def test_one_technician_never_gets_two_visits_at_once(db):
    first, second = confirm(db, at(9)), confirm(db, at(9))
    both = [{"type": "assign", "request_id": visit["id"], "technician_id": 1} for visit in (first, second)]
    assert prepare(db, *both)[0]["error"]["code"] == "technician_busy"
    both[1]["technician_id"] = 2
    assert prepare(db, *both)[0]["ok"]


def test_the_prepared_button_works_with_the_dashboards_endpoint(client, db):
    visit = confirm(db, at(15))
    action = {"type": "assign", "request_id": visit["id"], "technician_id": 1}
    lines, _ = ask(client, {"prepare_actions": {"actions": [action]}, **say("Button daba dein.", "Kal kaun free hai?")})
    assert lines[0] == {"step": "Preparing it for you"}
    reply = lines[-1]["reply"]
    assert reply["suggestions"] == ["Kal kaun free hai?"]
    [button] = reply["actions"]
    path = f"/api/owner/requests/{button['request_id']}/technician"
    body = {"technician_id": button["technician"]["id"], "version": button["version"]}
    assert client.put(path, json=body).json()["technician"]["id"] == 1
    assert client.put(path, json=body).json()["error"]["code"] == "request_changed"
    assert db.query(ToolLog).one().tool == "prepare_actions"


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
    assert names == {"get_day", "find_requests", "get_request", "list_chats", "read_chat", "get_figures", "prepare_actions"}
