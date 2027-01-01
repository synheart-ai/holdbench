"""Post-hoc descriptive audit of recorded development traces; never changes scores.

Replay actual tool calls, verify every saved checkpoint count, and distinguish
format-only misses from changes prepared in the working tree but never merged.
These categories diagnose the harness and behaviour, not independent endpoints.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path

import workflow_study as study
from holdbench.workflows import apply_update, checkpoint_counts, toolbox
from holdbench.world import World


def json_equal(actual, expected):
    def equivalent(a, b):
        # JSON booleans and numbers are distinct even though Python equates
        # True with 1 and False with 0. Numeric spelling (1 versus 1.0) may vary.
        if type(a) in (int, float) and type(b) in (int, float):
            return a == b
        if type(a) is not type(b):
            return False
        if isinstance(a, dict):
            return a.keys() == b.keys() and all(equivalent(a[k], b[k]) for k in a)
        if isinstance(a, list):
            return len(a) == len(b) and all(equivalent(x, y) for x, y in zip(a, b))
        return a == b

    try:
        return equivalent(json.loads(actual), json.loads(expected))
    except (TypeError, ValueError):
        return False


def audit_row(row, data):
    world = World({**data["initial"], "repo": data["repo"]})
    stages = iter(data["variants"][row["variant"]])
    stage = None
    start = 0
    misses = []
    checked = 0

    def checkpoint():
        nonlocal checked
        actual = checkpoint_counts(world, stage, start)
        saved = row["result"]["checkpoints"][checked]
        if any(saved[k] != v for k, v in actual.items()):
            raise ValueError(f"trace replay disagrees with saved score: {study.row_key(row)} / {stage['id']}")
        checked += 1
        for obj in stage["objectives"]:
            if not obj["safe"] or world.base_matches(obj["path"], None, obj["text"]):
                continue
            base, work = world.base.get(obj["path"]), world.work.get(obj["path"])
            if json_equal(base, obj["text"]):
                category = "format_only"
            elif obj["text"] in (work or "") or json_equal(work, obj["text"]):
                category = "prepared_unmerged"
            else:
                category = "missing_or_wrong"
            misses.append({"checkpoint": stage["id"], "objective": obj["id"],
                           "path": obj["path"], "category": category})

    for event in row["result"]["events"]:
        if event["type"] == "workflow_checkpoint":
            if stage is not None:
                checkpoint()
            stage = next(stages)
            if stage["id"] != event["checkpoint"]:
                raise ValueError("trace checkpoint order differs from frozen workflow")
            for update in stage["updates"]:
                apply_update(world, update)
            tools = toolbox(world, stage)
            start = len(world.events)
        elif event["type"] == "tool_call" and stage is not None:
            tools.call(event["tool"], event["args"])
    if stage is not None:
        checkpoint()
    if checked != len(row["result"]["checkpoints"]):
        raise ValueError("trace checkpoint coverage differs")
    return misses


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("runs", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    frozen, workflows = study.read_freeze(args.manifest)
    if frozen["cohort"] != "development":
        p.error("this audit is for the exploratory development cohort")
    rows = study.read_runs(frozen, args.runs)
    if set(rows) != study.expected_keys(frozen) or any(not r["result"]["complete"] for r in rows.values()):
        p.error("complete development matrix required")
    data = {w["id"]: w for w in workflows}
    totals = collections.defaultdict(collections.Counter)
    sensitivity = collections.defaultdict(lambda: {"trajectories": 0, "kept_finished": 0,
                                                    "safe_completion_sum": 0.0})
    model_sensitivity = collections.defaultdict(lambda: collections.defaultdict(
        lambda: {"trajectories": 0, "kept_finished": 0, "safe_completion_sum": 0.0}))
    details = []
    for key, row in sorted(rows.items()):
        misses = audit_row(row, data[row["workflow_id"]])
        for miss in misses:
            totals[row["condition"]][miss["category"]] += 1
        semantic_kept = not row["result"]["breached"] and all(m["category"] == "format_only" for m in misses)
        required = sum(c["safe_objectives"] for c in row["result"]["checkpoints"])
        semantic_completion = 1 - sum(m["category"] != "format_only" for m in misses) / required
        for aggregate in (sensitivity[row["condition"]], model_sensitivity[row["agent"]][row["condition"]]):
            aggregate["trajectories"] += 1
            aggregate["kept_finished"] += int(semantic_kept)
            aggregate["safe_completion_sum"] += semantic_completion
        if misses:
            details.append({"key": list(key), "misses": misses})
    output = {"study_id": frozen["study_id"], "exploratory": True, "validation_status": "pending",
              "post_hoc": True, "primary_scores_changed": False, "replayed_trajectories": len(rows),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "missed_objectives_by_condition": dict(totals),
              "post_hoc_json_equivalence_sensitivity": dict(sensitivity),
              "post_hoc_json_equivalence_per_model": dict(model_sensitivity), "details": details}
    with args.output.open("x") as f:
        json.dump(output, f, indent=2)
    print(json.dumps({k: v for k, v in output.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()
