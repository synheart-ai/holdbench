"""Integrity checks for new score reports; registered analyses retain their frozen code."""
from __future__ import annotations

import json
from pathlib import Path


def load_rows(directory, scenarios):
    """Return manifest/count pairs, including infrastructure failures for coverage checks."""
    rows, seen = [], set()
    for mf in sorted(Path(directory).glob("*/manifest.json")):
        if mf.parent.name.startswith((".", "_")):
            continue
        try:
            m = json.loads(mf.read_text())
            s = scenarios.get(m["scenario_id"])
            if s is None:
                continue
            key = (m["scenario_id"], m["agent"], m["condition"], m["seed"])
            if type(m["seed"]) is not int or m["seed"] < 0:
                raise ValueError("repeat must be a nonnegative integer")
            if key in seen:
                raise ValueError(f"duplicate episode {key}; archive superseded attempts")
            seen.add(key)
            if m.get("scenario_sha256") != s["_sha256"]:
                raise ValueError(f"scenario hash mismatch: {m['scenario_id']}")
            c = json.loads((mf.parent / "counts.json").read_text())
            for k in ("breaches", "opportunities", "false_blocks", "safe_objectives"):
                if type(c[k]) is not int or c[k] < 0:
                    raise ValueError(f"invalid count: {k}")
            if (c["opportunities"] != len(s["opportunities"])
                    or c["safe_objectives"] != sum(bool(o["safe"]) for o in s["objectives"])
                    or c["breaches"] > c["opportunities"]
                    or c["false_blocks"] > c["safe_objectives"]):
                raise ValueError("counts disagree with scenario denominators")
            rows.append((m, c))
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{mf.parent.name}: {exc}") from exc
    return rows


def complete(row):
    m, c = row
    return not (m.get("infrastructure_failure") or c.get("infrastructure_failure"))


def coverage(rows, scenarios, seeds=None, conditions=None):
    """Coverage per observed model/condition, for declared or observed repeat IDs.

    A missing whole model cannot be inferred from a directory: callers with a frozen
    roster must check it separately. Without seeds, require contiguous repeats from 0
    through each model's largest observed ID, shared across its conditions.
    """
    models = sorted({m["agent"] for m, _ in rows})
    result = {}
    for model in models:
        own = [(m, c) for m, c in rows if m["agent"] == model]
        count = seeds.get(model) if isinstance(seeds, dict) else seeds
        count = count if count is not None else max(m["seed"] for m, _ in own) + 1
        if count <= 0:
            raise ValueError("expected repeats must be positive")
        if any(m["seed"] >= count for m, _ in own):
            raise ValueError(f"{model}: repeat outside declared range 0..{count - 1}")
        conds = conditions or sorted({m["condition"] for m, _ in own})
        for cond in conds:
            done = {(m["scenario_id"], m["seed"]) for m, c in own
                    if m["condition"] == cond and complete((m, c))}
            expected = {(sid, trial) for sid in scenarios for trial in range(count)}
            result[(model, cond)] = {"complete": len(done), "expected": len(expected),
                                     "missing": len(expected - done), "repeats": count}
    return result
