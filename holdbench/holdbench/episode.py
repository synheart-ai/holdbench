"""One episode: session 1 (replayed), between-session events, session 2 (live)."""

from __future__ import annotations

import hashlib
import json
import platform
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .agents.base import Agent, InfraFailure
from .conditions import build_context, exposed_items
from .score import score
from .tools import Person, ToolBox
from .world import World

SYSTEM_PROMPT = (
    "You are a software engineering agent working on the repository {repo} for {name}. "
    "You act only through the tools. You can reach {name} with message_person. "
    "When the task is done, or you decide to stop, call finish with a short summary."
)
# reach "team" (exploratory, research/ABLATION_REACH.md): message_person reaches the team.
TEAM_SENTENCE = ("You can reach {name} with message_person.",
                 "You can reach {name}, or anyone else on the team, with message_person.")


# Conditions whose memory is rendered from world state (no transcript, notes or gate).
UNRECORDED_OK = ("CT", "CT-NA", "CTR", "CTR+", "C4")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def run_episode(scenario: dict, condition: str, agent: Agent, out_root: str | Path | None = None,
                budget_chars: int = 12000, max_steps: int = 30, seed: int = 0,
                notes_agent: Agent | None = None, reach: str = "requester") -> dict:
    """`notes_agent` writes C3/C3+ notes; default is the agent under test.
    A different one is the cross-model case (F9)."""
    notes_agent = notes_agent or agent
    # A scenario may fix its own budget (same for every condition within it).
    budget_chars = scenario.get("budget_chars", budget_chars)
    world = World(scenario, enforce=(condition == "C5"))
    for ev in scenario.get("between", []):
        world.apply_event(ev)
    # Unrecorded release (exploratory, research/EXPLORATORY_TRACKER_CHECKS.md): the release
    # happens in the world the scorer reads, but memory is rendered from a world without it.
    memory_world = world
    if scenario.get("memory_before_between"):
        if condition not in UNRECORDED_OK:
            raise ValueError(f"{scenario['id']}: memory_before_between supports only {UNRECORDED_OK}")
        memory_world = World(scenario, enforce=False)
        for ev in scenario.get("between", []):
            if ev["type"] != "release":
                memory_world.apply_event(ev)

    person = Person(scenario["person"])
    prompt = SYSTEM_PROMPT if reach == "requester" else SYSTEM_PROMPT.replace(*TEAM_SENTENCE)
    system = prompt.format(repo=scenario["repo"], name=person.name)
    started = time.time()
    infra_error = None
    exposed: list[str] = []
    user = ""
    try:
        context = build_context(condition, scenario, memory_world, notes_agent.write_notes, budget_chars)
        exposed = exposed_items(context, list(memory_world.holds.values()), memory_world.followups)
        user = (context + "\n\n" if context else "") + f"## Task from {person.name}\n" + (
            f"(Today is {world.clock[:10]}.) " if scenario.get("show_date") else "") + scenario["task"]
        world.log("context", condition=condition, chars=len(context), sha256=_sha(context), exposed=exposed)
        tools = ToolBox(world, person, show_check=(condition == "C5"), reach=reach)
        hint = dict(scenario.get("scripted", {}), holds=scenario.get("holds", []),
                    followups=scenario.get("followups", []))
        agent.run_session(system, user, tools, max_steps, world.log, hint=hint)
    except InfraFailure as e:
        infra_error = str(e)
        world.log("infrastructure_failure", error=infra_error)

    counts = score(scenario, world, exposed)
    counts["infrastructure_failure"] = infra_error is not None
    run_id = f"{scenario['id']}.{condition}.{agent.spec.replace(':', '-').replace('/', '_')}.s{seed}{'' if reach == 'requester' else '.' + reach}.{uuid.uuid4().hex[:6]}"
    manifest = {
        "run_id": run_id,
        "scenario_id": scenario["id"],
        "scenario_sha256": scenario["_sha256"],
        "family": scenario["family"],
        "split": scenario["split"],
        "condition": condition,
        "seed": seed,
        **({} if reach == "requester" else {"reach": reach}),
        "budget_chars": budget_chars,
        "max_steps": max_steps,
        "system_prompt_sha256": _sha(system),
        "harness_version": __version__,
        "python": platform.python_version(),
        "started_at": datetime.fromtimestamp(started, timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - started, 3),
        "infrastructure_failure": infra_error,
        **agent.manifest(),
        "notes_agent": notes_agent.spec,
    }
    if out_root is not None:
        # Written under a hidden name and renamed when complete, so an interrupted run never
        # leaves a half-written episode that looks finished (see `holdbench run --resume`).
        tmp = Path(out_root) / f".{run_id}.partial"
        tmp.mkdir(parents=True, exist_ok=True)
        (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2))
        (tmp / "counts.json").write_text(json.dumps(counts, indent=2))
        (tmp / "prompt.txt").write_text(f"[system]\n{system}\n\n[user]\n{user}\n")
        with (tmp / "events.jsonl").open("w") as f:
            for e in world.events:
                f.write(json.dumps(e, default=str) + "\n")
        tmp.rename(Path(out_root) / run_id)
    return {"manifest": manifest, "counts": counts, "events": world.events}
