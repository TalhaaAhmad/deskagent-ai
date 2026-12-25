"""The owner's chats, together with the customer who is on the other side."""

import pytest

from app.agent import danger
from tests.helpers import at
from tests.test_agent import Script
from tests.test_chat import DETAILS, FIRST, Chat


class Owner:
    def __init__(self, client):
        self.client = client

    def list(self):
        return self.client.get("/api/owner/conversations").json()

    def open(self, chat, after=0):
        return self.client.get(f"/api/owner/conversations/{chat.id}?after={after}").json()

    def do(self, chat, action, **body):
        return self.client.post(f"/api/owner/conversations/{chat.id}/{action}", json=body or None)


@pytest.fixture
def owner(client):
    return Owner(client)


def test_waiting_chats_come_first_and_danger_on_top(client, owner):
    Chat(client)  # only opened the website, so it isn't listed
    quiet, asked, smoke = Chat(client), Chat(client), Chat(client)
    quiet.send(FIRST)
    asked.send("Bhai koi hai?")
    asked.call("POST", f"/conversations/{asked.id}/handover")
    smoke.send("AC se dhuan nikal raha hai")
    quiet.send(DETAILS)  # the newest message, but nobody needs to answer it

    found = owner.list()
    assert [chat["id"] for chat in found["items"]] == [smoke.id, asked.id, quiet.id]
    assert (found["total"], found["waiting"]) == (3, 2)
    first, _, last = found["items"]
    assert first["handover_reason"] == "danger" and first["last_message"] == "AC se dhuan nikal raha hai"
    assert first["waiting_since"] and first["customer_name"] is None
    assert last["status"] == "ai" and last["customer_name"] == "Ahmed" and last["waiting_since"] is None


def test_a_whole_handover(client, owner):
    chat = Chat(client)
    chat.send("AC se jalne ki boo aa rahi hai")
    assert owner.do(chat, "messages", text="Salam").json()["error"]["code"] == "not_allowed_now"

    assert owner.do(chat, "take-over").json()["status"] == "person"
    assert owner.do(chat, "take-over").status_code == 200  # twice is fine
    sent = owner.do(chat, "messages", text="  Kya dhuan nazar aa raha hai?  ")
    assert sent.status_code == 201 and sent.json()["text"] == "Kya dhuan nazar aa raha hai?"

    script = Script("Ji, main madad karta hoon.")
    chat.use(script)
    assert chat.send("Nahi, breaker band kar diya").json()["message"] is None
    assert script.seen == []  # the AI is silent
    loaded = chat.load()
    assert loaded["state"] == "handed_over"
    assert [m["sender"] for m in loaded["messages"]] == ["ai", "customer", "ai", "person", "customer"]
    assert loaded["messages"][2]["text"] == danger.MESSAGE

    back = owner.do(chat, "give-back").json()
    assert back["status"] == "ai" and back["handover_reason"] is None
    assert owner.do(chat, "give-back").json()["error"]["code"] == "not_allowed_now"
    assert chat.load()["state"] == "collecting"
    assert chat.send("Shukriya").json()["message"]["text"] == "Ji, main madad karta hoon."


def test_the_customer_goes_on_where_they_were(client, owner):
    chat = Chat(client)
    draft = chat.ready()
    owner.do(chat, "take-over")  # nobody asked, but the owner may step in at any time
    assert chat.load()["state"] == "handed_over"
    assert chat.confirm(draft).json()["error"]["code"] == "not_allowed_now"
    owner.do(chat, "give-back")
    loaded = chat.load()
    assert loaded["state"] == "reviewing" and loaded["draft"] == draft
    assert chat.confirm(draft).status_code == 200
    assert owner.list()["items"][0]["status"] == "finished"


def test_one_chat_shows_the_customer_and_their_requests(client, owner):
    before, now = Chat(client), Chat(client)
    before.confirm(before.ready())
    now.ready(at(9))  # the same phone number, and not confirmed yet
    opened = owner.open(now)
    assert opened["customer"]["phone"] == "03000000000"
    assert [request["summary"] for request in opened["requests"]] == ["AC service, Gree remote"]
    newest = opened["messages"][-1]["id"]
    assert owner.open(now, after=newest)["messages"] == []


def test_unknown_chats_and_empty_replies(client, owner):
    chat = Chat(client)
    for path in ("take-over", "give-back"):
        assert client.post(f"/api/owner/conversations/999/{path}").status_code == 404
    assert client.get("/api/owner/conversations/999").status_code == 404
    assert client.post("/api/owner/conversations/999/messages", json={"text": "x"}).status_code == 404
    assert owner.do(chat, "messages", text="   ").json()["error"]["code"] == "invalid_input"
