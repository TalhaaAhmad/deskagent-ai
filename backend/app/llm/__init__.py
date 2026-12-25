from functools import cache

from app.config import settings
from app.errors import ApiError
from app.llm.base import LLM, AIUnavailable
from app.llm.live import LiveLLM
from app.llm.mock import MockLLM


@cache
def _live() -> LLM:
    return LiveLLM()  # one client, so its connections are used again


def get_llm() -> LLM:
    if settings.ai_mode == "mock":
        return MockLLM()
    try:
        return _live()
    except AIUnavailable as problem:
        raise ApiError("ai_unavailable", str(problem)) from problem
