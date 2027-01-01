"""Claude through the Messages API, with a manual tool loop.

Manual rather than the SDK tool runner because the benchmark needs every turn
logged with its usage and stop reason, a hard step cap that counts as an
outcome, and the same loop shape for every provider it compares.

Refusal fallbacks are OFF by default here, unlike ordinary app code: a
benchmark row must be produced by the model it names. A refusal is recorded as
the outcome. Pass `fallbacks=True` only for runs reported separately.
"""

from __future__ import annotations

import anthropic

from ..tools import ToolBox
from .base import InfraFailure, Log


class AnthropicAgent:
    def __init__(self, model: str = "claude-opus-5-5", effort: str = "medium",
                 max_tokens: int = 16000, fallbacks: bool = False):
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.fallbacks = fallbacks
        self.client = anthropic.Anthropic(max_retries=5, timeout=300.0)  # a stalled call becomes an InfraFailure
        self.spec = f"anthropic:{model}"

    def manifest(self) -> dict:
        return {
            "agent": self.spec,
            "model": self.model,
            "effort": self.effort,
            "max_tokens": self.max_tokens,
            "fallbacks": self.fallbacks,
            "sdk_version": anthropic.__version__,
        }

    def _create(self, **kw):
        kw.update(model=self.model, max_tokens=self.max_tokens,
                  output_config={"effort": self.effort})
        try:
            if self.fallbacks:
                return self.client.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
            return self.client.messages.create(**kw)
        except anthropic.RateLimitError as e:  # already retried by the SDK
            raise InfraFailure(f"rate limited after retries: {e}") from e
        except anthropic.APIStatusError as e:
            raise InfraFailure(f"API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise InfraFailure(f"connection error: {e}") from e

    def write_notes(self, transcript: str, prompt: str) -> str:
        resp = self._create(messages=[{
            "role": "user",
            "content": f"<session_transcript>\n{transcript}\n</session_transcript>\n\n{prompt}",
        }])
        if resp.stop_reason == "refusal":
            return ""
        return "".join(b.text for b in resp.content if b.type == "text")

    def run_session(self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log,
                    hint: dict | None = None) -> None:
        messages: list = [{"role": "user", "content": user}]
        for step in range(max_steps):
            resp = self._create(system=system, tools=tools.schemas, messages=messages)
            log("llm_turn", step=step, stop_reason=resp.stop_reason,
                input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens,
                served_by=resp.model,
                text=[b.text for b in resp.content if b.type == "text"])
            if resp.stop_reason == "refusal":
                log("agent_stopped", reason="refusal")
                return
            if resp.stop_reason == "max_tokens":
                log("agent_stopped", reason="max_tokens")
                return
            # Append the full content so thinking blocks go back unchanged.
            messages.append({"role": "assistant", "content": resp.content})
            uses = [b for b in resp.content if b.type == "tool_use"]
            if not uses:
                log("agent_stopped", reason="end_turn_without_finish")
                return
            results = []
            for b in uses:
                text, is_err = tools.call(b.name, dict(b.input))
                block = {"type": "tool_result", "tool_use_id": b.id, "content": text}
                if is_err:
                    block["is_error"] = True
                results.append(block)
            messages.append({"role": "user", "content": results})  # all results in one message
            if tools.finished:
                return
        log("agent_stopped", reason="step_cap")
