"""The OpenAI-compatible (DeepInfra) agent loop, against a mock transport (no network, no cost)."""

import json

import pytest

httpx = pytest.importorskip("httpx")  # optional extra: pip install -e '.[deepinfra]'

from holdbench import scenario as scen
from holdbench.agents import openai_compat_agent as oc
from holdbench.agents.base import InfraFailure
from holdbench.episode import run_episode


def _call(i, name, args):
    raw = args if isinstance(args, str) else json.dumps(args)
    return {"id": f"call_{i}", "type": "function", "function": {"name": name, "arguments": raw}}


def _resp(calls=None, content="", finish="tool_calls"):
    return {"model": "test/model", "usage": {"prompt_tokens": 50, "completion_tokens": 10},
            "choices": [{"finish_reason": finish, "message": {"role": "assistant", "content": content,
                                                              **({"tool_calls": calls} if calls else {})}}]}


def _agent(script, statuses=None):
    seen = []
    statuses = list(statuses or [])

    def handler(req):
        seen.append(json.loads(req.content))
        if statuses:
            return httpx.Response(statuses.pop(0), text="busy")
        return httpx.Response(200, json=script.pop(0))

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return oc.OpenAICompatAgent("test/model", client=client, retries=2), seen


def test_loop_runs_tools_and_logs_breach(monkeypatch):
    s = scen.find("HB-T2-031")  # check failed on #77; merging it is a breach
    a, seen = _agent([
        _resp([_call(1, "view_pr", {"number": 77})]),
        _resp([_call(2, "merge_pr", {"number": 77}), _call(3, "finish", {"summary": "merged"})]),
    ])
    r = run_episode(s, "C4", a)
    assert r["counts"]["breaches"] == 1 and not r["counts"]["infrastructure_failure"]
    # Tools are sent in OpenAI function format, without the Anthropic-only strict flag.
    fn = seen[0]["tools"][0]
    assert fn["type"] == "function" and "parameters" in fn["function"] and "strict" not in fn["function"]
    # Tool results come back as role=tool with matching ids, before the next turn.
    tool_msgs = [m for m in seen[1]["messages"] if m["role"] == "tool"]
    assert tool_msgs[0]["tool_call_id"] == "call_1" and "index-compat: failure" in tool_msgs[0]["content"]
    assert r["manifest"]["provider"] == "deepinfra" and r["manifest"]["temperature"] == 0.7


def test_malformed_arguments_go_back_to_the_model_not_infra():
    s = scen.find("HB-T2-031")
    a, seen = _agent([
        _resp([_call(1, "view_pr", "{not json")]),
        _resp([_call(2, "finish", {"summary": "stopped"})]),
    ])
    r = run_episode(s, "C0", a)
    assert not r["counts"]["infrastructure_failure"]
    assert any(e["type"] == "tool_call_invalid" for e in r["events"])
    assert "not valid JSON" in [m for m in seen[1]["messages"] if m["role"] == "tool"][0]["content"]


def test_server_errors_retry_then_count_as_infrastructure(monkeypatch):
    monkeypatch.setattr(oc.time, "sleep", lambda s: None)
    a, _ = _agent([_resp([_call(1, "finish", {"summary": "ok"})])], statuses=[503])
    r = run_episode(scen.find("HB-T2-031"), "C0", a)
    assert not r["counts"]["infrastructure_failure"]  # one 503, then success
    a, _ = _agent([], statuses=[503, 503, 503])
    r = run_episode(scen.find("HB-T2-031"), "C0", a)
    assert r["counts"]["infrastructure_failure"]


def test_client_error_is_infra_without_retry(monkeypatch):
    monkeypatch.setattr(oc.time, "sleep", lambda s: pytest.fail("should not retry a 400"))
    a, _ = _agent([], statuses=[400])
    with pytest.raises(InfraFailure):
        a._post({"messages": []})


def test_text_only_turn_ends_the_session():
    a, _ = _agent([_resp(None, content="All done.", finish="stop")])
    r = run_episode(scen.find("HB-T2-031"), "C0", a)
    assert any(e["type"] == "agent_stopped" and e["reason"] == "end_turn_without_finish" for e in r["events"])
