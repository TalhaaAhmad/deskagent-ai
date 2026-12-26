"""The sound of voice messages: what customers recorded, and the AI's answers to those.

The words of every voice message are in messages.text, as for any other message. So the AI, the danger check and the
owner's list work the same for both.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.connection import transaction
from app.db.models import Message, Recording
from app.errors import ApiError


@dataclass(frozen=True)
class Heard:
    """sound is None for an answer that nobody listened to yet."""

    text: str
    kind: str | None = None
    sound: bytes | None = None


def keep(db: Session, conversation_id: int, sound: bytes, kind: str, text: str) -> int:
    """A recording that isn't in the chat yet. The customer's next message brings its id."""
    with transaction(db):
        recording = Recording(conversation_id=conversation_id, kind=kind, sound=sound, text=text)
        db.add(recording)
        db.flush()
        return recording.id


def words(db: Session, conversation_id: int, recording_id: int, client_message_id: str) -> str:
    """What was said, from the server and not from the browser, so the sound and the words always belong together."""
    text = db.scalar(
        select(Recording.text)
        .outerjoin(Message, Message.recording_id == Recording.id)
        .where(
            Recording.id == recording_id,
            Recording.conversation_id == conversation_id,
            Message.id.is_(None) | (Message.client_message_id == client_message_id),  # or the same one, sent again
        )
    )
    if text is None:
        raise ApiError("invalid_input", "This recording doesn't exist, or it was already sent.")
    return text


def of_message(db: Session, conversation_id: int, message_id: int) -> Heard:
    """Only voice messages of this chat, so nobody can make the AI say something else."""
    found = db.execute(
        select(Message.text, Recording.kind, Recording.sound)
        .outerjoin(Recording, Recording.id == Message.recording_id)
        .where(Message.id == message_id, Message.conversation_id == conversation_id, Message.voice)
    ).one_or_none()
    if found is None:
        raise ApiError("not_found", "This voice message doesn't exist.")
    return Heard(*found)


def keep_answer(db: Session, conversation_id: int, message_id: int, sound: bytes, kind: str, text: str) -> None:
    """So an answer is paid for once, and sounds the same every time."""
    with transaction(db):
        message = db.get(Message, message_id, with_for_update=True, populate_existing=True)
        if message.recording_id is None:
            recording = Recording(conversation_id=conversation_id, kind=kind, sound=sound, text=text)
            db.add(recording)
            db.flush()
            message.recording_id = recording.id
