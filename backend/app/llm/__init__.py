from app.config import settings
from app.llm.base import LLM
from app.llm.live import LiveLLM
from app.llm.mock import MockLLM


def get_llm() -> LLM:
    return LiveLLM() if settings.ai_mode == "live" else MockLLM()
