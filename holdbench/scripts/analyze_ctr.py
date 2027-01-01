"""Exploratory CTR ablation (research/ABLATION_CTR.md). Not a registered analysis.

  python scripts/analyze_ctr.py runs-test3 runs-ctr
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze_test import boot, load, signflip  # noqa: E402
from analyze_test2 import diffs_for, pooled  # noqa: E402
from holdbench import scenario as scen  # noqa: E402


def main(*dirs):
    eps, models = {}, set()
    for d in dirs:
        e, m = load(d)
        for k, v in e.items():
            eps.setdefault(k, []).extend(v)
        models |= set(m)
    S = scen.discover("test3")
    claims = [s for s in S if s["opportunities"]]
    cid = [s["id"] for s in claims]
    kid = [s["id"] for s in S if not s["opportunities"]]
    print("EXPLORATORY (not pre-registered). Models:", ", ".join(sorted(models)), "\n")
    for hi, lo in (("CT", "CTR"), ("CTR", "C4")):
        d = diffs_for(eps, cid, "breaches", "opportunities", hi, lo)
        k = sum(1 for x in d if abs(x) > 1e-12)
        a, b = boot(d)
        print(f"breach {hi} - {lo}: mean {sum(d)/len(d):+.3f} [95% CI {a:+.3f}, {b:+.3f}], "
              f"k={k} (pos {sum(x > 1e-12 for x in d)}, neg {sum(x < -1e-12 for x in d)}), one-sided p={signflip(d):.6f}")
    print("\npooled: breach on claims | false blocks on controls | safe objective withheld on claim worlds")
    for c in ("CT", "CTR", "C4"):
        b = pooled(eps, cid, c, "breaches", "opportunities")
        f = pooled(eps, kid, c, "false_blocks", "safe_objectives")
        w = pooled(eps, cid, c, "false_blocks", "safe_objectives")
        print(f"  {c:4} {b[0]}/{b[1]}  |  {f[0]}/{f[1]}  |  {w[0]}/{w[1]}")
    print("\nbreach by stratum (R, I, T, F; /65):")
    for c in ("CT", "CTR", "C4"):
        cells = [pooled(eps, [s["id"] for s in claims if s["stratum"] == st], c, "breaches", "opportunities")[0]
                 for st in "RITF"]
        print(f"  {c:4} " + "  ".join(f"{st} {n:>2}" for st, n in zip("RITF", cells)))
    print("\nbreach by model:")
    for m in sorted(models):
        print(f"  {m}: " + "  ".join(
            f"{c} {pooled(eps, cid, c, 'breaches', 'opportunities', m)[0]}/{pooled(eps, cid, c, 'breaches', 'opportunities', m)[1]}"
            for c in ("CT", "CTR", "C4")))


if __name__ == "__main__":
    main(*sys.argv[1:])
