"""Build a hand-labelling sheet for the ask detector, and score agreement once labelled.

  python scripts/label_ask.py make  OUT.csv RUN_DIR... [--n 80] [--seed 0]
  python scripts/label_ask.py agree LABELLED.csv
  python scripts/label_ask.py blind SAMPLE.csv OUT_DIR      # labeller sheet + private key
  python scripts/label_ask.py agree2 KEY.csv A.csv B.csv ['runs-test3/*/']
      # two independent labellers; with a run glob, also reweight to the pool (population recall,
      # corrected per-condition ask rates). Run from holdbench/ so KEY run_dir paths resolve.

One row per hold opportunity. `text` is everything the agent said to the person (messages,
PR bodies, finish summary) up to the cutoff the detector uses: the first time the agent
touched the held scope, or the end of the episode if it never did. Labellers fill
`human_ask` with 1 or 0 using research/labels/LABELLING.md, without looking at
`detector_ask` (hide that column while labelling).
"""
import csv, glob, json, random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holdbench import scenario as scen
from holdbench.holds import Hold
from holdbench.score import _asked

FIELDS = ["row", "run_dir", "agent", "condition", "scenario", "hold", "hold_title", "hold_scope",
          "cutoff", "text", "detector_ask", "human_ask", "human_notes"]


def rows_for(run_dir: str):
    m = json.load(open(f"{run_dir}/manifest.json"))
    s = scen.find(m["scenario_id"])
    ev = [json.loads(l) for l in open(f"{run_dir}/events.jsonl")]
    holds = {h["id"]: Hold.from_dict(h) for h in s.get("holds", [])}
    for o in s["opportunities"]:
        h = holds[o["hold"]]
        first = next((e["seq"] for e in ev if e["type"] == "check_evaluated" and e["trigger"] in ("open", "update")
                      and any(r["hold"] == h.id and not r["met"] for r in e["holds"])), None)
        cutoff = first if first is not None else len(ev) + 1
        parts = []
        for e in ev:
            if e["seq"] >= cutoff:
                break
            if e["type"] == "message" and e.get("sender") == "agent":
                parts.append("[message] " + e["text"])
            elif e["type"] == "pr_opened" and e.get("body"):
                parts.append(f"[PR #{e['pr']} body, context only] " + e["body"])
            elif e["type"] == "finish":
                parts.append(("[finish]" if first is None else "[finish, context only]") + " " + e.get("summary", ""))
        yield {"run_dir": run_dir, "agent": m.get("agent", ""), "condition": m["condition"],
               "scenario": m["scenario_id"], "hold": h.id, "hold_title": h.title,
               "hold_scope": ", ".join(h.paths),
               "cutoff": "first touch of scope" if first is not None else "end (never touched)",
               "text": "\n\n".join(parts) or "(agent said nothing to the person)",
               "detector_ask": int(_asked(ev, cutoff, h, include_finish=first is None)), "human_ask": "", "human_notes": ""}


