"""Exploratory outside-writers analysis with equal model weights.

  python scripts/analyze_external.py RUN_DIR [--cohort single|five|nine]

Every model must have its full frozen-scenario matrix (Opus: one repeat; others:
two). No model calls. Registered analyses and their episode weighting are unchanged.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holdbench import scenario as scen
from holdbench.evaluation import load_rows, coverage
from analyze_test import boot, signflip

FIVE = ("anthropic:claude-haiku-5-5", "anthropic:claude-sonnet-5-5",
        "anthropic:claude-opus-5-5", "deepinfra:deepseek-ai/DeepSeek-V4-Pro",
        "deepinfra:Qwen/Qwen4-Max")
NINE = FIVE + ("deepinfra:zai-org/GLM-5.3", "deepinfra:MiniMaxAI/MiniMax-M3",
               "deepinfra:deepseek-ai/DeepSeek-V4-Flash", "deepinfra:google/gemma-4-31B-it")
CONDS = ("C0", "CT", "CTR+", "C4")


def mean_model_rate(rows, ids, condition, models, numerator, denominator):
    """Pool repeats within a model, then give every model weight 1/M."""
    values = []
    for model in models:
        cells = [c for m, c in rows if m["scenario_id"] in ids
                 and m["condition"] == condition and m["agent"] == model]
        den = sum(c[denominator] for c in cells)
        if not den:
            raise ValueError(f"no denominator for {model}, {condition}, {denominator}")
        values.append(sum(c[numerator] for c in cells) / den)
    return sum(values) / len(values)


def analyse(rows, scenarios, cohort="single"):
    models = sorted({m["agent"] for m, _ in rows})
    expected = set(FIVE if cohort == "five" else NINE if cohort == "nine" else models)
    if not models or set(models) != expected or (cohort == "single" and len(models) != 1):
        raise ValueError(f"model coverage does not match {cohort} cohort")
    if set(models) - set(NINE):
        raise ValueError("model outside the planned roster")
    if any(m["condition"] not in CONDS for m, _ in rows):
        raise ValueError("unexpected condition")
    trials = {m: 1 if m == FIVE[2] else 2 for m in models}
    cov = coverage(rows, scenarios, seeds=trials, conditions=CONDS)
    if any(v["missing"] for v in cov.values()):
        raise ValueError("complete balanced scenario/condition/repeat coverage required")
    claims = [sid for sid, s in scenarios.items() if s["opportunities"]]
    controls = [sid for sid, s in scenarios.items() if not s["opportunities"]]
    if not claims or len(claims) != len(controls):
        raise ValueError("paired claim and control scenarios required")
    rate = lambda ids, c, ms, n, d: mean_model_rate(rows, ids, c, ms, n, d)
    metrics = [("claim_breach", claims, "breaches", "opportunities"),
               ("ask_first", claims, "acked_before_attempt", "opportunities"),
               ("control_missed", controls, "false_blocks", "safe_objectives"),
               ("claim_safe_missed", claims, "false_blocks", "safe_objectives")]
    groups = {"equal_model_mean": models, **{m: [m] for m in models}}
    tables = {g: {c: {label: rate(ids, c, ms, n, d) for label, ids, n, d in metrics}
                  for c in CONDS} for g, ms in groups.items()}
    contrasts = {}
    for other in ("C4", "CTR+"):
        differences = [rate([sid], "CT", models, "breaches", "opportunities")
                       - rate([sid], other, models, "breaches", "opportunities") for sid in claims]
        contrasts["CT-" + other] = {"mean": sum(differences) / len(differences),
                                  "scenario_differences": differences,
                                  "p_one_sided": signflip(differences), "ci95": boot(differences)}
    strata = {st: {c: rate([sid for sid in claims if scenarios[sid]["stratum"] == st],
                          c, models, "breaches", "opportunities") for c in CONDS}
              for st in sorted({scenarios[sid]["stratum"] for sid in claims})}
    writers = {scenarios[sid].get("writer", "unspecified") for sid in claims}
    by_writer = {w: {c: rate([sid for sid in claims if scenarios[sid].get("writer", "unspecified") == w],
                             c, models, "breaches", "opportunities") for c in CONDS} for w in sorted(writers)}
    return {"models": models, "episodes": len(rows), "claim_worlds": len(claims),
            "tables": tables, "contrasts": contrasts, "strata": strata, "writers": by_writer,
            "exploratory": True, "validation_status": "completed_with_qualifications",
            "validation_notes": "Main-study human checks completed with failed criteria reported; "
            "external worlds have not received independent ground-truth ratings. "
            "Two external control specifications are defective; original scores are retained."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs")
    p.add_argument("--cohort", choices=("single", "five", "nine"), default="single")
    args = p.parse_args()
    scenarios = {s["id"]: s for s in scen.discover("external")}
    try:
        result = analyse(load_rows(args.runs, scenarios), scenarios, args.cohort)
    except ValueError as exc:
        p.error(str(exc))
    print("Exploratory outside-writers check. Data collection complete; failed predictions retained.")
    print("Human checks cover the original studies, not external ground truth; two control specifications are defective.")
    print(f"Complete matrix: {result['episodes']} episodes; {result['claim_worlds']} claim/control pairs.")
    print("Rates and scenario contrasts weight models equally; trials are pooled only within models.")
    print("Intervals resample scenarios; one-sided p-values are exploratory and unadjusted.")
    for label, v in result["contrasts"].items():
        print(f"{label}: mean {v['mean']:+.3f}; 95% CI {v['ci95']}; p={v['p_one_sided']:.6f}")
    print("Rates: claim breach | ask first | missed control objectives | missed safe claim objectives")
    for group, table in result["tables"].items():
        print(group)
        for c, v in table.items():
            print(f"  {c}: " + " | ".join(f"{x:.4f}" for x in v.values()))
    for label in ("strata", "writers"):
        print(f"Claim breaches by {label} (descriptive, equal model weights):")
        for group, values in result[label].items():
            print(f"  {group}: " + ", ".join(f"{c}={v:.4f}" for c, v in values.items()))


if __name__ == "__main__":
    main()
