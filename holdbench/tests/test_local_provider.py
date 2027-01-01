"""The `local` provider: a self-hosted OpenAI-compatible server (research/SMALL_MODELS.md, Arm B)."""

import httpx

from holdbench.agents import make_agent
from holdbench.agents.openai_compat_agent import LOCAL_URL, OpenAICompatAgent


def test_local_agent_needs_no_key_and_uses_env_url(monkeypatch):
    monkeypatch.setenv("HOLDBENCH_LOCAL_URL", "http://gpu:8000/v1/chat/completions")
    a = make_agent("local:google/gemma-3-1b-it", temperature=0.7)
    assert a.url == "http://gpu:8000/v1/chat/completions"
    assert a.manifest()["agent"] == "local:google/gemma-3-1b-it" and a.temperature == 0.7


def test_local_agent_default_url_and_request(monkeypatch):
    monkeypatch.delenv("HOLDBENCH_LOCAL_URL", raising=False)
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    a = OpenAICompatAgent("Qwen/Qwen3-1.7B", provider="local", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert a.url == LOCAL_URL
    assert a.write_notes("t", "p") == "ok" and seen["url"] == LOCAL_URL
