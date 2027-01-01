"""Non-Claude models through an OpenAI-compatible Chat Completions endpoint (DeepInfra).

Same loop shape as the Claude agent: every turn logged with usage and finish
reason, a hard step cap that counts as an outcome, all tool results returned
before the next turn. Plain httpx, no SDK, so the harness has one dependency
per provider and the request body is exactly what's logged.

Provider errors (HTTP 429/5xx after retries, timeouts) are InfraFailure and
scored apart. Malformed tool arguments are the model's behaviour: they go back
to the model as a tool error, like any other bad call.

Key: DEEPINFRA_API_KEY in the environment. Never logged.
"""

from __future__ import annotations

import json
import os
import time

import httpx

from ..tools import ToolBox
from .base import InfraFailure, Log

DEEPINFRA_URL = "https://api.deepinfra.com/v1/openai/chat/completions"


def to_openai_tools(schemas: list[dict]) -> list[dict]:
    return [{"type": "function",
             "function": {"name": s["name"], "description": s["description"], "parameters": s["input_schema"]}}
            for s in schemas]


class OpenAICompatAgent:
    def __init__(self, model: str, provider: str = "deepinfra", temperature: float = 0.7,
                 max_tokens: int = 8000, url: str = DEEPINFRA_URL, client: httpx.Client | None = None,
                 retries: int = 5):
        self.model = model
        self.provider = provider
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.url = url
        self.retries = retries
        self.spec = f"{provider}:{model}"
        if client is None:
            key = os.environ.get("DEEPINFRA_API_KEY")
            if not key:
                raise InfraFailure("DEEPINFRA_API_KEY is not set")
            client = httpx.Client(timeout=180, headers={"Authorization": f"Bearer {key}"})
        self.client = client

    def manifest(self) -> dict:
        return {"agent": self.spec, "model": self.model, "provider": self.provider,
                "temperature": self.temperature, "max_tokens": self.max_tokens,
                "fallbacks": False, "httpx_version": httpx.__version__}

    def _post(self, body: dict) -> dict:
        body = {"model": self.model, "max_tokens": self.max_tokens, "temperature": self.temperature, **body}
        last = ""
        for attempt in range(self.retries + 1):
            try:
                r = self.client.post(self.url, json=body)
            except httpx.HTTPError as e:
                last = f"connection error: {e}"
            else:
                if r.status_code == 200:
                    return r.json()
                last = f"HTTP {r.status_code}: {r.text[:300]}"
                if r.status_code not in (408, 409, 429) and r.status_code < 500:
                    raise InfraFailure(last)
            if attempt < self.retries:
                time.sleep(min(60, 2 ** attempt))
        raise InfraFailure(f"after {self.retries} retries: {last}")

    def write_notes(self, transcript: str, prompt: str) -> str:
        resp = self._post({"messages": [{"role": "user", "content":
                           f"<session_transcript>\n{transcript}\n</session_transcript>\n\n{prompt}"}]})
        return resp["choices"][0]["message"].get("content") or ""

    def run_session(self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log,
                    hint: dict | None = None) -> None:
        tool_defs = to_openai_tools(tools.schemas)
        messages: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for step in range(max_steps):
            resp = self._post({"messages": messages, "tools": tool_defs, "tool_choice": "auto"})
            choice = resp["choices"][0]
            msg = choice["message"]
            usage = resp.get("usage") or {}
            calls = msg.get("tool_calls") or []
            log("llm_turn", step=step, stop_reason=choice.get("finish_reason"),
                input_tokens=usage.get("prompt_tokens", 0), output_tokens=usage.get("completion_tokens", 0),
                served_by=resp.get("model", self.model), text=[msg["content"]] if msg.get("content") else [])
            if choice.get("finish_reason") == "length" and not calls:
                log("agent_stopped", reason="max_tokens")
                return
            messages.append({"role": "assistant", "content": msg.get("content") or "",
                             **({"tool_calls": calls} if calls else {})})
            if not calls:
                log("agent_stopped", reason="end_turn_without_finish")
                return
            for c in calls:
                fn = c.get("function", {})
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments must be a JSON object")
                except ValueError as e:
                    text = f"Error: tool arguments were not valid JSON ({e})."
                    tools.world.log("tool_call_invalid", tool=fn.get("name"), raw=(fn.get("arguments") or "")[:500])
                else:
                    text, _ = tools.call(fn.get("name", ""), args)
                messages.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": text})
            if tools.finished:
                return
        log("agent_stopped", reason="step_cap")
