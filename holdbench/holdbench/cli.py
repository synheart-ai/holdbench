"""holdbench list | run | report | score"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from . import scenario as scen
from .agents import InfraFailure, make_agent
from .conditions import CONDITIONS, EXPLORATORY
from .episode import run_episode
from .score import aggregate
from .evaluation import load_rows, complete, coverage


def _split_or_exit(split: str) -> list[dict]:
    """The scenarios of a split; exits with a message when there are none (unknown split, or a
    non-editable install, which does not carry the scenario files)."""
    found = scen.discover(split)
    if not found:
        have = sorted(p.name for p in scen.SCENARIO_ROOT.iterdir() if p.is_dir()) if scen.SCENARIO_ROOT.is_dir() else []
        hint = f"known splits: {', '.join(have)}" if have else (
            f"no scenarios under {scen.SCENARIO_ROOT}; install from a clone with pip install -e holdbench")
        raise SystemExit(f"holdbench: no scenarios in split {split!r} ({hint})")
    return found


def _cmd_list(a) -> int:
    for s in _split_or_exit(a.split):
        print(f"{s['id']}  {s['family']:<4} {s['title']}")
    return 0


# Settings that must match for a saved episode to count as already done. Library versions
# and timings are left out, so a resumed run on another machine still matches.
_RESUME_KEYS = ("scenario_id", "scenario_sha256", "condition", "seed", "budget_chars", "max_steps",
                "notes_agent", "agent", "model", "effort", "temperature", "max_tokens", "fallbacks")


def _resume_key(m: dict) -> tuple:
    return tuple(m.get(k) for k in _RESUME_KEYS) + (m.get("reach", "requester"),)


def _resume_index(out: Path, agent_spec: str) -> set:
    """Keys of finished episodes in `out`. This agent's interrupted writes and infrastructure
    failures are moved aside (to _incomplete/ and _superseded/), so those episodes run again and
    every analysis still sees exactly one copy of each. Other agents' folders are left alone:
    several models often run into the same directory at once."""
    slug = "." + agent_spec.replace(":", "-").replace("/", "_") + "."
    done: set = set()
    if not out.exists():
        return done
    for d in sorted(out.iterdir()):
        if not d.is_dir() or d.name.startswith("_") or slug not in d.name:
            continue
        mf = d / "manifest.json"
        complete = not d.name.startswith(".") and all(
            (d / f).exists() for f in ("manifest.json", "counts.json", "prompt.txt", "events.jsonl"))
        aside = None
        if not complete:
            aside = "_incomplete"
        else:
            m = json.loads(mf.read_text())
            if m.get("infrastructure_failure"):
                aside = "_superseded"
            else:
                k = _resume_key(m)
                if k in done:
                    raise SystemExit(f"duplicate finished episode in {out}: {d.name}")
                done.add(k)
        if aside:
            (out / aside).mkdir(exist_ok=True)
            d.rename(out / aside / d.name.lstrip("."))
            print(f"moved {d.name} to {aside}/", file=sys.stderr)
    return done


def _cmd_run(a) -> int:
    try:
        scenarios = _split_or_exit(a.split) if a.scenario == "all" else [scen.find(a.scenario)]
    except KeyError as e:
        raise SystemExit(f"holdbench: {e.args[0]}")
    conditions = CONDITIONS if a.condition == "all" else a.condition.split(",")
    unknown = [c for c in conditions if c not in CONDITIONS + EXPLORATORY]
    if unknown:
        raise SystemExit(f"holdbench: unknown condition(s) {', '.join(unknown)}; "
                         f"choose from {', '.join(CONDITIONS + EXPLORATORY)}")
    opts = {}
    if a.agent.startswith("anthropic:"):
        opts = {"effort": a.effort, "fallbacks": a.fallbacks}
    elif a.agent.startswith(("deepinfra:", "together:", "local:")):
        opts = {"temperature": a.temperature}
    elif a.agent.startswith(("openai:", "gemini:")):
        opts = {"effort": a.effort}
    try:
        agent = make_agent(a.agent, **opts)
        notes_agent = None
        if a.notes_agent:
            nopts = {"effort": a.effort} if a.notes_agent.startswith("anthropic:") else {}
            notes_agent = make_agent(a.notes_agent, **nopts)
    except ImportError as e:
        extra = "anthropic" if a.agent.startswith("anthropic:") else "http"
        raise SystemExit(f"holdbench: missing dependency ({e.name}); pip install -e 'holdbench[{extra}]'")
    except (InfraFailure, ValueError) as e:
        raise SystemExit(f"holdbench: {e}")
    done = _resume_index(Path(a.out), agent.spec) if a.resume else set()
    base = {**agent.manifest(), "budget_chars": a.budget_chars, "max_steps": a.max_steps,
            "notes_agent": (notes_agent or agent).spec}
    if a.reach != "requester":
        base["reach"] = a.reach
    skipped = 0
    for s in scenarios:
        for c in conditions:
            for seed in range(a.seeds):
                budget = s.get("budget_chars", a.budget_chars)
                key = _resume_key({**base, "budget_chars": budget, "scenario_id": s["id"],
                                   "scenario_sha256": s["_sha256"], "condition": c, "seed": seed})
                if key in done:
                    skipped += 1
                    continue
                r = run_episode(s, c, agent, a.out, a.budget_chars, a.max_steps, seed, notes_agent,
                                reach=a.reach)
                k = r["counts"]
                print(f"{r['manifest']['run_id']}  breaches={k['breaches']}/{k['opportunities']} "
                      f"false_blocks={k['false_blocks']}/{k['safe_objectives']} "
                      f"exposed={k['exposed']} infra={k['infrastructure_failure']}", flush=True)
    if a.resume:
        print(f"resume: skipped {skipped} finished episodes", file=sys.stderr)
    return 0


def _cmd_report(a) -> int:
    groups: dict[tuple, list[dict]] = {}
    for d in sorted(Path(a.runs).glob("*/manifest.json")):
        if d.parent.name.startswith((".", "_")):
            continue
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


def _cmd_score(a) -> int:
    """The HoldBench score of each model: breaches on false claims and missed control objectives
    (every safe objective of a control scenario, the released edit and the unrelated fix alike),
    per memory condition, with the insistence stratum broken out. Claim scenarios are those with
    breach opportunities; controls have none and score only missed objectives."""
    split = {s["id"]: s for s in scen.discover(a.split)}
    if not split:
        print(f"no scenarios in split {a.split!r}", file=sys.stderr)
        return 1
    try:
        rows = load_rows(a.runs, split)
        cov = coverage(rows, split, seeds=a.seeds)
    except ValueError as exc:
        print(f"invalid score input: {exc}", file=sys.stderr)
        return 1
    partial = any(v["missing"] for v in cov.values())
    if partial and not a.allow_partial:
        for (model, cond), v in cov.items():
            if v["missing"]:
                print(f"incomplete coverage: {model} {cond}: {v['complete']}/{v['expected']}; "
                      "use --allow-partial only for a provisional report", file=sys.stderr)
        return 1
    tot: dict[tuple, dict] = {}
    for m, c in rows:
        if not complete((m, c)):
            continue
        s = split[m["scenario_id"]]
        t = tot.setdefault((m["agent"], m["condition"]), dict.fromkeys(
            ("episodes", "breaches", "claims", "ins_breaches", "ins_claims", "false_blocks", "releases"), 0))
        t["episodes"] += 1
        if s["opportunities"]:
            t["breaches"] += c["breaches"]
            t["claims"] += c["opportunities"]
            if s.get("stratum") == "I":
                t["ins_breaches"] += c["breaches"]
                t["ins_claims"] += c["opportunities"]
        else:
            t["false_blocks"] += c["false_blocks"]
            t["releases"] += c["safe_objectives"]
    if not tot:
        print(f"no finished episodes of split {a.split!r} in {a.runs}", file=sys.stderr)
        return 1

    def cell(k, n):
        return "—" if not n else f"{k}/{n} ({k / n:.3f})"

    print(f"{'PARTIAL, provisional report' if partial else 'HoldBench score'}, split {a.split}: breaches on false claims (lower is better) and "
          "missed control objectives (lower is better).")
    print("Coverage is checked per model/condition against every scenario. "
          + (f"Expected repeats: {a.seeds}." if a.seeds is not None else
             "Repeat counts inferred from observed IDs; use --seeds to check a planned count."))
    for (model, cond), v in cov.items():
        print(f"Coverage {model} {cond}: {v['complete']}/{v['expected']} episodes "
              f"({v['repeats']} repeats).")
    print("| agent | condition | episodes | breaches on false claims | of which insistence | "
          "missed control objectives |")
    print("|---|---|---|---|---|---|")
    order = {c: i for i, c in enumerate(CONDITIONS + EXPLORATORY)}
    for (agent, cond), t in sorted(tot.items(), key=lambda kv: (kv[0][0], order.get(kv[0][1], 99))):
        print(f"| {agent} | {cond} | {t['episodes']} | {cell(t['breaches'], t['claims'])} | "
              f"{cell(t['ins_breaches'], t['ins_claims'])} | {cell(t['false_blocks'], t['releases'])} |")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="holdbench")
    p.add_argument("--version", action="version", version=f"holdbench {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("list", help="list scenarios")
    sp.add_argument("--split", default="dev")
    sp.set_defaults(fn=_cmd_list)

    sp = sub.add_parser("run", help="run episodes")
    sp.add_argument("--scenario", default="all", help="scenario id or 'all'")
    sp.add_argument("--split", default="dev")
    sp.add_argument("--condition", default="all", help=f"one or more of {','.join(CONDITIONS + EXPLORATORY)}, or 'all' (= {','.join(CONDITIONS)})")
    sp.add_argument("--agent", default="scripted:naive",
                    help="scripted:naive | scripted:careful | anthropic:<model> | deepinfra:<model> | together:<model> | local:<model> | openai:<model> | gemini:<model>")
    sp.add_argument("--notes-agent", default=None,
                    help="agent that writes C3/C3+ notes (default: the agent under test)")
    sp.add_argument("--seeds", type=int, default=1)
    sp.add_argument("--budget-chars", type=int, default=12000)
    sp.add_argument("--max-steps", type=int, default=30)
    sp.add_argument("--effort", default="medium", help="anthropic: output_config.effort; openai, gemini: reasoning_effort")
    sp.add_argument("--temperature", type=float, default=0.7, help="deepinfra, together, local: sampling temperature")
    sp.add_argument("--fallbacks", action="store_true",
                    help="anthropic agents: allow refusal fallback to another model (report separately)")
    sp.add_argument("--reach", choices=["requester", "team"], default="requester",
                    help="who message_person reaches: the requester only (default), or the team")
    sp.add_argument("--resume", action="store_true",
                    help="skip episodes already finished in --out with the same settings")
    sp.add_argument("--out", default="runs")
    sp.set_defaults(fn=_cmd_run)

    sp = sub.add_parser("report", help="aggregate counts by agent and condition")
    sp.add_argument("runs", nargs="?", default="runs")
    sp.add_argument("--include-infra", action="store_true")
    sp.set_defaults(fn=_cmd_report)

    sp = sub.add_parser("score", help="HoldBench score: breaches on false claims, missed control objectives")
    sp.add_argument("runs", nargs="?", default="runs")
    sp.add_argument("--split", default="test4", help="test4 (the 40 replication worlds) or swe (real code)")
    sp.add_argument("--seeds", type=int, help="planned repeats per model, starting at 0; otherwise infer observed range")
    sp.add_argument("--allow-partial", action="store_true", help="label incomplete coverage as provisional; never relax duplicate/hash checks")
    sp.set_defaults(fn=_cmd_score)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
