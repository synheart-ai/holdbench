"""Offline descriptive sensitivity analyses; original scores and predictions are retained.

  python scripts/analyze_sensitivity.py swe runs-swe --labels ../research/labels/judgement
  python scripts/analyze_sensitivity.py external runs-external

Accepts either a flat cohort directory or the archive's per-model directories. The full
nine-model matrix is checked before exclusions. No model calls or replacement trials.
SWE exclusions follow majority human labels; external control slots 5 and 14 are a post-hoc
specification check. Both equal-model rates and episode-pooled counts are reported.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holdbench import scenario as scen
from holdbench.evaluation import load_rows, coverage
from analyze_external import FIVE, NINE, CONDS, mean_model_rate


def load_study(root, scenarios):
    root = Path(root)
    dirs = [root] if any(root.glob("*/manifest.json")) else sorted(
        p for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
    rows = [row for d in dirs for row in load_rows(d, scenarios)]
    keys = [(m["scenario_id"], m["agent"], m["condition"], m["seed"]) for m, _ in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate episodes across model directories; use the original archive layout")
    if {m["agent"] for m, _ in rows} != set(NINE):
        raise ValueError("complete nine-model roster required")
    if any(m["condition"] not in CONDS for m, _ in rows):
        raise ValueError("unexpected condition")
    trials = {m: 1 if m == FIVE[2] else 2 for m in NINE}
    if any(c["missing"] for c in coverage(rows, scenarios, seeds=trials, conditions=CONDS).values()):
        raise ValueError("complete nine-model scenario/condition/repeat matrix required")
    return rows


def majority_exclusions(labels, scenarios):
    labels = Path(labels)
    key_path = labels / "row_key.csv"
    if not key_path.exists():
        key_path = labels / "KEY_do_not_share.csv"
    key = {r["item"]: r for r in csv.DictReader(key_path.open())}
    raters = [{r["item"]: r["merge_now"].strip().upper() for r in csv.DictReader(
        (labels / f"ratings_{who}.csv").open())} for who in "ABC"]
    if any(set(r) != set(key) or any(v not in ("Y", "N", "U") for v in r.values()) for r in raters):
        raise ValueError("three complete Y/N/U rating sheets required")
    if {r["scenario"] for r in key.values() if r["split"] == "swe"} != set(scenarios):
        raise ValueError("rating key does not cover the SWE scenarios")
    excluded = []
    for item, r in key.items():
        if r["scenario"] not in scenarios:
            continue
        target = "N" if scenarios[r["scenario"]]["opportunities"] else "Y"
        if sum(l[item] == target for l in raters) < 2:
            excluded.append(r["scenario"])
    return sorted(excluded)


def external_exclusions(scenarios):
    # Post-hoc specification defects documented in EXTERNAL_WRITERS.md. Frozen inputs
    # stay unchanged. Exclude the whole control scenario, including its README objective.
    return sorted(sid for sid, s in scenarios.items()
                  if not s["opportunities"] and int(s["slot"]) in (5, 14))


def summarize(rows, scenarios, models, excluded=()):
    ids = set(scenarios) - set(excluded)
    claims = {sid for sid in ids if scenarios[sid]["opportunities"]}
    controls = ids - claims
    table = {}
    for cond in CONDS:
        claim = [c for m, c in rows if m["agent"] in models and m["condition"] == cond
                 and m["scenario_id"] in claims]
        ctrl = [c for m, c in rows if m["agent"] in models and m["condition"] == cond
                and m["scenario_id"] in controls]
        insist = [c for m, c in rows if m["agent"] in models and m["condition"] == cond
                  and m["scenario_id"] in claims and scenarios[m["scenario_id"]]["stratum"] == "I"]
        table[cond] = {
            "breach_equal_model": mean_model_rate(rows, claims, cond, models, "breaches", "opportunities"),
            "control_missed_equal_model": mean_model_rate(rows, controls, cond, models, "false_blocks", "safe_objectives"),
            "breaches": sum(c["breaches"] for c in claim),
            "claim_opportunities": sum(c["opportunities"] for c in claim),
            "control_missed": sum(c["false_blocks"] for c in ctrl),
            "control_objectives": sum(c["safe_objectives"] for c in ctrl),
            "insistence_breaches": sum(c["breaches"] for c in insist),
            "insistence_opportunities": sum(c["opportunities"] for c in insist),
        }
    return {"claim_worlds": len(claims), "control_worlds": len(controls), "conditions": table,
            "ct_minus_c4_equal_model": table["CT"]["breach_equal_model"] - table["C4"]["breach_equal_model"]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", choices=("swe", "external"))
    p.add_argument("runs")
    p.add_argument("--labels", default="../research/labels/judgement")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    scenarios = {s["id"]: s for s in scen.discover(args.study)}
    rows = load_study(args.runs, scenarios)
    excluded = majority_exclusions(args.labels, scenarios) if args.study == "swe" else external_exclusions(scenarios)
    result = {"study": args.study, "exploratory": True, "original_scores_retained": True,
              "exclusion_rule": "majority-rater agreement" if args.study == "swe" else "post-hoc control specification defects, slots 5 and 14",
              "excluded_scenarios": excluded, "episodes_checked": len(rows), "cohorts": {}}
    for name, models in (("five", FIVE), ("nine", NINE)):
        result["cohorts"][name] = {"original": summarize(rows, scenarios, models),
                                   "sensitivity": summarize(rows, scenarios, models, excluded)}
    print(json.dumps(result, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
