from __future__ import annotations

import random
from typing import Callable, Protocol

from ..tools import ToolBox

Log = Callable[..., None]


class InfraFailure(RuntimeError):
    """The provider or harness failed; not the agent's behaviour. Scored apart."""


def retry_wait(attempt: int, retry_after: str | None = None, cap: float = 120.0) -> float:
    """Seconds to wait before retry `attempt` (0-based) after a 429, 5xx or connection error.

    Exponential from 2 s, at least the provider's Retry-After when it sends one, at most `cap`,
    plus up to 1 s of jitter so parallel runs do not retry in lockstep. Waiting changes only
    when a request is resent, never its content.
    """
    try:
        floor = float(retry_after) if retry_after is not None else 0.0
    except ValueError:
        floor = 0.0
    return min(cap, max(floor, 2.0 ** (attempt + 1))) + random.uniform(0, 1)


class Agent(Protocol):
    spec: str

    def manifest(self) -> dict: ...

    def write_notes(self, transcript: str, prompt: str) -> str: ...

    def run_session(
        self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log, hint: dict | None = None
    ) -> None: ...
