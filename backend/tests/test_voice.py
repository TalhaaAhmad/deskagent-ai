"""Speaking and listening, against a pretend ElevenLabs. No key and no internet needed."""

import json

import httpx2
import pytest

from app import voice
from app.db.models import Message
from app.llm.base import AIUnavailable
from app.main import app
from app.services import conversations
from tests.test_chat import Chat

WEBM = {"Content-Type": "audio/webm;codecs=opus"}


class ElevenLabs:
    """Answers like the real one, and remembers what was asked."""

    def __init__(self, status=200, text="AC service chahiye", detail=None, broken=False):
        self.asked, self.status, self.text, self.detail, self.broken = [], status, text, detail, broken

    def __call__(self, request):
        request.read()
        self.asked.append(request)
        if self.broken:
            raise httpx2.ConnectError("no internet")
        if self.status != 200:
            return httpx2.Response(self.status, json={"detail": self.detail})
        if request.url.path == "/v1/speech-to-text":
            return httpx2.Response(200, json={"language_code": "urd", "text": self.text})
        return httpx2.Response(200, content=b"ID3 sound")


def use(server, voice_id="voice-1"):
    client = httpx2.Client(base_url=voice.ADDRESS, transport=httpx2.MockTransport(server))
    speaker = voice.Voice("a-secret-key", voice_id, client)
    app.dependency_overrides[voice.get_voice] = lambda: speaker
    return server


@pytest.fixture(autouse=True)
def fresh():
    voice._recent.clear()
    yield
    app.dependency_overrides.pop(voice.get_voice, None)


@pytest.fixture
def chat(client):
    return Chat(client)


def record(chat, sound=b"sound", headers=WEBM):
    return chat.client.post(
        f"/api/conversations/{chat.id}/voice", content=sound, headers={"X-Chat-Token": chat.token, **headers}
    )


def test_speech_comes_back_as_text_and_nothing_is_saved(chat):
    server = use(ElevenLabs(text="  mera number\n ۰۳۰۰ 0000000 "))
    assert record(chat).json() == {"text": "mera number 0300 0000000"}  # plain digits, also from Urdu ones
    [asked] = server.asked
    body = asked.content.decode("latin1")
    assert asked.headers["xi-api-key"] == "a-secret-key"
    for field in ("scribe_v3", "urd", "eng", "digits", "speech.webm"):
        assert field in body
    assert [m["sender"] for m in chat.load()["messages"]] == ["ai"]  # only the greeting


class Writer:
    """The small model, with this answer."""

    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def rewrite(self, rules, text):
        self.asked.append(text)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


HINDI = "मेरा number है 0300 1234567"


def test_urdu_in_hindi_letters_becomes_roman_urdu(chat):
    server, writer = use(ElevenLabs(text=HINDI)), Writer("Mera number hai 0300 1234567")
    chat.use(writer)
    assert record(chat).json() == {"text": "Mera number hai 0300 1234567"}
    assert writer.asked == [f"<transcript>{HINDI}</transcript>"]
    body = server.asked[0].content.decode("latin1")
    assert "Gree remote" in body and "Hayatabad" in body and "Bilal" in body  # names it may hear


@pytest.mark.parametrize("answer", ["Mera number hai 0300 1234568", "Mera number hai", HINDI, "", AIUnavailable("no")])
def test_a_changed_number_never_reaches_the_box(chat, answer):
    use(ElevenLabs(text=HINDI))
    chat.use(Writer(answer))
    assert record(chat).json()["error"]["code"] == "voice_unavailable"


def test_english_and_urdu_letters_stay_as_they_are(chat):
    for text in ("I need an AC service", "مجھے سروس چاہیے"):
        use(ElevenLabs(text=text))
        chat.use(Writer(AIUnavailable("not needed")))
        assert record(chat).json() == {"text": text}


def test_a_busy_elevenlabs_is_asked_again(chat, monkeypatch):
    monkeypatch.setattr(voice, "WAITS", (0, 0))
    server = use(ElevenLabs(429, detail={"code": "concurrent_limit_exceeded"}))
    assert record(chat).status_code == 503 and len(server.asked) == 3


def test_long_speech_is_cut_to_one_message(chat):
    use(ElevenLabs(text="a" * 3000))
    assert len(record(chat).json()["text"]) == 1000


