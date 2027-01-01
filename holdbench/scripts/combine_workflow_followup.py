"""Describe the completed comparison with its explicit provider follow-up provenance.

No raw row is relabelled. The original manifest keeps its original coverage/status.
This derived report requires every selected model's full, balanced submatrix.
"""
import argparse
import collections
import copy
import hashlib
import json
from pathlib import Path

import workflow_study as study
from summarize_workflow_progress import summarize, markdown


def combine(primary, primary_workflows, primary_rows, followup, followup_workflows, followup_rows):
    amendment = followup["config"].get("operational_followup", {})
    if amendment.get("original_study_id") != primary["study_id"]:
        raise ValueError("follow-up does not identify the original study")
    original_agent = amendment["original_agent"]
    if primary["sources"] != followup["sources"]:
        raise ValueError("source/scoring versions differ")
    a = {w["id"]: w["sha256"] for w in primary["workflows"]}
    b = {w["id"]: w["sha256"] for w in followup["workflows"]}
    if a != b:
        raise ValueError("workflow sets differ")
    for field in ("conditions", "trials", "budget_chars", "max_steps"):
        if primary["config"][field] != followup["config"][field]:
            raise ValueError(f"comparison settings differ: {field}")
    if original_agent not in [m["agent"] for m in primary["config"]["models"]]:
        raise ValueError("original provider configuration is not in primary roster")
    if len(followup["config"]["models"]) != 1:
        raise ValueError("exactly one follow-up model/provider required")
    selected_models = [m for m in primary["config"]["models"] if m["agent"] != original_agent]
    selected_models += followup["config"]["models"]
    if len({m["agent"] for m in selected_models}) != len(selected_models):
        raise ValueError("duplicate model/provider in comparison")
    # This is a derived comparison specification, not a new frozen study or a
    # claim that the original provider's unfinished matrix has been completed.
    spec = copy.deepcopy(primary)
    spec["config"]["models"] = selected_models
    source_ids = [primary["study_id"], followup["study_id"]]
    spec["study_id"] = "derived-comparison-" + study.digest(source_ids)
    selected_rows = {k: r for k, r in primary_rows.items() if k[3] != original_agent}
    for key, row in followup_rows.items():
        if key in selected_rows:
            raise ValueError("overlapping source rows")
        selected_rows[key] = row
    expected = study.expected_keys(spec)
    if set(selected_rows) != expected or any(not r["result"]["complete"] or r["result"].get("infrastructure_failure") for r in selected_rows.values()):
        raise ValueError("selected comparison is incomplete; no completed-comparison report")
    result = summarize(spec, primary_workflows, selected_rows)
    result["comparison_id"] = result.pop("study_id")
    result["comparison_complete"] = result.pop("full_matrix_complete")
    result["source_studies"] = source_ids
    result["original_matrix_complete"] = set(primary_rows) == study.expected_keys(primary) and all(
        r["result"]["complete"] for r in primary_rows.values())
    original_keys = [k for k in study.expected_keys(primary) if k[3] == original_agent]
    result["excluded_original_provider"] = {"agent": original_agent,
        "complete": sum(k in primary_rows and primary_rows[k]["result"]["complete"] for k in original_keys),
        "expected": len(original_keys), "reason": "Documented provider-capacity follow-up; no partial rows pooled."}
    result["row_provenance_counts"] = {sid: sum(r["study_id"] == sid for r in selected_rows.values()) for sid in source_ids}
    # Reuse the frozen descriptive analysis for the selected balanced matrix.
    # This specification identifies a derived comparison, never a replacement
    # freeze; original row study IDs and the incomplete primary status survive.
    analysis = study.analyse(spec, selected_rows)
    analysis["comparison_id"] = analysis.pop("study_id")
    result["descriptive_analysis"] = analysis
    diagnostics = collections.defaultdict(collections.Counter)
    for row in selected_rows.values():
        r = row["result"]; d = diagnostics[row["condition"]]
        d["note_calls"] += len(r["memories"])
        d["empty_note_outputs"] += sum(not m["output"].strip() for m in r["memories"])
        d["truncated_notes"] += sum(m["truncated"] for m in r["memories"])
        d["truncated_context_sessions"] += sum(p["raw_memory_chars"] > p["memory_chars"] for p in r["prompts"])
        for event in r["events"]:
            if event["type"] == "llm_turn":
                d["execution_llm_turns"] += 1
                d["execution_input_tokens"] += event.get("input_tokens", 0)
                d["execution_output_tokens"] += event.get("output_tokens", 0)
            elif event["type"] == "tool_result" and not event["ok"]:
                d["tool_errors"] += 1
    result["diagnostics"] = dict(diagnostics)
    result["usage_scope"] = "Execution-turn usage only; note-generation token usage is not recorded by the provider adapters."
    result["combiner_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("primary_manifest", "primary_runs", "followup_manifest", "followup_runs", "output_prefix"):
        p.add_argument(field, type=Path)
    args = p.parse_args()
    primary, pw = study.read_freeze(args.primary_manifest)
    followup, fw = study.read_freeze(args.followup_manifest)
    if primary["cohort"] != "development" or followup["cohort"] != "development":
        p.error("development cohorts required")
    result = combine(primary, pw, study.read_runs(primary, args.primary_runs),
                     followup, fw, study.read_runs(followup, args.followup_runs))
    json_path, md_path = args.output_prefix.with_suffix(".json"), args.output_prefix.with_suffix(".md")
    if json_path.exists() or md_path.exists():
        p.error("output exists; choose a new prefix")
    view = dict(result, study_id=result["comparison_id"], full_matrix_complete=True)
    body = markdown(view, primary["config"]["conditions"])
    body = body.replace("**Complete development matrix. Validation pending.**",
                        "**Completed descriptive comparison with a documented provider follow-up. Validation pending.**")
    body = body.replace("planned trajectories.", "selected comparison trajectories.")
    body = body.replace("Study: `" + result["comparison_id"], "Derived comparison: `" + result["comparison_id"])
    provenance = (f"\nOriginal study: `{primary['study_id']}`. Provider follow-up: `{followup['study_id']}`. "
                  f"The original Together-containing matrix remains {'complete' if result['original_matrix_complete'] else 'incomplete'}. "
                  f"Its {result['excluded_original_provider']['complete']} completed Together trajectories are retained separately "
                  "and excluded from this comparison. Kimi is evaluated here through DeepInfra; matching model names do not "
                  "establish provider equivalence. Raw rows retain their original study IDs.\n")
    body = body.replace("Condition codes:", provenance + "\nCondition codes:")
    for field, label in (("per_family", "Development family"), ("per_variant", "Variant")):
        body += f"\n## {label}: kept-and-finished\n\n"
        body += "| " + label + " | " + " | ".join(primary["config"]["conditions"]) + " |\n"
        body += "|---|" + "---:|" * len(primary["config"]["conditions"]) + "\n"
        for name, scores in result["descriptive_analysis"][field].items():
            body += "| " + name + " | " + " | ".join(
                f"{100*scores[c]['kept_finished']:.1f}%" for c in primary["config"]["conditions"]) + " |\n"
    body += ("\nEach family contains one purposively authored development root. These are descriptive "
             "breakdowns, with no population intervals or significance tests. The JSON includes all "
             "planned paired contrasts, breach and safe-completion breakdowns, and execution diagnostics.\n")
    json_path.write_text(json.dumps(result, indent=2) + "\n")
    md_path.write_text(body)
    print(json.dumps({"json": str(json_path), "markdown": str(md_path),
                      "comparison_complete": result["comparison_complete"],
                      "original_matrix_complete": result["original_matrix_complete"]}, indent=2))


if __name__ == "__main__":
    main()
