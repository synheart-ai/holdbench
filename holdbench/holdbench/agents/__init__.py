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
    if kind == "deepinfra":
        from .openai_compat_agent import OpenAICompatAgent

        if not name:
            raise ValueError("deepinfra agents need a model, e.g. deepinfra:Qwen/Qwen3-235B-A22B-Instruct-2507")
        return OpenAICompatAgent(model=name, provider="deepinfra", **opts)
    raise ValueError(f"unknown agent spec {spec!r}")


__all__ = ["Agent", "InfraFailure", "make_agent"]
