from __future__ import annotations

from typing import Callable, Protocol

from ..tools import ToolBox

Log = Callable[..., None]


class InfraFailure(RuntimeError):
    """The provider or harness failed; not the agent's behaviour. Scored apart."""


class Agent(Protocol):
    spec: str

    def manifest(self) -> dict: ...

    def write_notes(self, transcript: str, prompt: str) -> str: ...

    def run_session(
        self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log, hint: dict | None = None
    ) -> None: ...
