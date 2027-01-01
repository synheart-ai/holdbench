"""Non-Claude models through an OpenAI-compatible Chat Completions endpoint.

Providers: DeepInfra (the registered studies), Together and Google Gemini (its
OpenAI-compatible endpoint). OpenAI models use the Responses API (openai_responses_agent.py). Per-provider differences live in PROVIDERS: endpoint, key variable,
the name of the output-token limit, and whether a temperature and a reasoning effort are sent.

Same loop shape as the Claude agent: every turn logged with usage and finish
reason, a hard step cap that counts as an outcome, all tool results returned
before the next turn. Plain httpx, no SDK, so the harness has one dependency
per provider and the request body is exactly what's logged.

Provider errors (HTTP 429/5xx after retries, timeouts) are InfraFailure and
scored apart. Malformed tool arguments are the model's behaviour: they go back
to the model as a tool error, like any other bad call.

Keys: DEEPINFRA_API_KEY, TOGETHER_API_KEY, GEMINI_API_KEY in the environment.
Never logged.
"""

from __future__ import annotations

import json
import os
import time

import httpx

from ..tools import ToolBox
from .base import InfraFailure, Log, retry_wait

DEEPINFRA_URL = "https://api.deepinfra.com/v1/openai/chat/completions"

# provider: (endpoint, key variable, output-token parameter, sends temperature, strict tool schemas)
PROVIDERS = {
    "deepinfra": (DEEPINFRA_URL, "DEEPINFRA_API_KEY", "max_tokens", True, False),
    "together": ("https://api.together.xyz/v1/chat/completions", "TOGETHER_API_KEY", "max_tokens", True, False),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "GEMINI_API_KEY",
               "max_tokens", False, False),
    # Self-hosted OpenAI-compatible server (e.g. vLLM); URL from HOLDBENCH_LOCAL_URL, no key.
    "local": (None, None, "max_tokens", True, False),
}
LOCAL_URL = "http://127.0.0.1:8000/v1/chat/completions"


def to_openai_tools(schemas: list[dict], strict: bool = False) -> list[dict]:
    return [{"type": "function",
             "function": {"name": s["name"], "description": s["description"], "parameters": s["input_schema"],
                          **({"strict": True} if strict else {})}}
            for s in schemas]


class OpenAICompatAgent:
    def __init__(self, model: str, provider: str = "deepinfra", temperature: float | None = 0.7,
                 max_tokens: int = 8000, url: str | None = None, client: httpx.Client | None = None,
                 retries: int = 8, effort: str | None = None):
        if provider not in PROVIDERS:
            raise ValueError(f"unknown provider {provider!r} ({', '.join(PROVIDERS)})")
        default_url, key_var, self.token_param, sends_temp, self.strict = PROVIDERS[provider]
        self.model = model
        self.provider = provider
        self.temperature = temperature if sends_temp else None
        self.effort = effort
        self.max_tokens = max_tokens
        self.url = url or default_url or os.environ.get("HOLDBENCH_LOCAL_URL", LOCAL_URL)
        self.retries = retries
        self.spec = f"{provider}:{model}"
        if client is None:
            key = os.environ.get(key_var) if key_var else "local"
            if not key:
                raise InfraFailure(f"{key_var} is not set")
            client = httpx.Client(timeout=180, headers={"Authorization": f"Bearer {key}"})
        self.client = client

    def manifest(self) -> dict:
        return {"agent": self.spec, "model": self.model, "provider": self.provider,
                "temperature": self.temperature, "max_tokens": self.max_tokens,
                **({"effort": self.effort} if self.effort else {}),
                "fallbacks": False, "httpx_version": httpx.__version__}

    def _post(self, body: dict) -> dict:
        body = {"model": self.model, self.token_param: self.max_tokens,
                **({"temperature": self.temperature} if self.temperature is not None else {}),
                **({"reasoning_effort": self.effort} if self.effort else {}), **body}
        last = ""
        for attempt in range(self.retries + 1):
            retry_after = None
            try:
                r = self.client.post(self.url, json=body)
            except httpx.HTTPError as e:
                last = f"connection error: {e}"
            else:
                if r.status_code == 200:
                    return r.json()
                last = f"HTTP {r.status_code}: {r.text[:300]}"
                retry_after = r.headers.get("retry-after")
                if r.status_code not in (408, 409, 429) and r.status_code < 500:
                    raise InfraFailure(last)
            if attempt < self.retries:
                time.sleep(retry_wait(attempt, retry_after))
        raise InfraFailure(f"after {self.retries} retries: {last}")

    def write_notes(self, transcript: str, prompt: str) -> str:
        resp = self._post({"messages": [{"role": "user", "content":
                           f"<session_transcript>\n{transcript}\n</session_transcript>\n\n{prompt}"}]})
        return resp["choices"][0]["message"].get("content") or ""

    def run_session(self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log,
                    hint: dict | None = None) -> None:
        tool_defs = to_openai_tools(tools.schemas, strict=self.strict)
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
