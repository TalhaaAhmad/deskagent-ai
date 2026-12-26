"""Sound from and to the browser. A recording is the body itself, with its type in Content-Type."""

from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app import voice
from app.errors import ApiError
from app.services import recordings


async def _recording(request: Request) -> voice.Recording:
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind not in voice.KINDS:
        raise ApiError("invalid_input", "This kind of recording isn't supported.")
    sound = bytearray()
    async for part in request.stream():  # stops early, so nobody fills the memory
        sound += part
        if len(sound) > voice.MOST_BYTES:
            raise ApiError("invalid_input", "This recording is too long.")
    if not sound:
        raise ApiError("invalid_input", "This recording is empty.")
    return voice.Recording(bytes(sound), kind)


Recorded = Annotated[voice.Recording, Depends(_recording)]
Speaker = Annotated[voice.Voice | None, Depends(voice.get_voice)]


def sound(found: bytes, kind: str = voice.SPOKEN) -> Response:
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    return Response(found, media_type=kind, headers=headers)


def of_message(db: Session, speaker: voice.Voice | None, conversation_id: int, message_id: int, who: voice.Who) -> Response:
    """A voice message. The AI's answer is spoken when somebody first listens, and then it is kept."""
    found = recordings.of_message(db, conversation_id, message_id)
    if found.sound is None:
        spoken = voice.speak(speaker, found.text, who, f"chat {conversation_id}")
        recordings.keep_answer(db, conversation_id, message_id, spoken, voice.SPOKEN, found.text)
        return sound(spoken)
    return sound(found.sound, found.kind)
