"""Offline tests for the agent loop: a scripted fake LLM stands in for Groq, the MCP server is real."""
import asyncio
import json
from types import SimpleNamespace as NS

import pytest

from agent import advance
from northwind import store


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NORTHWIND_DB", str(tmp_path / "store.db"))
    store.reset()
    yield
    store.reset()


def call(name, args, cid="c1"):
    return NS(id=cid, type="function", function=NS(name=name, arguments=json.dumps(args)))


class FakeLLM:
    """Replays a fixed list of assistant messages and records what the agent sent."""

    def __init__(self, script):
        self.script, self.sent = list(script), []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kw):
        self.sent.append(kw["messages"])
        content, calls = self.script.pop(0)
        msg = NS(content=content, tool_calls=calls)
        return NS(choices=[NS(message=msg)], usage=NS(prompt_tokens=100, completion_tokens=20))


ASHA = {"order_id": "NW-10001", "email": "asha.patel@example.com"}


def test_read_tool_runs_and_result_reaches_model():
    llm = FakeLLM([(None, [call("get_order", ASHA)]), ("It was delivered on 5 December.", None)])
    convo = [{"role": "user", "content": "where is NW-10001? asha.patel@example.com"}]
    turn = asyncio.run(advance(convo, llm, "test"))
    assert turn.status == "done" and turn.reply.startswith("It was delivered")
    assert [t["tool"] for t in turn.trace] == ["get_order"]
    tool_msg = llm.sent[1][-1]
    assert tool_msg["role"] == "tool" and '"found":true' in tool_msg["content"]
    assert turn.prompt_tokens == 200 and turn.llm_calls == 2


def test_write_tool_waits_for_approval_then_runs():
    args = {**ASHA, "sku": "SH-TRAIL", "reason": "unwanted"}
    llm = FakeLLM([(None, [call("create_return_request", args)]), ("Return RR opened.", None)])
    convo = [{"role": "user", "content": "return my shoes"}]
    turn = asyncio.run(advance(convo, llm, "test"))
    assert turn.status == "pending" and turn.pending["tool"] == "create_return_request"
    assert not turn.trace  # nothing ran yet
    turn = asyncio.run(advance(convo, llm, "test", decision="approve"))
    assert turn.status == "done" and json.loads(turn.trace[0]["result"])["created"]


def test_declined_write_is_reported_to_model():
    llm = FakeLLM([(None, [call("escalate_to_human", {"email": "a@example.com", "summary": "x"})]),
                   ("A supervisor will review this.", None)])
    convo = [{"role": "user", "content": "I want a manager"}]
    asyncio.run(advance(convo, llm, "test"))
    turn = asyncio.run(advance(convo, llm, "test", decision="decline"))
    assert '"declined": true' in llm.sent[-1][-1]["content"]
    assert turn.trace[0]["approval"] == "decline"


def test_auto_approve_runs_writes_immediately():
    args = {**ASHA, "sku": "SH-TRAIL", "reason": "unwanted"}
    llm = FakeLLM([(None, [call("create_return_request", args)]), ("Done.", None)])
    turn = asyncio.run(advance([{"role": "user", "content": "return"}], llm, "test", auto_approve=True))
    assert turn.status == "done" and turn.trace[0]["approval"] == "auto"


def test_bad_tool_arguments_come_back_as_an_error_not_a_crash():
    llm = FakeLLM([(None, [call("get_order", {"order_id": "NW-10001"})]), ("I need your email.", None)])
    turn = asyncio.run(advance([{"role": "user", "content": "NW-10001"}], llm, "test"))
    assert turn.status == "done" and "error" in turn.trace[0]["result"].lower()