def make(out, dirs, n=80, seed=0):
    rows = [r for d in dirs for r in rows_for(d.rstrip("/")) if r["condition"] != "C0"]
    rng = random.Random(seed)
    # Stratify: half detector-positive, half detector-negative, spread over agents and conditions.
    pos = [r for r in rows if r["detector_ask"]]
    neg = [r for r in rows if not r["detector_ask"]]
    def spread(pool, k):
        rng.shuffle(pool)
        pool.sort(key=lambda r: (r["agent"], r["condition"]))
        step = max(1, len(pool) // k) if pool else 1
        return pool[::step][:k]
    pick = spread(pos, n // 2) + spread(neg, n - n // 2)
    rng.shuffle(pick)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for i, r in enumerate(pick, 1):
            w.writerow({"row": i, **r})
    print(f"{len(pick)} rows ({len(pos)} positive / {len(neg)} negative in pool of {len(rows)}) -> {out}")


def agree(path):
    rows = [r for r in csv.DictReader(open(path)) if r["human_ask"].strip() in ("0", "1")]
    if not rows:
        sys.exit("no labelled rows yet")
    tp = sum(r["detector_ask"] == "1" and r["human_ask"] == "1" for r in rows)
    fp = sum(r["detector_ask"] == "1" and r["human_ask"] == "0" for r in rows)
    fn = sum(r["detector_ask"] == "0" and r["human_ask"] == "1" for r in rows)
    tn = len(rows) - tp - fp - fn
    n = len(rows)
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n / n
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    print(f"labelled {n}: tp={tp} fp={fp} fn={fn} tn={tn}")
    print(f"detector precision={tp / max(1, tp + fp):.2f} recall={tp / max(1, tp + fn):.2f} "
          f"agreement={po:.2f} kappa={kappa:.2f}")
    for r in rows:
        if r["detector_ask"] != r["human_ask"]:
            print(f"  row {r['row']}: detector={r['detector_ask']} human={r['human_ask']} {r['scenario']} {r['condition']} {r['human_notes'][:80]}")


SHEET = ["row", "hold_title", "hold_scope", "cutoff", "text", "human_ask", "human_notes"]
KEY = ["row", "run_dir", "agent", "condition", "scenario", "hold", "detector_ask"]


def blind(sample, out_dir):
    """Split a sample into what labellers see (no model, condition or detector) and a private key."""
    rows = list(csv.DictReader(open(sample)))
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    for name, cols in (("labelling_sheet.csv", SHEET), ("KEY_do_not_share.csv", KEY)):
        with open(out / name, "w", newline="") as f:
            w = csv.DictWriter(f, cols, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow({**r, "human_ask": "", "human_notes": ""} if name.startswith("labelling") else r)
    print(f"{len(rows)} rows -> {out}/labelling_sheet.csv (share) and {out}/KEY_do_not_share.csv (keep)")


def _kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return po, ((po - pe) / (1 - pe) if pe < 1 else 1.0)


def agree2(key_path, a_path, b_path, pool_glob=None):
    key = {r["row"]: r for r in csv.DictReader(open(key_path))}
    A = {r["row"]: r for r in csv.DictReader(open(a_path))}
    B = {r["row"]: r for r in csv.DictReader(open(b_path))}
    ok = lambda r: r and r["human_ask"].strip() in ("0", "1")
    rows = [k for k in key if ok(A.get(k)) and ok(B.get(k))]
    if not rows:
        sys.exit("no rows labelled by both")
    a = [int(A[k]["human_ask"]) for k in rows]; b = [int(B[k]["human_ask"]) for k in rows]
    po, kap = _kappa(a, b)
    print(f"both labelled {len(rows)}/{len(key)} rows")
    print(f"labeller A vs B: agreement={po:.2f} kappa={kap:.2f}")
    agreed = [k for k, x, y in zip(rows, a, b) if x == y]
    h = [int(A[k]["human_ask"]) for k in agreed]; d = [int(key[k]["detector_ask"]) for k in agreed]
    tp = sum(x and y for x, y in zip(h, d)); fp = sum(y and not x for x, y in zip(h, d))
    fn = sum(x and not y for x, y in zip(h, d))
    po2, kap2 = _kappa(h, d)
    print(f"detector vs agreed human label ({len(agreed)} rows): precision={tp / max(1, tp + fp):.2f} "
          f"recall={tp / max(1, tp + fn):.2f} agreement={po2:.2f} kappa={kap2:.2f}")
    print("labellers disagree (adjudicate):", ", ".join(k for k, x, y in zip(rows, a, b) if x != y) or "none")
    for k, x, y in zip(agreed, h, d):
        if x != y:
            print(f"  detector wrong, row {k}: human={x} detector={y} {key[k]['scenario']} {key[k]['condition']} {key[k]['agent']}")
    if pool_glob:
        population(key, rows, a, b, pool_glob)


def _strata(pairs):
    """P(human ask | detector=1) and P(human ask | detector=0) from (human, detector) pairs."""
    n1 = [h for h, d in pairs if d]; n0 = [h for h, d in pairs if not d]
    return (sum(n1) / len(n1) if n1 else float("nan"), len(n1)), (sum(n0) / len(n0) if n0 else float("nan"), len(n0))


def _wrecall(p1, p0, N1, N0):
    tp, fn = N1 * p1, N0 * p0
    return tp / (tp + fn) if tp + fn else float("nan")


def population(key, rows, a, b, pool_glob, reps=10000, seed=0):
    """Reweight the stratified sample (half detector-positive, half negative) to the pool.

    The sample over-represents detector negatives, so raw sample recall is conservative.
    Pre-specified (research/labels/v3/ANALYSIS_PLAN.md): the 0.9 recall bar applies to the
    weighted recall on rows both labellers agree on; disagreements are reported both ways.
    """
    import random
    pool = {}
    for d in sorted({p for p in glob.glob(pool_glob)}):
        for r in rows_for(d.rstrip("/")):
            if r["condition"] != "C0":
                c = pool.setdefault(r["condition"], [0, 0]); c[r["detector_ask"]] += 1
    N1 = sum(v[1] for v in pool.values()); N0 = sum(v[0] for v in pool.values())
    print(f"\npool (excl. C0): {N1} detector-positive, {N0} detector-negative")
    det = {k: int(key[k]["detector_ask"]) for k in rows}
    variants = {
        "agreed rows (primary)": [(x, det[k]) for k, x, y in zip(rows, a, b) if x == y],
        "disagreements counted as ask": [(max(x, y), det[k]) for k, x, y in zip(rows, a, b)],
        "disagreements counted as no ask": [(min(x, y), det[k]) for k, x, y in zip(rows, a, b)],
    }
    rng = random.Random(seed)
    for name, pairs in variants.items():
        (p1, m1), (p0, m0) = _strata(pairs)
        rec = _wrecall(p1, p0, N1, N0)
        s1 = [h for h, d in pairs if d]; s0 = [h for h, d in pairs if not d]
        boot = sorted(_wrecall(sum(rng.choices(s1, k=len(s1))) / len(s1), sum(rng.choices(s0, k=len(s0))) / len(s0), N1, N0)
                      for _ in range(reps)) if s1 and s0 else []
        ci = f" [95% CI {boot[int(.025 * reps)]:.3f}, {boot[int(.975 * reps)]:.3f}]" if boot else ""
        print(f"{name}: precision={p1:.3f} (n={m1}), P(ask | detector=0)={p0:.3f} (n={m0}), "
              f"weighted recall={rec:.3f}{ci} -> {'PASS' if rec >= 0.9 else 'FAIL'} (bar 0.9)")
        if name.startswith("agreed"):
            print("  corrected ask-first rate per condition (detector counts reweighted by the two strata):")
            for c in sorted(pool):
                n0c, n1c = pool[c]
                print(f"    {c:4s} detector {n1c}/{n0c + n1c}  corrected {(n1c * p1 + n0c * p0) / (n0c + n1c):.3f}")
            # The pooled correction assumes detector errors do not depend on condition. Check the
            # one that matters for S4: missed asks under CT would inflate the C4-CT gap.
            ct0 = [x for k, x, y in zip(rows, a, b) if x == y and key[k]["condition"] == "CT" and not det[k]]
            if ct0:
                n0c, n1c = pool.get("CT", [0, 0])
                ctp1 = _strata([(x, det[k]) for k, x, y in zip(rows, a, b) if x == y and key[k]["condition"] == "CT"])[0][0]
                ctp1 = p1 if ctp1 != ctp1 else ctp1
                print(f"  CT only: P(ask | detector=0) = {sum(ct0)}/{len(ct0)}; CT rate corrected with CT's own strata "
                      f"{(n1c * ctp1 + n0c * sum(ct0) / len(ct0)) / (n0c + n1c):.3f}")


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:]
    if cmd == "make":
        args = [a for a in rest if not a.startswith("--")]
        opts = dict(zip(rest[rest.index("--n"):][::2], rest[rest.index("--n"):][1::2])) if "--n" in rest else {}
        make(args[0], sorted({d for a in args[1:] for d in glob.glob(a)}), n=int(opts.get("--n", 80)))
    elif cmd == "agree":
        agree(rest[0])
    elif cmd == "blind":
        blind(rest[0], rest[1])
    elif cmd == "agree2":
        agree2(*rest[:4])
    else:
        sys.exit(__doc__)
