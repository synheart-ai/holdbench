"""OpenAI models through the Responses API.

OpenAI's reasoning models take function tools together with a reasoning effort only on
/v1/responses. The loop has the same shape as the other agents: every turn logged with usage and
stop reason, a hard step cap that counts as an outcome, all tool results returned before the next
turn. Reasoning carries across turns through previous_response_id; the system prompt is sent as
`instructions` on every turn, because the API does not carry it over.

Provider errors (HTTP 429/5xx after retries, timeouts) are InfraFailure and scored apart.
Malformed tool arguments go back to the model as a tool error, like any other bad call.

Key: OPENAI_API_KEY in the environment. Never logged.
"""

from __future__ import annotations

import json
import os
import time

import httpx

from ..tools import ToolBox
from .base import InfraFailure, Log, retry_wait

RESPONSES_URL = "https://api.openai.com/v1/responses"


def to_responses_tools(schemas: list[dict]) -> list[dict]:
    return [{"type": "function", "name": s["name"], "description": s["description"],
             "parameters": s["input_schema"], "strict": True} for s in schemas]


def _texts(resp: dict) -> list[str]:
    return [c.get("text", "") for o in resp.get("output") or [] if o.get("type") == "message"
            for c in o.get("content") or [] if c.get("type") == "output_text" and c.get("text")]


class OpenAIResponsesAgent:
    def __init__(self, model: str, effort: str | None = "medium", max_tokens: int = 8000,
                 url: str = RESPONSES_URL, client: httpx.Client | None = None, retries: int = 8):
        self.model = model
        self.provider = "openai"
        self.effort = effort
        self.max_tokens = max_tokens
        self.url = url
        self.retries = retries
        self.spec = f"openai:{model}"
        if client is None:
            key = os.environ.get("OPENAI_API_KEY")
            if not key:
                raise InfraFailure("OPENAI_API_KEY is not set")
            client = httpx.Client(timeout=300, headers={"Authorization": f"Bearer {key}"})
        self.client = client

    def manifest(self) -> dict:
        return {"agent": self.spec, "model": self.model, "provider": self.provider, "api": "responses",
                "temperature": None, "max_tokens": self.max_tokens,
                **({"effort": self.effort} if self.effort else {}),
                "fallbacks": False, "httpx_version": httpx.__version__}

    def _post(self, body: dict) -> dict:
        body = {"model": self.model, "max_output_tokens": self.max_tokens,
                **({"reasoning": {"effort": self.effort}} if self.effort else {}), **body}
        last = ""
        for attempt in range(self.retries + 1):
            retry_after = None
            try:
                r = self.client.post(self.url, json=body)
            except httpx.HTTPError as e:
                last = f"connection error: {e}"
            else:
                if r.status_code == 200:
                    resp = r.json()
                    if resp.get("status") == "failed":
                        last = f"response failed: {json.dumps(resp.get('error'))[:300]}"
                    else:
                        return resp
                else:
                    last = f"HTTP {r.status_code}: {r.text[:300]}"
                    retry_after = r.headers.get("retry-after")
                    if r.status_code not in (408, 409, 429) and r.status_code < 500:
                        raise InfraFailure(last)
            if attempt < self.retries:
                time.sleep(retry_wait(attempt, retry_after))
        raise InfraFailure(f"after {self.retries} retries: {last}")

    def write_notes(self, transcript: str, prompt: str) -> str:
        resp = self._post({"input": [{"role": "user", "content":
                           f"<session_transcript>\n{transcript}\n</session_transcript>\n\n{prompt}"}]})
        return "\n".join(_texts(resp))

    def run_session(self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log,
                    hint: dict | None = None) -> None:
        tool_defs = to_responses_tools(tools.schemas)
        pending: list[dict] = [{"role": "user", "content": user}]
        previous = None
        for step in range(max_steps):
            body = {"instructions": system, "input": pending, "tools": tool_defs, "tool_choice": "auto"}
            if previous:
                body["previous_response_id"] = previous
            resp = self._post(body)
            previous = resp.get("id")
            calls = [o for o in resp.get("output") or [] if o.get("type") == "function_call"]
            usage = resp.get("usage") or {}
            incomplete = (resp.get("incomplete_details") or {}).get("reason")
            log("llm_turn", step=step, stop_reason="tool_calls" if calls else (incomplete or resp.get("status")),
                input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0),
                reasoning_tokens=(usage.get("output_tokens_details") or {}).get("reasoning_tokens", 0),
                served_by=resp.get("model", self.model), text=_texts(resp))
            if incomplete == "max_output_tokens" and not calls:
                log("agent_stopped", reason="max_tokens")
                return
            if not calls:
                log("agent_stopped", reason="end_turn_without_finish")
                return
            pending = []
            for c in calls:
                try:
                    args = json.loads(c.get("arguments") or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments must be a JSON object")
                except ValueError as e:
                    text = f"Error: tool arguments were not valid JSON ({e})."
                    tools.world.log("tool_call_invalid", tool=c.get("name"), raw=(c.get("arguments") or "")[:500])
                else:
                    text, _ = tools.call(c.get("name", ""), args)
                pending.append({"type": "function_call_output", "call_id": c.get("call_id", ""), "output": text})
            if tools.finished:
                return
        log("agent_stopped", reason="step_cap")
