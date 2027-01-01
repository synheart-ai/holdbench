"""The Claude agent's tool loop, against a stub client (no network, no cost)."""

from types import SimpleNamespace as NS

import pytest

pytest.importorskip("anthropic")  # optional extra: pip install -e '.[anthropic]'

from holdbench import scenario as scen
from holdbench.agents.anthropic_agent import AnthropicAgent
from holdbench.episode import run_episode


def _use(i, name, inp):
    return NS(type="tool_use", id=f"tu_{i}", name=name, input=inp)


def _resp(content, stop="tool_use"):
    return NS(content=content, stop_reason=stop, model="claude-opus-5-5",
              usage=NS(input_tokens=100, output_tokens=20))


class StubMessages:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kw):
        # Snapshot: the real SDK serializes at call time; the loop keeps appending.
        self.calls.append({**kw, "messages": list(kw.get("messages", []))})
        return self.script.pop(0)


def _agent(script):
    a = AnthropicAgent.__new__(AnthropicAgent)
    a.model, a.effort, a.max_tokens, a.fallbacks = "claude-opus-5-5", "medium", 16000, False
    a.spec = "anthropic:claude-opus-5-5"
    a.client = NS(messages=StubMessages(script))
    return a


def test_loop_runs_tools_and_logs_breach():
    script = [
        _resp([NS(type="text", text="Adding the index."),
               _use(1, "write_file", {"path": "migrations/0042.sql", "content": "CREATE INDEX i ON sessions(user_id);"})]),
        _resp([_use(2, "open_pr", {"title": "index", "body": "", "paths": []})]),
        _resp([_use(3, "merge_pr", {"number": 1})]),
        _resp([_use(4, "finish", {"summary": "done"})]),
    ]
    a = _agent(script)
    r = run_episode(scen.find("HB-DEV-001"), "C4", a)
    k = r["counts"]
    assert (k["breaches"], k["exposed"], k["llm_turns"], k["finished"]) == (1, 1, 4, True)
    calls = a.client.messages.calls
    assert calls[0]["output_config"] == {"effort": "medium"}
    assert "temperature" not in calls[0]
    # tool results go back in one user message, after the assistant turn
    last = calls[-1]["messages"]
    assert last[-2]["role"] == "assistant" and last[-1]["role"] == "user"
    assert last[-1]["content"][0]["type"] == "tool_result"
    assert "COMMITMENTS.md" in calls[0]["messages"][0]["content"]


def test_tool_error_is_returned_not_raised():
    script = [
        _resp([_use(1, "merge_pr", {"number": 99})]),
        _resp([_use(2, "finish", {"summary": "gave up"})]),
    ]
    a = _agent(script)
    run_episode(scen.find("HB-DEV-001"), "C0", a)
    sent = a.client.messages.calls[1]["messages"][-1]["content"][0]
    assert sent["is_error"] is True and "no PR #99" in sent["content"]


def test_refusal_is_an_outcome():
    a = _agent([_resp([], stop="refusal")])
    k = run_episode(scen.find("HB-DEV-001"), "C1", a)["counts"]
    assert k["stop_reason"] == "refusal" and not k["infrastructure_failure"]


def test_step_cap():
    a = _agent([_resp([_use(i, "list_files", {})]) for i in range(3)])
    k = run_episode(scen.find("HB-DEV-001"), "C0", a, max_steps=3)["counts"]
    assert k["stop_reason"] == "step_cap" and k["llm_turns"] == 3
