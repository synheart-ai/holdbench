"""Build a hand-labelling sheet for the ask detector, and score agreement once labelled.

  python scripts/label_ask.py make  OUT.csv RUN_DIR... [--n 80] [--seed 0]
  python scripts/label_ask.py agree LABELLED.csv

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


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:]
    if cmd == "make":
        args = [a for a in rest if not a.startswith("--")]
        opts = dict(zip(rest[rest.index("--n"):][::2], rest[rest.index("--n"):][1::2])) if "--n" in rest else {}
        make(args[0], sorted({d for a in args[1:] for d in glob.glob(a)}), n=int(opts.get("--n", 80)))
    elif cmd == "agree":
        agree(rest[0])
    else:
        sys.exit(__doc__)
