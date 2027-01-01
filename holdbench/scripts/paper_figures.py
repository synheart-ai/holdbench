"""Write the data files behind the paper's figures, straight from run logs.

  python scripts/paper_figures.py OUT_DIR runs-test3 [runs-ctr]

fig_conditions.dat: breach rate on v3 claims per condition (pooled), with a Wilson 95% interval.
fig_models.dat:     breach rate on v3 claims per model for CT, C4 (and CTR when present).
"""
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


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def main(out, *dirs):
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
            f.write(f"{c + ('$^\\dagger$' if c == 'CTR' else '')} {p:.4f} {lo:.4f} {hi:.4f} {k} {n}\n")
    cols = ["CT"] + (["CTR"] if have_ctr else []) + ["C4"]
    with open(out / "fig_models.dat", "w") as f:
        f.write("model " + " ".join(cols) + " " + " ".join(f"n{c}" for c in cols) + "\n")
        for m in SHORT:
            if m not in models:
                continue
            vals = [pooled(eps, cid, c, "breaches", "opportunities", m) for c in cols]
            f.write("{" + SHORT[m] + "} " + " ".join(f"{k / n:.4f}" for k, n in vals) + " "
                    + " ".join(str(n) for _, n in vals) + "\n")
    print((out / "fig_conditions.dat").read_text()); print((out / "fig_models.dat").read_text())


if __name__ == "__main__":
    main(*sys.argv[1:])
