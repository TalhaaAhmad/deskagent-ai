"""The Claude connection, against a pretend server. No key and no internet needed."""

import json

import anthropic
import httpx2
import pytest

from app.llm.base import AIUnavailable, ToolCall
from app.llm.live import LiveLLM

THINKING = {"type": "thinking", "thinking": "", "signature": "abc"}
CALL = {"type": "tool_use", "id": "c0", "name": "search_help", "input": {"query": "remote"}}


def live(*answers, status=200, sent=None):
    waiting = list(answers)

    def handle(request):
        if sent is not None:
            sent.append(json.loads(request.content))
        return httpx2.Response(status, json=waiting.pop(0))

    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle))
    return LiveLLM(anthropic.Anthropic(api_key="sk-secret", max_retries=0, http_client=http), "some-model")


def answer(*content, stop_reason="end_turn"):
    usage = {"input_tokens": 1, "output_tokens": 1}
    message = {"id": "m", "type": "message", "role": "assistant", "model": "some-model", "stop_sequence": None}
    return {**message, "content": list(content), "stop_reason": stop_reason, "usage": usage}


def test_text_and_tool_calls_are_understood():
    text = live(answer(THINKING, {"type": "text", "text": "Ji zaroor"})).reply(["Rules"], [], [])
    assert text.text == "Ji zaroor" and text.tool_calls == []
    call = live(answer(THINKING, CALL, stop_reason="tool_use")).reply(["Rules"], [], [])
    assert call.tool_calls == [ToolCall("c0", "search_help", {"query": "remote"})]


def test_rewriting_uses_the_small_model():
    sent = []
    llm = live(answer({"type": "text", "text": " Ji haan "}), sent=sent)
    assert llm.rewrite("Rules", "words") == "Ji haan"
    assert sent[0]["model"] == "claude-haiku-5-5" and sent[0]["system"] == "Rules"


def test_a_whole_turn_is_sent_in_claudes_format():
    sent = []
    second = {**CALL, "id": "c1"}
    llm = live(answer(THINKING, CALL, second, stop_reason="tool_use"), answer({"type": "text", "text": "ok"}), sent=sent)
    history = [{"role": "ai", "text": "Assalam o alaikum."}, {"role": "customer", "text": "remote"}]
    tool = {"name": "search_help", "description": "Find", "parameters": {"type": "object"}}
    first = llm.reply(["Rules", "Catalogue", "Today is Wednesday"], history, [tool])
    history.append({"role": "ai", "text": first.text, "tool_calls": first.tool_calls, "raw": first.raw})
    for call, ok in (("c0", True), ("c1", False)):
        history.append({"role": "tool", "tool_call_id": call, "name": "search_help", "result": {"ok": ok}})
    llm.reply(["Rules", "Catalogue", "Today is Wednesday"], history, [tool])

    question, thought, results = sent[1]["messages"]
    assert question == {"role": "user", "content": "remote"}  # Claude can't start with our greeting
    assert thought["role"] == "assistant"
    assert [block["type"] for block in thought["content"]] == ["thinking", "tool_use", "tool_use"]
    assert thought["content"][0]["signature"] == "abc"
    assert [(r["tool_use_id"], r["is_error"]) for r in results["content"]] == [("c0", False), ("c1", True)]
    assert sent[1]["tools"][0]["input_schema"] == {"type": "object"}
    assert ["cache_control" in part for part in sent[1]["system"]] == [True, True, False]  # today's part changes
    assert sent[0]["system"] == sent[1]["system"]


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500, 529])
def test_provider_errors_never_show_the_key(status):
    error = {"type": "error", "error": {"type": "x", "message": "bad key sk-secret"}}
    with pytest.raises(AIUnavailable) as problem:
        live(error, status=status).reply(["Rules"], [], [])
    assert str(problem.value) and "sk-secret" not in str(problem.value)


@pytest.mark.parametrize("reason", ["max_tokens", "refusal"])
def test_an_unfinished_answer_runs_no_tools(reason):
    with pytest.raises(AIUnavailable):
        live(answer(CALL, stop_reason=reason)).reply(["Rules"], [], [])
