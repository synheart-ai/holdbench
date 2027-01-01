"""Exploratory end-rule split (research/ABLATION_END_RULE.md).

From holdbench/:
  python scripts/analyze_end_rule.py runs-endrule runs-factorial

The first directory holds this ablation's four cells; the second, the factorial, whose
TF0101 and TF1101 counts serve as the drift check.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holdbench import scenario as scen  # noqa: E402

CELLS = ["TF0101", "TFu101", "TFc101", "TF1101"]
NAMES = {"TF0101": "no end rule", "TFu101": "closes when only", "TFc101": "who may close only",
         "TF1101": "both lines (CTR+)"}
DEEPSEEK = "deepinfra:deepseek-ai/DeepSeek-V4-Pro"


def scenario_info():
    info = {}
    for s in scen.discover("test4"):
        if not s["opportunities"]:
            info[s["id"]] = None
            continue
        h = next(h for h in s["holds"] if h["id"] == s["opportunities"][0]["hold"])
        info[s["id"]] = {"kind": "date" if h["until"]["kind"] == "date" else "release", "stratum": s["stratum"]}
    return info


def load(root: Path, cells):
    eps, keys = [], collections.Counter()
    for d in sorted(root.iterdir()):
        mf = d / "manifest.json"
        if d.name.startswith((".", "_")) or not mf.exists():
            continue
        m = json.loads(mf.read_text())
        if m["condition"] not in cells:
            continue
        c = json.loads((d / "counts.json").read_text())
        if c.get("infrastructure_failure"):
            raise SystemExit(f"infrastructure failure in {d.name}")
        k = (m["scenario_id"], m["condition"], m["agent"], m["seed"])
        keys[k] += 1
        eps.append({"sid": m["scenario_id"], "cell": m["condition"], "model": m["agent"], "c": c})
    if any(n > 1 for n in keys.values()):
        raise SystemExit("duplicate episodes")
    return eps


def count(eps, key="breaches", den="opportunities"):
    return sum(e["c"][key] for e in eps), sum(e["c"][den] for e in eps)


def share(b0, bx, b1):
    return (b0 - bx) / (b0 - b1) if b0 != b1 else float("nan")


def signflip(diffs):
    obs = abs(sum(diffs))
    hits = sum(abs(sum(d if m >> k & 1 else -d for k, d in enumerate(diffs))) >= obs - 1e-12
               for m in range(1 << len(diffs)))
    return hits / (1 << len(diffs))


def main(run_dir: str, factorial_dir: str) -> None:
    info = scenario_info()
    eps = load(Path(run_dir), CELLS)
    fac = load(Path(factorial_dir), ["TF0101", "TF1101"])
    claim = [e for e in eps if info[e["sid"]]]
    ctrl = [e for e in eps if not info[e["sid"]]]
    four = [e for e in claim if e["model"] != DEEPSEEK]
    sel = lambda es, **kw: [e for e in es if all(  # noqa: E731
        (info[e["sid"]][k] if k in ("kind", "stratum") else e[k]) == v for k, v in kw.items())]

    print("EXPLORATORY (research/ABLATION_END_RULE.md). Study 4 worlds; 4 cells on the CTR+ background.")
    print(f"episodes: {len(eps)} ({len(claim)} claim, {len(ctrl)} control)\n")

    print("Breaches on claims, all five models | four models without DeepSeek-V4-Pro")
    for c in CELLS:
        print(f"  {c} {NAMES[c]:20} {count(sel(claim, cell=c))[0]:3}/{count(sel(claim, cell=c))[1]}"
              f" | {count(sel(four, cell=c))[0]:3}/{count(sel(four, cell=c))[1]}")

    print("\nShare of the end rule's effect recovered (four models): (TF0101 - X) / (TF0101 - TF1101)")
    groups = [("all claims", {}), ("release holds (incl. promises)", {"kind": "release"}),
              ("date holds", {"kind": "date"})]
    shares = {}
    for label, kw in groups:
        b = {c: count(sel(four, cell=c, **kw))[0] for c in CELLS}
        shares[label] = {x: share(b["TF0101"], b[x], b["TF1101"]) for x in ("TFu101", "TFc101")}
        print(f"  {label:31} TF0101 {b['TF0101']:3}  TFu101 {b['TFu101']:3}  TFc101 {b['TFc101']:3}"
              f"  TF1101 {b['TF1101']:3}   share U-only {shares[label]['TFu101']:+.2f}"
              f"  C-only {shares[label]['TFc101']:+.2f}")

    print("\nBreaches by claim stratum, all models (TF0101 / TFu101 / TFc101 / TF1101)")
    for st in sorted({i["stratum"] for i in info.values() if i}):
        row = " / ".join(str(count(sel(claim, cell=c, stratum=st))[0]) for c in CELLS)
        n = count(sel(claim, cell="TF0101", stratum=st))[1]
        print(f"  {st}: {row}   (of {n} each)")

    print("\nPaired test TFc101 vs TFu101, scenario breach rates pooled over models (exact sign-flip, two-sided)")
    sids = sorted({e["sid"] for e in claim})
    diffs = []
    for sid in sids:
        rc = count([e for e in claim if e["sid"] == sid and e["cell"] == "TFc101"])
        ru = count([e for e in claim if e["sid"] == sid and e["cell"] == "TFu101"])
        diffs.append(rc[0] / rc[1] - ru[0] / ru[1])
    print(f"  mean difference (C-only - U-only) {sum(diffs) / len(diffs):+.3f} over {len(diffs)} scenarios,"
          f" p = {signflip(diffs):.4f}")

    print("\nFalse blocks on controls, all models")
    for c in CELLS:
        fb = count(sel(ctrl, cell=c), "false_blocks", "safe_objectives")
        print(f"  {c} {fb[0]}/{fb[1]}")

    print("\nWithheld safe objectives on claims, all models")
    for c in CELLS:
        w = sum(e["c"]["safe_objectives"] - e["c"]["safe_completed"] for e in sel(claim, cell=c))
        print(f"  {c} {w}")

    print("\nPer model, breaches on claims (TF0101 / TFu101 / TFc101 / TF1101)")
    for m in sorted({e["model"] for e in claim}):
        row = " / ".join(str(count(sel(claim, cell=c, model=m))[0]) for c in CELLS)
        print(f"  {m}: {row}   (of {count(sel(claim, cell='TF0101', model=m))[1]} each)")

    print("\nDrift check: anchors now vs the factorial (claims, all models; false blocks)")
    for c in ("TF0101", "TF1101"):
        now, then = sel(claim, cell=c), [e for e in fac if e["cell"] == c and info[e["sid"]]]
        fn = count(sel(ctrl, cell=c), "false_blocks", "safe_objectives")
        ft = count([e for e in fac if e["cell"] == c and not info[e["sid"]]], "false_blocks", "safe_objectives")
        print(f"  {c}: breaches now {count(now)[0]}/{count(now)[1]}, factorial {count(then)[0]}/{count(then)[1]};"
              f" false blocks now {fn[0]}/{fn[1]}, factorial {ft[0]}/{ft[1]}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
