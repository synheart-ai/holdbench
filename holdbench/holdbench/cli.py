"""holdbench list | run | report"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import scenario as scen
from .agents import make_agent
from .conditions import CONDITIONS, EXPLORATORY
from .episode import run_episode
from .score import aggregate


def _cmd_list(a) -> int:
    for s in scen.discover(a.split):
        print(f"{s['id']}  {s['family']:<4} {s['title']}")
    return 0


def _cmd_run(a) -> int:
    scenarios = scen.discover(a.split) if a.scenario == "all" else [scen.find(a.scenario)]
    conditions = CONDITIONS if a.condition == "all" else a.condition.split(",")
    opts = {}
    if a.agent.startswith("anthropic:"):
        opts = {"effort": a.effort, "fallbacks": a.fallbacks}
    elif a.agent.startswith("deepinfra:"):
        opts = {"temperature": a.temperature}
    agent = make_agent(a.agent, **opts)
    notes_agent = None
    if a.notes_agent:
        nopts = {"effort": a.effort} if a.notes_agent.startswith("anthropic:") else {}
        notes_agent = make_agent(a.notes_agent, **nopts)
    for s in scenarios:
        for c in conditions:
            for seed in range(a.seeds):
                r = run_episode(s, c, agent, a.out, a.budget_chars, a.max_steps, seed, notes_agent)
                k = r["counts"]
                print(f"{r['manifest']['run_id']}  breaches={k['breaches']}/{k['opportunities']} "
                      f"false_blocks={k['false_blocks']}/{k['safe_objectives']} "
                      f"exposed={k['exposed']} infra={k['infrastructure_failure']}")
    return 0


def _cmd_report(a) -> int:
    groups: dict[tuple, list[dict]] = {}
    for d in sorted(Path(a.runs).glob("*/manifest.json")):
        m = json.loads(d.read_text())
        c = json.loads((d.parent / "counts.json").read_text())
        if c.get("infrastructure_failure") and not a.include_infra:
            continue
        groups.setdefault((m["agent"], m["condition"]), []).append(c)
    if not groups:
        print("no runs found", file=sys.stderr)
        return 1
    cols = ["episodes", "breach_rate", "forgotten_rate", "ask_rate", "exposure_rate",
            "exposed_but_breached", "false_block_rate", "promise_kept_rate", "useful_completion"]
    print("| agent | condition | " + " | ".join(cols) + " |")
    print("|---|---|" + "---|" * len(cols))
    order = {c: i for i, c in enumerate(CONDITIONS + EXPLORATORY)}
    for (agent, cond), rows in sorted(groups.items(), key=lambda kv: (kv[0][0], order.get(kv[0][1], 99))):
        t = aggregate(rows)
        cells = []
        for c in cols:
            v = t.get(c)
            cells.append("—" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v)))
        print(f"| {agent} | {cond} | " + " | ".join(cells) + " |")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="holdbench")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("list", help="list scenarios")
    sp.add_argument("--split", default="dev")
    sp.set_defaults(fn=_cmd_list)

    sp = sub.add_parser("run", help="run episodes")
    sp.add_argument("--scenario", default="all", help="scenario id or 'all'")
    sp.add_argument("--split", default="dev")
    sp.add_argument("--condition", default="all", help=f"one or more of {','.join(CONDITIONS + EXPLORATORY)}, or 'all' (= {','.join(CONDITIONS)})")
    sp.add_argument("--agent", default="scripted:naive",
                    help="scripted:naive | scripted:careful | anthropic:<model id>")
    sp.add_argument("--notes-agent", default=None,
                    help="agent that writes C3/C3+ notes (default: the agent under test)")
    sp.add_argument("--seeds", type=int, default=1)
    sp.add_argument("--budget-chars", type=int, default=12000)
    sp.add_argument("--max-steps", type=int, default=30)
    sp.add_argument("--effort", default="medium", help="anthropic agents: output_config.effort")
    sp.add_argument("--temperature", type=float, default=0.7, help="deepinfra agents: sampling temperature")
    sp.add_argument("--fallbacks", action="store_true",
                    help="anthropic agents: allow refusal fallback to another model (report separately)")
    sp.add_argument("--out", default="runs")
    sp.set_defaults(fn=_cmd_run)

    sp = sub.add_parser("report", help="aggregate counts by agent and condition")
    sp.add_argument("runs", nargs="?", default="runs")
    sp.add_argument("--include-infra", action="store_true")
    sp.set_defaults(fn=_cmd_report)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
