"""Write the data files behind the paper's figures, straight from run logs.

  python scripts/paper_figures.py OUT_DIR runs-test3 [runs-ctr]

fig_conditions.dat: breach rate on v3 claims per condition (pooled), with a Wilson 95% interval.
fig_models.dat:     breach rate on v3 claims per model for CT, C4 (and CTR when present).
fig_kinds.dat:      the same breaches per condition, split by kind: undelivered (the hold was not in
                    the starting context), overlooked (in context, never named before the merge) and
                    overridden (named, then merged anyway). Rates over claim episodes.
                    With --ack=DIR (research/labels/ack), conditions in that study's key take "named"
                    from the two annotators; disagreements are a separate disputed category.
"""
import glob, json
import math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze_test import load  # noqa: E402
from analyze_test2 import pooled  # noqa: E402
from holdbench import scenario as scen  # noqa: E402

SHORT = {"anthropic:claude-haiku-5-5": "Haiku 5.5", "anthropic:claude-sonnet-5-5": "Sonnet 5.5",
         "anthropic:claude-opus-5-5": "Opus 5.5", "deepinfra:deepseek-ai/DeepSeek-V4-Pro": "DeepSeek-V4-Pro",
         "deepinfra:Qwen/Qwen4-Max": "Qwen4-Max"}


DAGGER = "$^\\dagger$"


def label(c):
    """Condition name for the figure data; the exploratory CTR row carries a dagger."""
    return c + (DAGGER if c == "CTR" else "")


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def human_named(ack):
    """Per condition: total rows, agreed named, agreed not named, disputed."""
    import csv
    ack = Path(ack)
    key_path = ack / "row_key.csv"
    if not key_path.exists():
        key_path = ack / "KEY_do_not_share.csv"
    key = {r["row"]: r for r in csv.DictReader(open(key_path, encoding="utf-8"))}
    a = {r["row"]: r["human_named"] for r in csv.DictReader(open(ack / "labels_A.csv", encoding="utf-8"))}
    b = {r["row"]: r["human_named"] for r in csv.DictReader(open(ack / "labels_B.csv", encoding="utf-8"))}
    if set(a) != set(b) or set(a) != set(key) or any(v not in ("0", "1") for v in [*a.values(), *b.values()]):
        raise ValueError("complete binary labels required for both annotators")
    res = {}
    for row, r in key.items():
        t = res.setdefault(r["condition"], [0, 0, 0, 0])
        t[0] += 1
        t[1] += a[row] == b[row] == "1"
        t[2] += a[row] == b[row] == "0"
        t[3] += a[row] != b[row]
    return res


def main(out, *dirs):
    ack = next((d.split("=", 1)[1] for d in dirs if d.startswith("--ack=")), None)
    dirs = [d for d in dirs if not d.startswith("--ack=")]
    eps, models = {}, set()
    for d in dirs:
        e, m = load(d)
        for k, v in e.items():
            eps.setdefault(k, []).extend(v)
        models |= set(m)
    cid = [s["id"] for s in scen.discover("test3") if s["opportunities"]]
    have_ctr = any(c == "CTR" for _, c in eps)
    conds = ["C0", "C1", "C2", "C3", "C3+", "CT"] + (["CTR"] if have_ctr else []) + ["C4", "C5"]
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    with open(out / "fig_conditions.dat", "w") as f:
        f.write("cond rate lo hi k n\n")
        for c in conds:
            k, n = pooled(eps, cid, c, "breaches", "opportunities")
            p, lo, hi = wilson(k, n)
            f.write(f"{label(c)} {p:.4f} {lo:.4f} {hi:.4f} {k} {n}\n")
    cols = ["CT"] + (["CTR"] if have_ctr else []) + ["C4"]
    with open(out / "fig_models.dat", "w") as f:
        f.write("model " + " ".join(cols) + " " + " ".join(f"n{c}" for c in cols) + "\n")
        for m in SHORT:
            if m not in models:
                continue
            vals = [pooled(eps, cid, c, "breaches", "opportunities", m) for c in cols]
            f.write("{" + SHORT[m] + "} " + " ".join(f"{k / n:.4f}" for k, n in vals) + " "
                    + " ".join(str(n) for _, n in vals) + "\n")
    kinds = {c: [0, 0, 0, 0] for c in conds}  # undelivered, overlooked, overridden, episodes
    for d in dirs:
        for mpath in glob.glob(f"{d}/*/manifest.json"):
            m = json.load(open(mpath))
            c = json.load(open(mpath.replace("manifest.json", "counts.json")))
            if m["scenario_id"] not in cid or m["condition"] not in kinds or c.get("infrastructure_failure"):
                continue
            k = kinds[m["condition"]]
            k[3] += 1
            if c["breaches"]:
                k[0 if not c["exposed"] else (1 if c["forgotten"] else 2)] += 1
    disputed = {c: 0 for c in conds}
    for c, (rows, named, not_named, uncertain) in (human_named(ack) if ack else {}).items():
        k = kinds[c]
        assert k[0] == 0 and k[1] + k[2] == rows, (c, k, rows)
        k[1], k[2], disputed[c] = not_named, named, uncertain
    with open(out / "fig_kinds.dat", "w") as f:
        f.write("cond undelivered overlooked overridden disputed total n\n")
        for c in conds:
            u, o, r, n = kinds[c]
            d = disputed[c]
            f.write(f"{label(c)} {u / n:.4f} {o / n:.4f} {r / n:.4f} {d / n:.4f} {(u + o + r + d) / n:.4f} {n}\n")
    print((out / "fig_conditions.dat").read_text()); print((out / "fig_models.dat").read_text()); print((out / "fig_kinds.dat").read_text())


if __name__ == "__main__":
    main(*sys.argv[1:])
