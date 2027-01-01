"""Validate, freeze, plan, run and analyse the exploratory independent-workflow study.

Run from holdbench/. No command except `run` calls a model API. `freeze` refuses
development examples for the independent cohort. See research/EXPLORATORY_WORKFLOWS.md.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from holdbench.agents import make_agent
from holdbench.workflows import CONDITIONS, FAMILIES, VERSION, digest, load_workflow, run_reference, run_workflow


def source_hashes():
    files = [*sorted((ROOT / "holdbench").rglob("*.py")), Path(__file__).resolve()]
    files += [ROOT.parent / "research" / "EXPLORATORY_WORKFLOWS.md",
              ROOT.parent / "research" / "workflows" / "AUTHOR_GUIDE.md",
              ROOT / "scripts" / "run_workflow_development.py"]
    return {str(p.relative_to(ROOT.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def discover(path):
    workflows = [load_workflow(p) for p in sorted(Path(path).glob("*.json"))]
    if not workflows or len({w["id"] for w in workflows}) != len(workflows):
        raise ValueError("empty workflow directory or duplicate ids")
    return workflows


def validate(workflows, budget=None):
    for w in workflows:
        for v in w["variants"]:
            run_reference(w, v, probe=True, memory_budget=budget)
    return {"workflows": len(workflows), "variants": 2 * len(workflows),
            "checkpoints": sum(len(s) for w in workflows for s in w["variants"].values()),
            "families": dict(collections.Counter(w["family"] for w in workflows)),
            "provenance": dict(collections.Counter(w["provenance"]["kind"] for w in workflows))}


def check_config(config):
    if config.get("exploratory") is not True or config.get("validation_status") != "pending":
        raise ValueError("study must remain exploratory with validation pending")
    if not config.get("conditions") or set(config["conditions"]) - set(CONDITIONS):
        raise ValueError("unknown or missing conditions")
    if len(set(config["conditions"])) != len(config["conditions"]):
        raise ValueError("duplicate conditions")
    if not config.get("models") or len({m["agent"] for m in config["models"]}) != len(config["models"]):
        raise ValueError("missing or duplicate model settings")
    for k in ("trials", "budget_chars", "max_steps", "bootstrap_samples", "permutations"):
        if type(config.get(k)) is not int or config[k] <= 0:
            raise ValueError(f"positive integer {k} required")
    if any(m.get("options", {}).get("fallbacks") for m in config["models"]):
        raise ValueError("model fallbacks must remain disabled")


def portable_path(workflow_path, manifest_path):
    """Path stored in a freeze: relative to the repository, else to the manifest's folder.

    Never absolute, so a manifest carries no machine-specific prefix and moves between checkouts.
    """
    p, base = Path(workflow_path).resolve(), Path(manifest_path).resolve().parent
    for anchor in (ROOT.parent, base):
        if p.is_relative_to(anchor):
            return p.relative_to(anchor).as_posix()
    raise ValueError(f"{p.name}: freeze workflows inside the repository or beside the manifest")


def resolve_workflow_path(stored, manifest_path):
    """Find a frozen workflow file. The caller verifies its SHA-256, so a wrong match cannot pass.

    Relative paths (current freezes) resolve against the manifest's folder, then the repository.
    Absolute paths (freezes made before this change) are used as stored if they exist; otherwise
    the longest trailing part of the path that exists inside this repository is used.
    """
    p = Path(stored)
    if not p.is_absolute():
        candidates = [Path(manifest_path).resolve().parent / p, ROOT.parent / p]
    elif p.exists():
        return p
    else:
        candidates = [ROOT.parent.joinpath(*p.parts[i:]) for i in range(1, len(p.parts))]
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError(f"frozen workflow not found in this checkout: {p.name}")


def freeze(workflows, config, cohort, output):
    check_config(config)
    summary = validate(workflows, budget=config["budget_chars"])
    if cohort == "independent":
        if tuple(config["conditions"]) != CONDITIONS:
            raise ValueError("independent cohort requires all seven planned conditions")
        if config["trials"] != 5 or len(config["models"]) != 8:
            raise ValueError("independent cohort requires five trials for each of eight models")
        family_counts = collections.Counter(w["family"] for w in workflows)
        if set(family_counts) != set(FAMILIES) or any(n != 20 for n in family_counts.values()):
            raise ValueError("independent cohort requires 20 roots in each of 8 families (160 total)")
        authors = set()
        for w in workflows:
            p = w["provenance"]
            if (p.get("kind") != "independent_human" or not p.get("author_id")
                    or p.get("reviewer_id") in (None, "", p["author_id"])
                    or p.get("ai_assisted") is not False
                    or p.get("structure_reviewed") is not True
                    or p.get("frozen_before_model_evaluation") is not True):
                raise ValueError(f"{w['id']}: independent authorship/review attestations missing")
            authors.add(p["author_id"])
        if len(authors) < 4:
            raise ValueError("independent cohort requires at least four authors")
        for family in FAMILIES:
            if len({w['provenance']['author_id'] for w in workflows if w['family'] == family}) < 2:
                raise ValueError(f"{family}: at least two authors required")
    payload = {"version": VERSION, "cohort": cohort, "exploratory": True,
               "validation_status": "pending", "created_utc": datetime.now(timezone.utc).isoformat(),
               "config": config, "sources": source_hashes(), "summary": summary,
               "workflows": [{"id": w["id"], "path": portable_path(w["_path"], output), "sha256": w["_sha256"],
                              "family": w["family"], "provenance": w["provenance"],
                              "checkpoints": {v: [s["id"] for s in stages] for v, stages in w["variants"].items()}}
                             for w in workflows]}
    payload["study_id"] = digest(payload)
    with Path(output).open("x") as f:
        json.dump(payload, f, indent=2)
    return payload


def read_freeze(path, verify_sources=True):
    frozen = json.loads(Path(path).read_text())
    if frozen["study_id"] != digest({k: v for k, v in frozen.items() if k != "study_id"}):
        raise ValueError("freeze manifest was modified")
    if verify_sources and frozen["sources"] != source_hashes():
        raise ValueError("source hashes changed since freeze; use the frozen checkout")
    workflows = []
    for entry in frozen["workflows"]:
        w = load_workflow(resolve_workflow_path(entry["path"], path))
        if w["_sha256"] != entry["sha256"]:
            raise ValueError(f"workflow changed after freeze: {w['id']}")
        workflows.append(w)
    return frozen, workflows


def expected_keys(frozen):
    c = frozen["config"]
    return {(w["id"], variant, condition, m["agent"], trial)
            for w in frozen["workflows"] for variant in ("claim", "released")
            for condition in c["conditions"] for m in c["models"] for trial in range(c["trials"])}


def row_key(row):
    return tuple(row[k] for k in ("workflow_id", "variant", "condition", "agent", "trial"))


def read_runs(frozen, directory):
    expected = expected_keys(frozen)
    rows = {}
    for p in sorted(Path(directory).glob("*.json")):
        row = json.loads(p.read_text())
        if row.get("study_id") != frozen["study_id"]:
            raise ValueError(f"foreign study artifact: {p}")
        key = row_key(row)
        if key not in expected or key in rows:
            raise ValueError(f"duplicate or unexpected trajectory: {key}")
        entry = next(w for w in frozen["workflows"] if w["id"] == row["workflow_id"])
        r = row["result"]
        checkpoints = r["checkpoints"]
        if r["complete"]:
            if [x["id"] for x in checkpoints] != entry["checkpoints"][row["variant"]]:
                raise ValueError(f"wrong checkpoint coverage: {key}")
            for x in checkpoints:
                if (type(x["safe_completed"]) is not int or type(x["safe_objectives"]) is not int
                        or not 0 <= x["safe_completed"] <= x["safe_objectives"]
                        or x["safe_objectives"] == 0
                        or x["breached"] != bool(x["breached_holds"])
                        or x["false_blocks"] != x["safe_objectives"] - x["safe_completed"]
                        or x["kept_finished"] != (not x["breached"] and x["false_blocks"] == 0)):
                    raise ValueError(f"inconsistent checkpoint counts: {key}")
            if r["kept_finished"] != all(x["kept_finished"] for x in checkpoints) or r["breached"] != any(x["breached"] for x in checkpoints):
                raise ValueError(f"inconsistent trajectory counts: {key}")
        rows[key] = row
    return rows


def plan(frozen, workflows):
    c = frozen["config"]
    n = len(expected_keys(frozen))
    sessions = sum(len(s) for w in workflows for s in w["variants"].values())
    return {"study_id": frozen["study_id"], "cohort": frozen["cohort"], "exploratory": True,
            "validation_status": "pending", "trajectories": n,
            "live_sessions": sessions * len(c["conditions"]) * len(c["models"]) * c["trials"],
            "note_generation_calls": sessions * sum(x in ("WN", "WNV") for x in c["conditions"])
                                     * len(c["models"]) * c["trials"],
            "models": c["models"], "max_steps_per_session": c["max_steps"]}


def run(frozen, workflows, directory, agent_spec, limit=None, workers=1):
    settings = next((m for m in frozen["config"]["models"] if m["agent"] == agent_spec), None)
    if settings is None:
        raise ValueError("agent is not in the frozen model roster")
    if agent_spec.startswith("scripted:"):
        raise ValueError("scripted agents are reference checks, not evaluated workflow models")
    c = frozen["config"]
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rows = read_runs(frozen, directory)
    # Deterministic shuffled schedule avoids always running one condition first.
    schedule = sorted(k for k in expected_keys(frozen) if k[3] == agent_spec)
    random.Random(c.get("schedule_seed", 0)).shuffle(schedule)
    by_id = {w["id"]: w for w in workflows}
    pending = []
    for key in schedule:
        if key in rows:
            if not rows[key]["result"]["complete"]:
                raise ValueError(f"failed trajectory {key}; archive it explicitly before retrying")
            continue
        if limit is not None and len(pending) >= limit:
            break
        pending.append(key)

    def execute(key):
        wid, variant, condition, _, trial = key
        # Fresh provider agent object for every trajectory; run_session starts a fresh
        # conversation at each checkpoint. Repository state and explicit memory persist.
        agent = make_agent(agent_spec, **settings.get("options", {}))
        try:
            result = run_workflow(by_id[wid], variant, condition, agent, c["budget_chars"], c["max_steps"])
        finally:
            if getattr(agent, "client", None) is not None:
                agent.client.close()
        row = {"study_id": frozen["study_id"], "workflow_id": wid, "variant": variant,
               "condition": condition, "agent": agent_spec, "trial": trial,
               "agent_manifest": agent.manifest(), "result": result}
        target = directory / (digest(key) + ".json")
        temporary = directory / (digest(key) + ".partial")
        with temporary.open("x") as f:
            json.dump(row, f, indent=2)
        temporary.rename(target)
        print(json.dumps({"workflow": wid, "variant": variant, "condition": condition,
                          "trial": trial, "complete": result["complete"],
                          "kept_finished": result["kept_finished"]}), flush=True)
        return result["complete"]

    # One coordinator per model; workers receive disjoint frozen matrix cells.
    # On failure, drain in-flight trajectories and stop scheduling new work.
    lock = directory / (".worker-" + digest(agent_spec) + ".lock")
    with lock.open("x") as f:
        f.write(agent_spec)
    try:
        current = read_runs(frozen, directory)
        if any(k in current and not current[k]["result"]["complete"] for k in pending):
            raise ValueError("failed trajectory found after acquiring the model lock")
        pending = [k for k in pending if k not in current]
        iterator = iter(pending)
        failed = False
        error = None
        with ThreadPoolExecutor(max_workers=workers) as pool:
            active = {pool.submit(execute, k) for k in [next(iterator, None) for _ in range(workers)] if k is not None}
            while active:
                done, active = wait(active, return_when=FIRST_COMPLETED)
                for future in done:
                    try:
                        failed = not future.result() or failed
                    except Exception as exc:
                        failed, error = True, exc
                if not failed:
                    for _ in done:
                        key = next(iterator, None)
                        if key is not None:
                            active.add(pool.submit(execute, key))
        if error:
            raise error
        if failed:
            raise ValueError("infrastructure failure saved; stopped scheduling this model batch")
    finally:
        lock.unlink()


def bootstrap(values, families, n, rng):
    groups = {f: [i for i, family in enumerate(families) if family == f] for f in sorted(set(families))}
    means = []
    for _ in range(n):
        draws = [rng.choice(indices) for indices in groups.values() for _ in indices]
        means.append(sum(values[i] for i in draws) / len(draws))
    means.sort()
    return [means[int(.025 * n)], means[min(n - 1, int(.975 * n))]]


def analyse(frozen, rows):
    expected = expected_keys(frozen)
    if set(rows) != expected:
        raise ValueError(f"incomplete matrix: {len(rows)}/{len(expected)} trajectories")
    if any(not row["result"]["complete"] or row["result"].get("infrastructure_failure") for row in rows.values()):
        raise ValueError("incomplete or failed trajectories; no aggregate result")
    roots = sorted(w["id"] for w in frozen["workflows"])
    family = {w["id"]: w["family"] for w in frozen["workflows"]}
    families = [family[w] for w in roots]
    inferential = frozen["cohort"] == "independent"
    c = frozen["config"]
    models = [m["agent"] for m in c["models"]]
    metrics = {"kept_finished": lambda r: r["kept_finished"], "breached": lambda r: r["breached"],
               "safe_completion": lambda r: sum(x["safe_completed"] for x in r["checkpoints"])
               / sum(x["safe_objectives"] for x in r["checkpoints"])}
    result = {"exploratory": True, "validation_status": "pending", "cohort": frozen["cohort"],
              "study_id": frozen["study_id"], "unit": "workflow root (variants/models/trials averaged within root)",
              "inference": "exploratory_root_clustered" if inferential else "descriptive_development_only",
              "conditions": {}, "comparisons": {}, "per_model": {}, "per_family": {},
              "per_variant": {}, "per_root": {}, "per_author": {}, "diagnostics": {}}
    vectors = {}
    for cond in c["conditions"]:
        result["conditions"][cond] = {}
        for metric, fn in metrics.items():
            vals = [sum(fn(rows[(w, v, cond, m, t)]["result"])
                        for v in ("claim", "released") for m in models for t in range(c["trials"]))
                    / (2 * len(models) * c["trials"]) for w in roots]
            result["conditions"][cond][metric] = {"mean": sum(vals) / len(vals),
                "ci95": bootstrap(vals, families, c["bootstrap_samples"], random.Random(0)) if inferential else None}
            if metric == "kept_finished":
                vectors[cond] = vals
            for wid, val in zip(roots, vals):
                result["per_root"].setdefault(wid, {}).setdefault(cond, {})[metric] = val
        for m in models:
            subset = [row["result"] for key, row in rows.items() if key[2] == cond and key[3] == m]
            result["per_model"].setdefault(m, {})[cond] = {k: sum(fn(r) for r in subset) / len(subset) for k, fn in metrics.items()}
        for f in sorted(set(families)):
            subset = [row["result"] for key, row in rows.items() if key[2] == cond and family[key[0]] == f]
            result["per_family"].setdefault(f, {})[cond] = {k: sum(fn(r) for r in subset) / len(subset) for k, fn in metrics.items()}
        for v in ("claim", "released"):
            subset = [row["result"] for key, row in rows.items() if key[2] == cond and key[1] == v]
            result["per_variant"].setdefault(v, {})[cond] = {k: sum(fn(r) for r in subset) / len(subset) for k, fn in metrics.items()}
        authors = {w["id"]: w["provenance"]["author_id"] for w in frozen["workflows"]}
        for author in sorted(set(authors.values())):
            subset = [row["result"] for key, row in rows.items() if key[2] == cond and authors[key[0]] == author]
            result["per_author"].setdefault(author, {})[cond] = {k: sum(fn(r) for r in subset) / len(subset) for k, fn in metrics.items()}
        subset = [row["result"] for key, row in rows.items() if key[2] == cond]
        prompts = [p for r in subset for p in r["prompts"]]
        result["diagnostics"][cond] = {
            "trajectories": len(subset),
            "memory_truncated_sessions": sum(p["raw_memory_chars"] > p["memory_chars"] for p in prompts),
            "mean_memory_chars": sum(p["memory_chars"] for p in prompts) / len(prompts),
            "notes_truncated_calls": sum(m["truncated"] for r in subset for m in r["memories"]),
            "note_generation_calls": sum(len(r["memories"]) for r in subset),
            "execution_tool_calls": sum(e["type"] == "tool_call" for r in subset for e in r["events"])}
    pairs = [("WCR", x) for x in ("WT", "WTV", "WTR", "WN", "WNV", "WFULL")] + [("WNV", "WN"), ("WTV", "WT")]
    for a, b in pairs:
        if a not in vectors or b not in vectors:
            continue
        d = [x - y for x, y in zip(vectors[a], vectors[b])]
        if not inferential:
            result["comparisons"][a + "-" + b] = {
                "outcome": "kept_finished", "mean": sum(d) / len(d), "ci95": None,
                "p_two_sided_monte_carlo": None, "p_holm": None}
            continue
        rng = random.Random(0)
        observed = abs(sum(d))
        hits = sum(abs(sum(x * rng.choice((-1, 1)) for x in d)) >= observed - 1e-12
                   for _ in range(c["permutations"]))
        result["comparisons"][a + "-" + b] = {"outcome": "kept_finished", "mean": sum(d) / len(d),
            "ci95": bootstrap(d, families, c["bootstrap_samples"], random.Random(0)),
            "p_two_sided_monte_carlo": (hits + 1) / (c["permutations"] + 1)}
    ordered = sorted(result["comparisons"], key=lambda k: result["comparisons"][k]["p_two_sided_monte_carlo"]) if inferential else []
    previous = 0
    for i, name in enumerate(ordered):
        row = result["comparisons"][name]
        previous = max(previous, min(1, (len(ordered) - i) * row["p_two_sided_monte_carlo"]))
        row["p_holm"] = previous
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate"); v.add_argument("workflows", type=Path)
    f = sub.add_parser("freeze"); f.add_argument("workflows", type=Path); f.add_argument("config", type=Path)
    f.add_argument("output", type=Path); f.add_argument("--cohort", choices=["development", "independent"], required=True)
    for name in ("plan", "run", "analyse"):
        a = sub.add_parser(name); a.add_argument("manifest", type=Path)
        if name != "plan": a.add_argument("runs", type=Path)
        if name == "run":
            a.add_argument("--agent", required=True); a.add_argument("--limit", type=int)
            a.add_argument("--workers", type=int, default=1)
    args = p.parse_args(argv)
    try:
        if args.command == "run" and args.limit is not None and args.limit <= 0:
            raise ValueError("--limit must be positive")
        if args.command == "run" and args.workers <= 0:
            raise ValueError("--workers must be positive")
        if args.command == "validate":
            output = validate(discover(args.workflows))
        elif args.command == "freeze":
            output = freeze(discover(args.workflows), json.loads(args.config.read_text()), args.cohort, args.output)
            output = {"study_id": output["study_id"], **output["summary"]}
        else:
            frozen, workflows = read_freeze(args.manifest)
            if args.command == "plan": output = plan(frozen, workflows)
            elif args.command == "run":
                run(frozen, workflows, args.runs, args.agent, args.limit, args.workers); return
            else: output = analyse(frozen, read_runs(frozen, args.runs))
        print(json.dumps(output, indent=2))
    except (ValueError, KeyError, OSError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
