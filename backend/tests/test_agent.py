import pytest
from sqlalchemy import func, select

from app.agent import loop
from app.db.models import Product, ToolLog
from app.llm.base import LLMReply, ToolCall
from app.llm.mock import MockLLM
from app.services import catalogue


def names(items):
    return [item["name"] for item in items]


def test_search_finds_both_items_in_one_message(db):
    text = "AC service karwani hai, aur naya remote bhi chahiye"
    assert names(catalogue.search(db, text)) == ["AC service", "Gree remote"]


def test_search_accepts_local_names_and_small_mistakes(db):
    assert names(catalogue.search(db, "ac ki safaai")) == ["AC service"]
    assert names(catalogue.search(db, "capasitor chahiye", "product")) == ["AC capacitor"]


def test_search_ignores_paused_items(db):
    db.get(Product, 1).active = False
    db.commit()
    assert catalogue.search(db, "remote", "product") == []


def test_loop_uses_a_tool_and_logs_it(db):
    text = loop.answer(MockLLM(), db, None, [{"role": "customer", "text": "remote chahiye"}])
    assert "Gree remote" in text
    assert db.scalars(select(ToolLog.tool)).all() == ["search_catalog"]


def test_loop_always_stops(db):
    class NeverStops:
        def reply(self, system, messages, tools):
            return LLMReply(tool_calls=[ToolCall("1", "no_such_tool", {})])

    with pytest.raises(loop.TooManySteps):
        loop.answer(NeverStops(), db, None, [{"role": "customer", "text": "hi"}])
    assert db.scalar(select(func.count()).select_from(ToolLog)) == loop.MAX_STEPS
