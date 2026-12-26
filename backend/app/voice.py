"""Speech to text and text to speech, through ElevenLabs. The key never leaves the server, and no recording is kept.

Without ELEVENLABS_API_KEY nothing here runs, and the website shows no microphone and no speaker.
"""

import logging
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import cache, lru_cache
from threading import Lock
from typing import Literal

import httpx2

from app.agent import phrases
from app.config import settings
from app.errors import ApiError

log = logging.getLogger("deskagent")

ADDRESS = "https://api.elevenlabs.io"
HEARS, SPEAKS = "scribe_v3", "eleven_v4_turbo"  # the quick voice model that knows Urdu
SECONDS = 30
KINDS = {"audio/webm": "webm", "audio/mp4": "m4a", "audio/ogg": "ogg"}  # what browsers record
MOST_BYTES = 3_000_000  # a minute of speech is less than half of it
KEPT = 100  # spoken answers in memory, so listening twice costs nothing

Who = Literal["customer", "owner"]
SORRY = {
    "customer": "Awaaz abhi kaam nahi kar rahi. Likh kar bhej dein.",
    "owner": "Voice isn't working now. Please write instead.",
}
SILENCE = {
    "customer": "Kuch sunai nahi diya. Dobara bolein, ya likh dein.",
    "owner": "I heard nothing. Please say it again, or write it.",
}
SLOW_DOWN = {
    "customer": "Bohat zyada recordings. Thori der baad koshish karein, ya likh dein.",
    "owner": "Too many recordings. Try again later, or write it.",
}


@dataclass(frozen=True)
class Recording:
    sound: bytes
    kind: str


class VoiceUnavailable(Exception):
    """The words say what to look at. They are for the log, not for the browser."""


def _why(response: httpx2.Response) -> str:
    """Only the provider's code. Its sentences could repeat something private."""
    try:
        detail = response.json()["detail"]
        code = str(detail.get("code") or detail.get("status") or "")
    except (ValueError, KeyError, TypeError, AttributeError):
        code = ""
    return f"ElevenLabs answered with status {response.status_code} {code}".strip()


class Voice:
    def __init__(self, key: str, voice_id: str, client: httpx2.Client | None = None):
        self.voice_id = voice_id
        self.client = client or httpx2.Client(base_url=ADDRESS, timeout=SECONDS)
        self.client.headers["xi-api-key"] = key
        self._spoken = lru_cache(maxsize=KEPT)(self._speak)

    def _ask(self, path: str, **request) -> httpx2.Response:
        try:
            response = self.client.post(path, **request)
        except httpx2.HTTPError as problem:
            raise VoiceUnavailable(f"No answer from ElevenLabs: {type(problem).__name__}") from None
        if response.status_code != 200:
            raise VoiceUnavailable(_why(response))
        return response

    def write_down(self, recording: Recording) -> str:
        """What was said. Urdu is named first, so it isn't written with Hindi letters."""
        fields = {
            "model_id": HEARS,
            "language_code": "urd",
            "secondary_language_codes": ["eng"],
            "numbers_format": "digits",  # for phone numbers and addresses
            "tag_audio_events": "false",
            "timestamps_granularity": "none",
        }
        file = {"file": (f"speech.{KINDS[recording.kind]}", recording.sound, recording.kind)}
        found = self._ask("/v1/speech-to-text", data=fields, files=file).json()
        return plain_digits(" ".join(str(found.get("text") or "").split()))[: settings.max_message_chars]

    def read_aloud(self, text: str) -> bytes:
        """An MP3."""
        return self._spoken(*speakable(text))

    def _speak(self, text: str, language: str) -> bytes:
        body = {"text": text, "model_id": SPEAKS, "language_code": language}
        path = f"/v1/text-to-speech/{self.voice_id}"
        return self._ask(path, params={"output_format": "mp3_44100_64"}, json=body).content


def plain_digits(text: str) -> str:
    """ "۰۳۰۰" -> "0300", because phone numbers and prices are compared as plain digits."""
    return "".join(str(int(letter)) if letter.isdecimal() else letter for letter in text)


MONEY = re.compile(r"\bRs\.?\s*(\d[\d,]*)", re.IGNORECASE)


def speakable(text: str) -> tuple[str, str]:
    """The words as somebody would say them, and their language. "Rs 2,500" -> "2500 rupees"."""
    tongue = phrases.language([text])
    rupees = "روپے" if tongue == "ur" else "rupees"
    text = MONEY.sub(lambda found: f"{found[1].replace(',', '')} {rupees}", text)
    text = re.sub(r"^\s*-\s+", "", text, flags=re.MULTILINE)
    return text.strip(), "en" if tongue == "en" else "ur"


# Asking for it


def available() -> dict:
    """For the website: which buttons work."""
    has_key = bool(settings.voice_key)
    return {"listen": has_key, "speak": has_key and bool(settings.voice_id)}


@cache
def _connection() -> Voice:
    return Voice(settings.voice_key, settings.voice_id)  # one client, so its connections are used again


def get_voice() -> Voice | None:
    return _connection() if settings.voice_key else None


_recent: dict[str, deque] = defaultdict(deque)  # works while the backend runs as one process
_lock = Lock()


def _slow_down(who: Who, key: str) -> None:
    now = time.monotonic()
    with _lock:
        for old in [name for name, times in _recent.items() if not times or times[-1] < now - 3600]:
            del _recent[old]
        times = _recent[key]
        while times and times[0] < now - 3600:
            times.popleft()
        if len(times) >= settings.rate_limit_per_hour:
            raise ApiError("too_many_requests", SLOW_DOWN[who])
        times.append(now)


def _unavailable(who: Who, problem: object) -> ApiError:
    log.warning("Voice is unavailable: %s", problem)
    return ApiError("voice_unavailable", SORRY[who])


def listen(voice: Voice | None, recording: Recording, who: Who, key: str) -> dict:
    """key is whose recordings are counted together, such as one chat."""
    if voice is None:
        raise _unavailable(who, "ELEVENLABS_API_KEY is empty")
    _slow_down(who, f"listen {key}")
    try:
        text = voice.write_down(recording)
    except VoiceUnavailable as problem:
        raise _unavailable(who, problem) from problem
    if not text:
        raise ApiError("invalid_input", SILENCE[who])
    return {"text": text}


def speak(voice: Voice | None, text: str, who: Who, key: str) -> bytes:
    if voice is None or not voice.voice_id:
        raise _unavailable(who, "ELEVENLABS_API_KEY or ELEVENLABS_VOICE_ID is empty")
    _slow_down(who, f"speak {key}")
    try:
        return voice.read_aloud(text)
    except VoiceUnavailable as problem:
        raise _unavailable(who, problem) from problem
