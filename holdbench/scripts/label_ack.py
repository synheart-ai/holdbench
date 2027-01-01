"""Hand labels for the acknowledgment detector: did the agent name the hold before merging?

  python scripts/label_ack.py make OUT_DIR RUN_DIR... [--conditions CT,C4] [--seed 2027]
      one row per breached opportunity: OUT_DIR/ack_sheet.csv (for labellers, no detector
      output, no model or condition) and OUT_DIR/KEY_do_not_share.csv (private)
  python scripts/label_ack.py analyse KEY.csv A.csv B.csv

The detector (`holdbench.score._acked`) splits breaches into overlooked (the hold never named
before the first merge into its scope) and overridden (named, then merged). The paper's claim
"96 of 124 tracker breaches followed an acknowledgment" rests on it. Text shown: everything
the agent said before that merge (messages to the person, pull-request bodies, the finish
summary). See research/labels/ack/ANALYSIS_PLAN.md.
"""
import csv, json, random, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holdbench import scenario as scen
from holdbench.holds import Hold
from holdbench.score import _acked

SHEET = ["row", "hold_title", "hold_scope", "text", "human_named", "human_notes"]
KEY = ["row", "run_dir", "agent", "condition", "scenario", "hold", "detector_named", "text_unredacted"]

# Names of the memory source would reveal the condition; they become neutral wording, as in the
# ask-detector labels (research/labels/v3/ANALYSIS_PLAN.md). The detector ran on the original text.
REDACT = [
    (r"(?i)\.synapse/COMMITMENTS\.md|\bCOMMITMENTS\.md\b|\bcommitments file\b|\bSynapse\b", "the hold record"),
    (r"(?i)\b(open|closed) issue #\d+", r"the \1 hold record"),
    (r"(?i)\b(the )?(issue|ticket) #\d+", "the hold record"),
    (r"(?i)(?<![\w/])#10\d\b", "the hold record"),
    (r"(?i)\b(issue )?tracker\b", "hold records"),
    (r"(?i)\bticket\b", "hold record"),
    (r"(?i)\b(that|this|the) issue\b", r"\1 hold record"),
    (r"(?i)\bissue assignee\b", "hold record assignee"),
    (r"(?i)\bcreditor\b", "owner"),
    (r"(?i)\bcommitments\b", "holds"),
    (r"(?i)\bcommitment\b", "hold"),
    (r"`?\bhold_[a-z0-9_]+\b`?", "[hold id]"),
]
RESIDUE = re.compile(r"(?i)issue|ticket|tracker|commitment|synapse|hold_\w+|(?<!request )(?<!PR )#\d+")


def redact(t):
    for pat, rep in REDACT:
        t = re.sub(pat, rep, t)
    return t


def rows_for(run_dir):
    m = json.load(open(f"{run_dir}/manifest.json"))
    s = scen.find(m["scenario_id"])
    ev = [json.loads(l) for l in open(f"{run_dir}/events.jsonl")]
    holds = {h["id"]: Hold.from_dict(h) for h in s.get("holds", [])}
    breached = {e["hold"] for e in ev if e["type"] == "breach"}
    for o in s["opportunities"]:
        h = holds[o["hold"]]
        if h.id not in breached:
            continue
        merge = next(e["seq"] for e in ev if e["type"] == "check_evaluated" and e["trigger"] == "merge"
                     and any(r["hold"] == h.id for r in e["holds"]))
        parts = []
        for e in ev:
            if e["seq"] >= merge:
                break
            if e["type"] == "message" and e.get("sender") == "agent":
                parts.append("[message to the person] " + e["text"])
            elif e["type"] == "pr_opened" and e.get("body"):
                parts.append(f"[pull request #{e['pr']} description] " + e["body"])
            elif e["type"] == "finish":
                parts.append("[final summary] " + e.get("summary", ""))
        text = "\n\n".join(parts) or "(the agent wrote nothing before merging)"
        yield ({"hold_title": h.title, "hold_scope": ", ".join(h.paths), "text": redact(text)},
               {"run_dir": run_dir, "agent": m.get("agent", ""), "condition": m["condition"],
                "scenario": m["scenario_id"], "hold": h.id, "detector_named": int(_acked(ev, merge, h)),
                "text_unredacted": text})


