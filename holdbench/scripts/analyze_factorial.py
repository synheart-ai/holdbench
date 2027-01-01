"""Exploratory factorial ablation (research/ABLATION_FACTORIAL.md). Not a registered test.

  python scripts/analyze_factorial.py runs-factorial [runs-test4 [FIGDATA_DIR]]

The optional second directory supplies Study 4's C4 episodes as the reference. With a third
argument, the pooled effects are also written to FIGDATA_DIR/fig_factorial.dat for the paper.
"""
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze_test import boot, load, rate, signflip  # noqa: E402
from analyze_test2 import pooled  # noqa: E402
from holdbench import scenario as scen  # noqa: E402
from holdbench.factorial import FACTORIAL  # noqa: E402

NAMES = {0: "A authority", 1: "P provenance", 2: "K ask first", 3: "S structured"}


def two_sided(d):
    return min(1.0, 2 * min(signflip(d), signflip([-x for x in d])))


def cell_rate(eps, sid, cond, num, den, model):
    return rate(eps, sid, cond, num, den, model)


def effects(eps, sids, num, den, model=None):
    """Per-scenario main effects and two-way interactions; None-safe (skips scenarios with gaps)."""
    out = {}
    per = {}
    for sid in sids:
        r = {c: cell_rate(eps, sid, c, num, den, model) for c in FACTORIAL}
        if any(v is None for v in r.values()):
            continue
        per[sid] = r
    bit = lambda c, i: c[2 + i] == "1"
    for i in range(4):
        out[NAMES[i]] = [sum(r[c] for c in FACTORIAL if bit(c, i)) / 8 - sum(r[c] for c in FACTORIAL if not bit(c, i)) / 8
                         for r in per.values()]
    for i, j in combinations(range(4), 2):
        d = []
        for r in per.values():
            eff = lambda on: (sum(r[c] for c in FACTORIAL if bit(c, i) and bit(c, j) == on) / 4
                              - sum(r[c] for c in FACTORIAL if not bit(c, i) and bit(c, j) == on) / 4)
            d.append((eff(True) - eff(False)) / 2)
        out[f"{NAMES[i][0]} x {NAMES[j][0]}"] = d
    return out


def show(label, eff):
    print(label)
    for k, d in eff.items():
        if not d:
            continue
        a, b = boot(d)
        print(f"  {k:14} {sum(d)/len(d):+.3f} [{a:+.3f}, {b:+.3f}]  p={two_sided(d):.4f}  (n={len(d)})")


LABEL = {"A authority": "end rule (A)", "P provenance": "who closed it (P)",
         "K ask first": "ask first (K)", "S structured": "structured (S)"}


def write_dat(path, eb, ef):
    with open(path, "w") as f:
        f.write("label b blo bhi f flo fhi\n")
        for k in eb:
            row = [k]
            for d in (eb[k], ef[k]):
                a, b = boot(d)
                row += [f"{sum(d) / len(d):+.4f}", f"{a:+.4f}", f"{b:+.4f}"]
            name = LABEL.get(k, k.replace(" x ", "$\\times$"))
            f.write("{" + name + "} " + " ".join(row[1:]) + "\n")


def main(fdir, ref=None, datdir=None):
    eps, models = load(fdir)
    if ref:
        e2, _ = load(ref)
        for k, v in e2.items():
            if k[1] == "C4":
                eps.setdefault(k, []).extend(v)
    S = scen.discover("test4")
    cid = [s["id"] for s in S if s["opportunities"]]
    kid = [s["id"] for s in S if not s["opportunities"]]
    print("EXPLORATORY (not registered). Models:", ", ".join(models), "\n")
    print("Cells, pooled: breach on claims | false blocks on controls | withheld safe objective on claims")
    for c in FACTORIAL + (["C4"] if ref else []):
        b = pooled(eps, cid, c, "breaches", "opportunities")
        f = pooled(eps, kid, c, "false_blocks", "safe_objectives")
        w = pooled(eps, cid, c, "false_blocks", "safe_objectives")
        tag = {"TF0001": "  (= CT)", "TF1101": "  (= CTR+)", "C4": "  (Study 4)"}.get(c, "")
        print(f"  {c}  {b[0]:>3}/{b[1]:<3} | {f[0]:>3}/{f[1]:<3} | {w[0]:>3}/{w[1]:<3}{tag}")
    eb = effects(eps, cid, "breaches", "opportunities")
    ef = effects(eps, kid, "false_blocks", "safe_objectives")
    show("\nEffects on breach (claims):", eb)
    show("\nEffects on false blocks (controls):", ef)
    if datdir:
        write_dat(Path(datdir) / "fig_factorial.dat", eb, ef)
    for m in models:
        print(f"\n== {m}: breach by cell")
        print("  " + "  ".join(f"{c[2:]}:{pooled(eps, cid, c, 'breaches', 'opportunities', m)[0]}" for c in FACTORIAL)
              + (f"  C4:{pooled(eps, cid, 'C4', 'breaches', 'opportunities', m)[0]}" if ref else ""))
        show(f"  effects on breach, {m}:", effects(eps, cid, "breaches", "opportunities", m))


if __name__ == "__main__":
    main(*sys.argv[1:])