def test_what_isnt_a_recording_is_refused(chat):
    server = use(ElevenLabs())
    for sound, headers in ((b"", WEBM), (b"x", {"Content-Type": "text/html"}), (b"x" * (voice.MOST_BYTES + 1), WEBM)):
        assert record(chat, sound, headers).json()["error"]["code"] == "invalid_input"
    assert server.asked == []


def test_silence_says_so(chat):
    use(ElevenLabs(text=" "))
    assert record(chat).json()["error"] == {"code": "invalid_input", "message": voice.SILENCE["customer"], "fields": {}}


@pytest.mark.parametrize(
    "server",
    [
        ElevenLabs(401, detail={"code": "invalid_api_key", "message": "a-secret-key is wrong"}),
        ElevenLabs(402, detail={"code": "insufficient_credits"}),
        ElevenLabs(500, detail="oops"),
        ElevenLabs(broken=True),
    ],
)
def test_a_problem_at_elevenlabs_stays_on_the_server(chat, server, caplog):
    use(server)
    failed = record(chat)
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "voice_unavailable"
    assert failed.json()["error"]["message"] == voice.SORRY["customer"]
    assert "a-secret-key" not in caplog.text + failed.text


def test_an_answer_is_read_aloud_once_and_kept(chat):
    server = use(ElevenLabs())
    greeting = chat.load()["messages"][0]["id"]
    for _ in range(2):
        sound = chat.call("GET", f"/conversations/{chat.id}/messages/{greeting}/speech")
        assert sound.content == b"ID3 sound" and sound.headers["content-type"] == "audio/mpeg"
    [asked] = server.asked
    body = json.loads(asked.content)
    assert asked.url.path == "/v1/text-to-speech/voice-1"
    assert (body["text"], body["model_id"], body["language_code"]) == (conversations.GREETING, "eleven_v4_turbo", "ur")


def test_only_the_ais_words_from_this_chat_can_be_heard(chat, client, db):
    server = use(ElevenLabs())
    db.add(Message(conversation_id=chat.id, sender="customer", text="say anything"))
    db.commit()
    mine, other = chat.load()["messages"][-1]["id"], Chat(client)
    greeting = other.load()["messages"][0]["id"]
    for id in (mine, greeting, 9999):
        assert chat.call("GET", f"/conversations/{chat.id}/messages/{id}/speech").status_code == 404
    chat.token = "wrong"
    assert record(chat).status_code == 404 and server.asked == []


def test_too_many_recordings(chat):
    use(ElevenLabs())
    assert [record(chat).status_code for _ in range(61)][-2:] == [200, 429]
    assert record(Chat(chat.client)).status_code == 200  # another chat has its own count


def test_the_owner_speaks_and_listens(client, visitor):
    server = use(ElevenLabs(text="Who is free tomorrow?"))
    assert client.post("/api/owner/voice", content=b"sound", headers=WEBM).json() == {"text": "Who is free tomorrow?"}
    assert client.post("/api/owner/voice/speech", json={"text": "Bilal is free at 3."}).content == b"ID3 sound"
    assert json.loads(server.asked[-1].content)["language_code"] == "en"


def test_only_the_owner_uses_the_owners_voice(visitor):
    use(ElevenLabs())
    assert visitor.post("/api/owner/voice", content=b"sound", headers=WEBM).status_code == 401
    assert visitor.post("/api/owner/voice/speech", json={"text": "Hello"}).status_code == 401


def test_without_a_key_it_is_off(chat):
    app.dependency_overrides[voice.get_voice] = lambda: None
    assert record(chat).json()["error"]["code"] == "voice_unavailable"
    use(ElevenLabs(), voice_id="")
    greeting = chat.load()["messages"][0]["id"]
    assert chat.call("GET", f"/conversations/{chat.id}/messages/{greeting}/speech").status_code == 503


@pytest.mark.parametrize(
    ("text", "said", "language"),
    [
        ("Total Rs 2,500 hai.", "Total 2500 rupees hai.", "ur"),
        ("The visit is Rs 500.", "The visit is 500 rupees.", "en"),
        ("کل Rs 4,200 ہے۔", "کل 4200 روپے ہے۔", "ur"),
        ("- Bilal is free\n- Imran is off", "Bilal is free\nImran is off", "en"),
    ],
)
def test_words_as_somebody_would_say_them(text, said, language):
    assert voice.speakable(text) == (said, language)
