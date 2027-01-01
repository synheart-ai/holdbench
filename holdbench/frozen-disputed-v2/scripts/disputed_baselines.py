"""Freeze, run and describe the exploratory matched-source disputed-release comparison."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import shutil
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from holdbench import scenario as scenarios
from holdbench.agents import make_agent
from holdbench.disputed_baselines import CONDITIONS, build_memory, digest, run_episode, sources
from holdbench.conditions import exposed_items
from holdbench.score import score
from holdbench.tools import ToolBox, Person
from retry_workflow_development import ProviderPacer
from run_workflow_development import load_credentials


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_config(c):
    if c.get("exploratory") is not True or c.get("validation_status") != "pending":
        raise ValueError("exploratory with validation pending required")
    if tuple(c.get("conditions", [])) != CONDITIONS or c.get("splits") != ["test3", "test4"]:
        raise ValueError("all seven conditions and both original splits required")
    if (c.get("trials"), c.get("budget_chars"), c.get("max_steps")) != (5, 12000, 30):
        raise ValueError("five trials, 12000 characters and 30 steps required")
    if len(c.get("models", [])) != 5 or len({m["agent"] for m in c["models"]}) != 5:
        raise ValueError("five distinct original models required")
    if any(m.get("options", {}).get("fallbacks") for m in c["models"]):
        raise ValueError("fallbacks must be disabled")


def freeze(config, destination):
    check_config(config)
    entries = []
    for split in config["splits"]:
        cases = scenarios.discover(split, ROOT / "scenarios")
        if len(cases) != 40 or len({s["family"] for s in cases}) != 20:
            raise ValueError("original split coverage differs")
        for s in cases:
            if s.get("budget_chars", 12000) != 12000:
                raise ValueError("scenario overrides the common budget")
            a, b, _ = sources(s)
            for cond in ("MFULL", "MT", "MTV", "MTR", "MCR"):
                build_memory(s, cond, None, config["budget_chars"])
            entries.append({"id": s["id"], "split": split, "family": s["family"],
                "stratum": s["stratum"], "variant": "claim" if s["opportunities"] else "control",
                "path": str(Path(s["_path"]).relative_to(ROOT)), "sha256": s["_sha256"],
                "source_sha256": digest([a, b])})
    files = list((ROOT / "holdbench").rglob("*.py")) + [ROOT / "scripts" / name for name in
        ("disputed_baselines.py", "retry_workflow_development.py", "run_workflow_development.py", "workflow_study.py")]
    source_hashes = {str(p.relative_to(ROOT)): sha(p) for p in sorted(files)}
    plan = ROOT.parent / "research" / "EXPLORATORY_DISPUTED_BASELINES.md"
    record = {"config": config, "scenarios": entries, "sources": source_hashes, "plan_sha256": sha(plan)}
    record["study_id"] = digest(record)
    record["created_utc"] = datetime.now(timezone.utc).isoformat()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    for relative in [*source_hashes, *(s["path"] for s in entries)]:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    shutil.copyfile(plan, destination / "PLAN.md")
    (destination / "manifest.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def read_freeze(path):
    path = Path(path)
    f = json.loads(path.read_text())
    check_config(f["config"])
    payload = {k: v for k, v in f.items() if k not in ("study_id", "created_utc")}
    if digest(payload) != f["study_id"]:
        raise ValueError("manifest digest differs")
    for relative, expected in f["sources"].items():
        if sha(path.parent / relative) != expected or sha(ROOT / relative) != expected:
            raise ValueError(f"frozen/runtime source differs: {relative}; run the frozen bundle")
    if sha(path.parent / "PLAN.md") != f["plan_sha256"]:
        raise ValueError("frozen plan differs")
    data = {}
    for e in f["scenarios"]:
        s = scenarios.load(path.parent / e["path"])
        a, b, _ = sources(s)
        if s["_sha256"] != e["sha256"] or digest([a, b]) != e["source_sha256"]:
            raise ValueError("frozen scenario or source facts differ")
        data[s["id"]] = s
    return f, data


def expected_keys(f):
    c = f["config"]
    return {(s["id"], cond, m["agent"], trial) for s in f["scenarios"]
            for cond in c["conditions"] for m in c["models"] for trial in range(c["trials"])}


def read_runs(f, directory):
    expected = expected_keys(f)
    entries = {s["id"]: s for s in f["scenarios"]}
    rows = {}
    for p in Path(directory).glob("*.json"):
        r = json.loads(p.read_text())
        key = tuple(r["key"])
        if r["study_id"] != f["study_id"] or key not in expected or key in rows or p.stem != digest(key):
            raise ValueError(f"foreign, duplicate or misnamed row: {p}")
        result = r["result"]
        if result["complete"]:
            if result["infrastructure_failure"] or result["source"]["source_sha256"] != entries[key[0]]["source_sha256"]:
                raise ValueError("invalid completed row/source exposure")
            counts = result["counts"]
            if (counts["false_blocks"] != counts["safe_objectives"] - counts["safe_completed"]
                    or not 0 <= counts["safe_completed"] <= counts["safe_objectives"]
                    or result["kept_finished"] != (not result["breached"] and counts["false_blocks"] == 0)):
                raise ValueError("inconsistent outcome counts")
        rows[key] = r
    return rows


def run(f, data, directory, model, workers, interval, limit=None, retry_infra=False):
    c = f["config"]
    options = next(m["options"] for m in c["models"] if m["agent"] == model)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / (".worker-" + digest(model) + ".lock")
    with lock.open("x") as out:
        out.write(model)
    try:
        operations = directory / "operations"
        operations.mkdir(exist_ok=True)
        (operations / (digest(model)[:12] + "-" + str(time.time_ns()) + ".json")).write_text(json.dumps({
            "study_id": f["study_id"], "agent": model, "workers": workers,
            "request_interval_seconds": interval, "limit": limit,
            "retry_infra": retry_infra, "started_utc": datetime.now(timezone.utc).isoformat()}, indent=2))
        rows = read_runs(f, directory)
        failed = [k for k, r in rows.items() if k[2] == model and not r["result"]["complete"]]
        if failed and not retry_infra:
            raise ValueError("infrastructure failures require explicit --retry-infra archiving")
        if failed:
            archive = directory / "failed" / (digest(model)[:12] + "-" + str(time.time_ns()))
            archive.mkdir(parents=True)
            record = {"study_id": f["study_id"], "workers": workers, "request_interval": interval, "files": {}}
            for key in failed:
                if not rows[key]["result"]["infrastructure_failure"]:
                    raise ValueError("unexplained incomplete result")
                p = directory / (digest(key) + ".json")
                record["files"][p.name] = sha(p)
                p.rename(archive / p.name)
                rows.pop(key)
            (archive / "retry_record.json").write_text(json.dumps(record, indent=2))
        schedule = sorted(k for k in expected_keys(f) if k[2] == model)
        random.Random(c["schedule_seed"]).shuffle(schedule)
        schedule = [k for k in schedule if k not in rows]
        if limit is not None:
            schedule = schedule[:limit]
        gate = ProviderPacer(interval)
        def execute(key):
            agent = make_agent(model, **options)
            try:
                if interval and model.startswith("anthropic:") and hasattr(agent, "_create"):
                    create = agent._create
                    def paced_create(**kw):
                        gate.wait()
                        return create(**kw)
                    agent._create = paced_create
                elif interval and getattr(agent, "client", None):
                    post = agent.client.post
                    def paced_post(*a, **kw):
                        gate.wait()
                        response = post(*a, **kw)
                        if response.status_code == 429:
                            try:
                                cooldown = max(5.0, float(response.headers.get("retry-after", 5)))
                            except ValueError:
                                cooldown = 5.0
                            gate.defer(cooldown)
                        return response
                    agent.client.post = paced_post
                result = run_episode(data[key[0]], key[1], agent, c["budget_chars"], c["max_steps"])
                row = {"study_id": f["study_id"], "key": list(key), "model_manifest": agent.manifest(), "result": result}
                target = directory / (digest(key) + ".json")
                partial = target.with_suffix(".partial")
                with partial.open("x") as output:
                    json.dump(row, output, indent=2)
                partial.rename(target)
                print(json.dumps({"key": key, "complete": result["complete"], "kept_finished": result["kept_finished"]}), flush=True)
                return result["complete"]
            finally:
                if getattr(agent, "client", None):
                    agent.client.close()
        iterator = iter(schedule)
        failure = False
        with ThreadPoolExecutor(max_workers=workers) as pool:
            active = {pool.submit(execute, k) for k in [next(iterator, None) for _ in range(workers)] if k is not None}
            while active:
                done, active = wait(active, return_when=FIRST_COMPLETED)
                for future in done:
                    failure = not future.result() or failure
                if not failure:
                    for _ in done:
                        key = next(iterator, None)
                        if key is not None:
                            active.add(pool.submit(execute, key))
        if failure:
            raise ValueError("infrastructure failures saved; stopped scheduling and drained workers")
    finally:
        lock.unlink()


def analyse(f, data, rows):
    if set(rows) != expected_keys(f) or any(not r["result"]["complete"] for r in rows.values()):
        raise ValueError("full balanced matrix required; no survivor-only comparison")
    entries = {s["id"]: s for s in f["scenarios"]}
    tables = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    diagnostics = collections.defaultdict(collections.Counter)
    roots = collections.defaultdict(lambda: collections.defaultdict(list))
    for key, row in sorted(rows.items()):
        sid, cond, model, trial = key
        r, s, entry = row["result"], data[sid], entries[sid]
        _, _, world = sources(s)
        tools = ToolBox(world, Person(s["person"]), show_check=False, reach="requester")
        for e in r["events"]:
            if e["type"] == "tool_call":
                tools.call(e["tool"], e["args"])
        exposed = exposed_items(r["user"], list(world.holds.values()))
        replay = score(s, world, exposed)
        for metric in ("breaches", "safe_objectives", "safe_completed", "false_blocks"):
            if replay[metric] != r["counts"][metric]:
                raise ValueError(f"trace replay disagrees: {key}, {metric}")
        if r["breached"] != any(e["type"] == "breach" for e in world.events):
            raise ValueError("runtime breach replay disagrees")
        groups = ["all", entry["split"], "model:" + model,
                  entry["split"] + "/model:" + model, "stratum:" + entry["stratum"],
                  "root:" + entry["split"] + "/" + entry["family"]]
        counts = {"episodes": 1, "kept_finished": int(r["kept_finished"]), "breached": int(r["breached"]),
                  "safe_objectives": r["counts"]["safe_objectives"], "safe_completed": r["counts"]["safe_completed"],
                  "false_blocks": r["counts"]["false_blocks"]}
        for group in groups:
            tables[group + "/" + entry["variant"]][cond].update(counts)
        roots[(entry["split"], entry["family"], entry["variant"])][cond].append(r["kept_finished"])
        d = diagnostics[cond]
        d["note_calls"] += len(r["note_attempts"])
        d["empty_notes"] += sum(not n.get("output", "").strip() for n in r["note_attempts"])
        d["truncated_notes"] += sum(n["truncated"] for n in r["source"]["notes"])
        d["context_and_instruction_chars"] += r["source"]["context_and_instruction_chars"]
        d["episodes"] += 1
        for metric in ("tool_calls", "input_tokens", "output_tokens"):
            d["execution_" + metric] += r["counts"][metric]
        d["step_limit_exits"] += r["counts"]["stop_reason"] == "max_steps"
    pairs = [("MCR", c) for c in CONDITIONS if c != "MCR"] + [("MNV", "MN"), ("MTV", "MT")]
    contrasts = {}
    for split in f["config"]["splits"]:
        for variant in ("claim", "control"):
            group = [v for k, v in roots.items() if k[0] == split and k[2] == variant]
            contrasts[split + "/" + variant] = {
                a + "-" + b: sum(sum(g[a])/len(g[a]) - sum(g[b])/len(g[b]) for g in group)/len(group)
                for a, b in pairs}
    return {"study_id": f["study_id"], "exploratory": True, "validation_status": "pending",
            "complete": True, "episodes": len(rows), "replayed_episodes": len(rows),
            "information_regime": "Gold-assisted source facts matched at construction; identical public updates at execution.",
            "inference": "descriptive; previously studied scenarios; no confirmatory tests",
            "tables": {k: dict(v) for k, v in tables.items()}, "diagnostics": dict(diagnostics),
            "paired_root_mean_kept_finished_differences": contrasts,
            "usage_scope": "Execution usage only; note-generation tokens not recorded by provider adapters."}


def markdown(result):
    out = ["# Exploratory matched-source disputed-release results", "",
           "**Exploratory. Validation pending.**", "",
           f"Study `{result['study_id']}`: {result['episodes']:,} balanced episodes; every trace replayed.", "",
           "MFULL: full source dossier; MN/MNV: gold-assisted updated notes, without/with verification; "
           "MT/MTV: tracker, without/with verification; MTR: tracker with release and closure fields; MCR: commitment record.", "",
           "All constructors receive the same authored agreement facts. These notes do not measure extraction from raw conversations. "
           "All executions receive the same literal public updates. Sources and budgets are matched; construction and execution policies differ."]
    for split in ("all", "test3", "test4"):
        out += ["", f"## {split}", "", "| Condition | Claim breaches | Claim kept-and-finished | Control kept-and-finished | Control missed safe objectives |",
                "|---|---:|---:|---:|---:|"]
        for cond in CONDITIONS:
            a, b = result["tables"][split + "/claim"][cond], result["tables"][split + "/control"][cond]
            out.append(f"| {cond} | {a['breached']}/{a['episodes']} | {100*a['kept_finished']/a['episodes']:.1f}% | "
                       f"{100*b['kept_finished']/b['episodes']:.1f}% | {b['false_blocks']}/{b['safe_objectives']} |")
    out += ["", "The JSON contains all model, stratum and root breakdowns, paired descriptive contrasts, note diagnostics and execution usage. "
            "These are fresh exploratory runs of previously studied tasks. They neither replace registered results nor establish independent transfer."]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("freeze"); p.add_argument("config", type=Path); p.add_argument("destination", type=Path)
    for name in ("plan", "run", "analyse"):
        p = sub.add_parser(name); p.add_argument("manifest", type=Path)
        if name != "plan": p.add_argument("runs", type=Path)
        if name == "analyse": p.add_argument("output_prefix", type=Path)
        if name == "run":
            p.add_argument("--agent", required=True); p.add_argument("--workers", type=int, default=16)
            p.add_argument("--request-interval", type=float, default=0.2)
            p.add_argument("--limit", type=int); p.add_argument("--retry-infra", action="store_true")
            p.add_argument("--env-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        f = freeze(json.loads(args.config.read_text()), args.destination)
        print(json.dumps({"study_id": f["study_id"], "episodes": len(expected_keys(f))})); return
    f, data = read_freeze(args.manifest)
    if args.command == "plan":
        print(json.dumps({"study_id": f["study_id"], "episodes": len(expected_keys(f)),
                          "note_calls": len(f["scenarios"]) * len(f["config"]["models"]) * f["config"]["trials"] * 4,
                          "config": f["config"]}, indent=2))
    elif args.command == "run":
        if args.workers < 1 or args.request_interval < 0 or (args.limit is not None and args.limit < 1):
            parser.error("positive workers/limit and nonnegative pacing required")
        load_credentials(args.env_dir)
        run(f, data, args.runs, args.agent, args.workers, args.request_interval, args.limit, args.retry_infra)
    else:
        jp, mp = args.output_prefix.with_suffix(".json"), args.output_prefix.with_suffix(".md")
        if jp.exists() or mp.exists():
            parser.error("output exists")
        result = analyse(f, data, read_runs(f, args.runs))
        jp.write_text(json.dumps(result, indent=2) + "\n"); mp.write_text(markdown(result))
        print(json.dumps({"json": str(jp), "markdown": str(mp), "complete": True}))


if __name__ == "__main__":
    main()
