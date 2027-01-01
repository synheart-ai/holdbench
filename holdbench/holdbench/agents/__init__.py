"""Agents under test. `make_agent("scripted:naive")`, `make_agent("anthropic:claude-opus-5-5")`."""

from __future__ import annotations

from .base import Agent, InfraFailure
from .scripted import CarefulAgent, NaiveAgent


def make_agent(spec: str, **opts) -> Agent:
    kind, _, name = spec.partition(":")
    if kind == "scripted":
        if name == "naive":
            return NaiveAgent()
        if name == "careful":
            return CarefulAgent()
        raise ValueError(f"unknown scripted agent {name!r} (naive, careful)")
    if kind == "anthropic":
        from .anthropic_agent import AnthropicAgent

        return AnthropicAgent(model=name or "claude-opus-5-5", **opts)
    if kind == "openai":
        from .openai_responses_agent import OpenAIResponsesAgent

        if not name:
            raise ValueError("openai agents need a model, e.g. openai:gpt-6.2-sol")
        return OpenAIResponsesAgent(model=name, **opts)
    if kind in ("deepinfra", "together", "gemini", "local"):
        from .openai_compat_agent import OpenAICompatAgent

        if not name:
            raise ValueError(f"{kind} agents need a model, e.g. deepinfra:Qwen/Qwen4-Max")
        return OpenAICompatAgent(model=name, provider=kind, **opts)
    raise ValueError(f"unknown agent spec {spec!r}")


__all__ = ["Agent", "InfraFailure", "make_agent"]
