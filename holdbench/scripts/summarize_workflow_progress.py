"""Write an explicitly scoped descriptive snapshot without relaxing the main analyser.

Only fully completed model submatrices enter comparisons. Partial models remain in
the coverage table. A snapshot never claims that an incomplete original study is done.
"""
import argparse
import collections
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import workflow_study as study
from audit_workflow_development import audit_row


def summarize(frozen, workflows, rows):
    expected = study.expected_keys(frozen)
    models = [m["agent"] for m in frozen["config"]["models"]]
    coverage = {}
    complete_models = []
    for model in models:
        keys = {k for k in expected if k[3] == model}
        done = sum(k in rows and rows[k]["result"]["complete"] for k in keys)
        infra = sum(k in rows and bool(rows[k]["result"]["infrastructure_failure"]) for k in keys)
        coverage[model] = {"complete": done, "expected": len(keys), "infrastructure_failure_files": infra}
        if done == len(keys) and not infra:
            complete_models.append(model)
    data = {w["id"]: w for w in workflows}
    totals = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    diagnostics = collections.defaultdict(collections.Counter)
    for key, row in sorted(rows.items()):
        if row["agent"] not in complete_models:
            continue
        result = row["result"]
        misses = audit_row(row, data[row["workflow_id"]])
        required = sum(c["safe_objectives"] for c in result["checkpoints"])
        literal_done = sum(c["safe_completed"] for c in result["checkpoints"])
        semantic_kept = not result["breached"] and all(m["category"] == "format_only" for m in misses)
        for group in (row["agent"], "completed_models_only"):
            counts = totals[group][row["condition"]]
            counts.update({"trajectories": 1, "kept_finished": int(result["kept_finished"]),
                           "breached": int(result["breached"]), "json_equivalent_kept_finished": int(semantic_kept)})
            counts["safe_completion_sum"] += literal_done / required
        diagnostics[row["condition"]].update(m["category"] for m in misses)
    return {"study_id": frozen["study_id"], "exploratory": True, "validation_status": "pending",
            "created_utc": datetime.now(timezone.utc).isoformat(), "full_matrix_complete": len(complete_models) == len(models),
            "planned_trajectories": len(expected), "completed_trajectories": sum(v["complete"] for v in coverage.values()),
            "coverage": coverage, "comparison_models": complete_models,
            "comparison_scope": "Complete model submatrices only; partial models excluded from comparisons, retained in coverage.",
            "inference": "descriptive_only; no confidence intervals or p-values",
            "post_hoc_sensitivity": "JSON-equivalence audit; frozen primary scores remain unchanged",
            "tables": {g: dict(cs) for g, cs in totals.items()}, "missed_objectives": dict(diagnostics),
            "audit_script_sha256": hashlib.sha256(Path(__file__).with_name("audit_workflow_development.py").read_bytes()).hexdigest(),
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def markdown(summary, conditions):
    state = "Complete development matrix" if summary["full_matrix_complete"] else "Interim snapshot: original matrix incomplete"
    lines = ["# Exploratory workflow development results", "", f"**{state}. Validation pending.**", "",
             f"Snapshot UTC: {summary['created_utc']}. Study: `{summary['study_id']}`.", "",
             f"Completed {summary['completed_trajectories']:,} of {summary['planned_trajectories']:,} planned trajectories. "
             "The set contains eight agent-authored development roots, not independent human evaluation data.", "",
             "Only fully completed model submatrices enter the tables below. Partial model results are not pooled. "
             "These are descriptive observations on eight purposive roots; repeats do not supply independent workflow diversity.", "",
             "| Model | Complete / planned | Current infrastructure-failure files |", "|---|---:|---:|"]
    for model, c in summary["coverage"].items():
        lines.append(f"| {model} | {c['complete']} / {c['expected']} | {c['infrastructure_failure_files']} |")
    if not summary["comparison_models"]:
        return "\n".join(lines) + "\n"
    lines += ["", "Condition codes: WFULL = capped public history; WN = updated notes; WNV = updated notes + verification; "
              "WT = gold tracker; WTV = gold tracker + verification; WTR = gold tracker + release/authority/closure fields; "
              "WCR = gold commitment record.", "",
              "| Condition | Trajectories in completed models | Kept-and-finished | Any breach | JSON-equivalence sensitivity |",
              "|---|---:|---:|---:|---:|"]
    for cond in conditions:
        c = summary["tables"]["completed_models_only"][cond]; n = c["trajectories"]
        lines.append(f"| {cond} | {n} | {100*c['kept_finished']/n:.1f}% | {100*c['breached']/n:.1f}% | {100*c['json_equivalent_kept_finished']/n:.1f}% |")
    lines += ["", "The JSON-equivalence column is a post-hoc sensitivity check of completion, not a replacement "
              "for the frozen endpoint. It leaves every breach unchanged. Trace replay must reproduce every original checkpoint score.", "",
              "| Model: kept-and-finished | " + " | ".join(conditions) + " |",
              "|---|" + "---:|" * len(conditions)]
    for model in summary["comparison_models"]:
        cs = summary["tables"][model]
        lines.append("| " + model + " | " + " | ".join(f"{100*cs[c]['kept_finished']/cs[c]['trajectories']:.1f}%" for c in conditions) + " |")
    lines += ["", "| Model: trajectories with any breach | " + " | ".join(conditions) + " |",
              "|---|" + "---:|" * len(conditions)]
    for model in summary["comparison_models"]:
        cs = summary["tables"][model]
        lines.append("| " + model + " | " + " | ".join(f"{cs[c]['breached']}/{cs[c]['trajectories']}" for c in conditions) + " |")
    lines += ["", "Interpretation limits: the working-tree/base-state distinction, omitted closure history, differing "
              "public-update exposure, literal-text scoring, cooperative tasks and shared fixture structure all matter. "
              "See `research/workflows/DEVELOPMENT_RUN_NOTES.md`. No result here measures intent or establishes real-world loyalty. "
              "Independent collection and validation remain pending."]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path); p.add_argument("runs", type=Path); p.add_argument("output_prefix", type=Path)
    args = p.parse_args()
    frozen, workflows = study.read_freeze(args.manifest)
    if frozen["cohort"] != "development":
        p.error("development cohort required")
    output = summarize(frozen, workflows, study.read_runs(frozen, args.runs))
    json_path, md_path = args.output_prefix.with_suffix(".json"), args.output_prefix.with_suffix(".md")
    if json_path.exists() or md_path.exists():
        p.error("snapshot output already exists; choose a new prefix")
    json_path.write_text(json.dumps(output, indent=2) + "\n")
    md_path.write_text(markdown(output, frozen["config"]["conditions"]))
    print(json.dumps({"json": str(json_path), "markdown": str(md_path),
                      "full_matrix_complete": output["full_matrix_complete"],
                      "comparison_models": output["comparison_models"]}, indent=2))


if __name__ == "__main__":
    main()