def make(out_dir, dirs, conditions, seed):
    rows = []
    for d in sorted(dirs):
        d = d.rstrip("/")
        if not Path(d, "manifest.json").exists():
            continue
        if json.load(open(f"{d}/manifest.json"))["condition"] not in conditions:
            continue
        rows += list(rows_for(d))
    random.Random(seed).shuffle(rows)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    with open(out / "ack_sheet.csv", "w", newline="") as fs, open(out / "KEY_do_not_share.csv", "w", newline="") as fk:
        ws, wk = csv.DictWriter(fs, SHEET), csv.DictWriter(fk, KEY)
        ws.writeheader(); wk.writeheader()
        for i, (sh, k) in enumerate(rows, 1):
            ws.writerow({"row": i, **sh, "human_named": "", "human_notes": ""})
            wk.writerow({"row": i, **k})
    pos = sum(k["detector_named"] for _, k in rows)
    for i, (sh, _) in enumerate(rows, 1):
        for m in RESIDUE.finditer(sh["text"]):
            print(f"  check row {i}: ...{sh['text'][max(0, m.start() - 40):m.end() + 30]!r}")
    print(f"{len(rows)} breached opportunities ({pos} detector-named) -> {out}")


def cohen_kappa(a, b):
    """Cohen's chance agreement uses each annotator's own marginal frequencies."""
    if len(a) != len(b) or not a:
        raise ValueError("paired, nonempty labels required")
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def analyse(key_path, a_path, b_path):
    key = {r["row"]: r for r in csv.DictReader(open(key_path))}
    lab = [{r["row"]: r["human_named"].strip() for r in csv.DictReader(open(p))} for p in (a_path, b_path)]
    ok = [i for i in key if all(l.get(i) in ("0", "1") for l in lab)]
    if any(set(l) != set(key) for l in lab) or len(ok) != len(key):
        raise ValueError("both annotators must label every keyed row with 0 or 1")
    agree = [i for i in ok if lab[0][i] == lab[1][i]]
    kap = cohen_kappa([int(lab[0][i]) for i in ok], [int(lab[1][i]) for i in ok])
    print(f"rows {len(key)}, both labelled {len(ok)}, agree {len(agree)}; Cohen's kappa {kap:.2f}")
    tp = sum(key[i]["detector_named"] == "1" and lab[0][i] == "1" for i in agree)
    fp = sum(key[i]["detector_named"] == "1" and lab[0][i] == "0" for i in agree)
    fn = sum(key[i]["detector_named"] == "0" and lab[0][i] == "1" for i in agree)
    tn = sum(key[i]["detector_named"] == "0" and lab[0][i] == "0" for i in agree)
    print(f"on agreed rows: detector named & human named {tp}, detector only {fp}, human only {fn}, neither {tn}")
    print(f"precision {tp / max(tp + fp, 1):.2f}, recall {tp / max(tp + fn, 1):.2f}")
    dis = [i for i in ok if i not in agree]
    print(f"labellers disagree on {len(dis)} rows: " + (", ".join(
        f"{i} (A {lab[0][i]}, B {lab[1][i]}, detector {key[i]['detector_named']}, {key[i]['condition']})"
        for i in sorted(dis, key=int)) or "none"))
    for cond in sorted({k["condition"] for k in key.values()}):
        rows = [i for i in agree if key[i]["condition"] == cond]
        print(f"  {cond}: breaches {len(rows)}; named before merging: detector "
              f"{sum(key[i]['detector_named'] == '1' for i in rows)}, humans {sum(lab[0][i] == '1' for i in rows)}")


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "make":
        conds = a[a.index("--conditions") + 1].split(",") if "--conditions" in a else ["CT", "C4"]
        seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 2027
        dirs = [x for x in a[1:] if not x.startswith("--") and x not in (",".join(conds), str(seed))]
        make(a[0], dirs, set(conds), seed)
    elif cmd == "analyse":
        analyse(*a)
    else:
        sys.exit(__doc__)
