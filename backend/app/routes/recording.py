"""A recording from the browser: the sound itself is the body, with its type in Content-Type."""

from typing import Annotated

from fastapi import Depends, Request, Response

from app import voice
from app.errors import ApiError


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


def mp3(sound: bytes) -> Response:
    return Response(sound, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})
