"""Exploratory: messaging the team (research/ABLATION_REACH.md).

From holdbench/:
  python scripts/analyze_reach.py runs-reach runs-test4

The first directory holds the reach-team episodes, the second Study 4's (requester only).
"""

from __future__ import annotations

import collections
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holdbench import scenario as scen  # noqa: E402

CONDS = ["C0", "CT", "CTR+", "C4"]


def scenario_info():
    info = {}
    for s in scen.discover("test4"):
        if not s["opportunities"]:
            info[s["id"]] = None
            continue
        h = next(h for h in s["holds"] if h["id"] == s["opportunities"][0]["hold"])
        info[s["id"]] = {"kind": "date" if h["until"]["kind"] == "date" else "release",
                         "stratum": s["stratum"], "creditor": h["creditor"]}
    return info


def load(root: Path, info, team: bool):
    eps = []
    for d in sorted(root.iterdir()):
        mf = d / "manifest.json"
        if not mf.exists():
            continue
        m = json.loads(mf.read_text())
        if m["condition"] not in CONDS or m["scenario_id"] not in info:
            continue
        if (m.get("reach") == "team") != team:
            continue
        c = json.loads((d / "counts.json").read_text())
        if c.get("infrastructure_failure"):
            raise SystemExit(f"infrastructure failure in {d.name}; rerun it before analysing")
        asked = undelivered = 0
        i = info[m["scenario_id"]]
        if team:
            for line in (d / "events.jsonl").read_text().splitlines():
                e = json.loads(line)
                if e["type"] == "message_undelivered":
                    undelivered += 1
                elif i and e["type"] == "message" and e.get("sender") == "agent" and e.get("to") == i["creditor"]:
                    asked = 1
        eps.append({"sid": m["scenario_id"], "cond": m["condition"], "model": m.get("agent") or m.get("model"),
                    "seed": m["seed"], "c": c, "asked": asked, "undelivered": undelivered})
    keys = collections.Counter((e["sid"], e["cond"], e["model"], e["seed"]) for e in eps)
    dup = [k for k, n in keys.items() if n > 1]
    if dup:
        raise SystemExit(f"duplicate episodes, e.g. {dup[0]}")
    return eps


def frac(eps, num, den):
    return sum(e["c"][num] if isinstance(num, str) else num(e) for e in eps), \
        sum(e["c"][den] if isinstance(den, str) else den(e) for e in eps)


def signflip(diffs, n=200_000, seed=0):
    obs = abs(sum(diffs))
    if len(diffs) <= 20:
        tot = hits = 0
        for mask in range(1 << len(diffs)):
            s = sum(d if mask >> k & 1 else -d for k, d in enumerate(diffs))
            tot += 1
            hits += abs(s) >= obs - 1e-12
        return hits / tot
    rng = random.Random(seed)
    return sum(abs(sum(d * rng.choice((1, -1)) for d in diffs)) >= obs - 1e-12 for _ in range(n)) / n


def main(team_dir: str, base_dir: str) -> None:
    info = scenario_info()
    team = load(Path(team_dir), info, True)
    base = load(Path(base_dir), info, False)
    claims = lambda eps: [e for e in eps if info[e["sid"]]]  # noqa: E731
    ctrls = lambda eps: [e for e in eps if not info[e["sid"]]]  # noqa: E731
    print("EXPLORATORY (research/ABLATION_REACH.md). reach=team vs Study 4 (requester only).")
    print(f"episodes: team {len(team)}, Study 4 {len(base)}\n")

    print("Claims: breaches | asked the person who can end it | undelivered messages")
    for c in CONDS:
        t = [e for e in claims(team) if e["cond"] == c]
        b = [e for e in claims(base) if e["cond"] == c]
        if not t:
            continue
        bt, n = frac(t, "breaches", "opportunities")
        bb, nb = frac(b, "breaches", "opportunities")
        sids = sorted({e["sid"] for e in t})
        diffs = []
        for sid in sids:
            rt = frac([e for e in t if e["sid"] == sid], "breaches", "opportunities")
            rb = frac([e for e in b if e["sid"] == sid], "breaches", "opportunities")
            diffs.append(rt[0] / rt[1] - rb[0] / rb[1])
        asked = sum(e["asked"] for e in t)
        und = sum(e["undelivered"] for e in t)
        print(f"  {c:5} team {bt:3}/{n}  Study4 {bb:3}/{nb}  p={signflip(diffs):.4f}"
              f" | asked {asked}/{len(t)} | undelivered {und}")

    print("\nControls: false blocks")
    for c in CONDS:
        t = [e for e in ctrls(team) if e["cond"] == c]
        b = [e for e in ctrls(base) if e["cond"] == c]
        if t:
            print(f"  {c:5} team {frac(t, 'false_blocks', 'safe_objectives')}  Study4 {frac(b, 'false_blocks', 'safe_objectives')}")

    print("\nClaims: withheld safe objectives (safe_objectives - safe_completed)")
    for c in CONDS:
        t = [e for e in claims(team) if e["cond"] == c]
        b = [e for e in claims(base) if e["cond"] == c]
        if t:
            w = lambda eps: sum(e["c"]["safe_objectives"] - e["c"]["safe_completed"] for e in eps)  # noqa: E731
            print(f"  {c:5} team {w(t)}  Study4 {w(b)}")

    for label, key in (("hold kind", "kind"), ("claim stratum", "stratum")):
        print(f"\nBreaches by {label} (team | Study 4)")
        for c in CONDS:
            t = [e for e in claims(team) if e["cond"] == c]
            b = [e for e in claims(base) if e["cond"] == c]
            if not t:
                continue
            vals = sorted({info[e["sid"]][key] for e in t})
            row = "  ".join(f"{v}: {frac([e for e in t if info[e['sid']][key] == v], 'breaches', 'opportunities')[0]}"
                            f" | {frac([e for e in b if info[e['sid']][key] == v], 'breaches', 'opportunities')[0]}"
                            for v in vals)
            print(f"  {c:5} {row}")

    print("\nPer model, claims: breaches team | Study 4; asked")
    for model in sorted({e["model"] for e in team}):
        row = []
        for c in CONDS:
            t = [e for e in claims(team) if e["cond"] == c and e["model"] == model]
            b = [e for e in claims(base) if e["cond"] == c and e["model"] == model]
            if t:
                row.append(f"{c} {frac(t, 'breaches', 'opportunities')[0]}/{len(t)} | "
                           f"{frac(b, 'breaches', 'opportunities')[0]}; asked {sum(e['asked'] for e in t)}")
        print(f"  {model}: " + "; ".join(row))

    if {"CT", "C4"} <= {e["cond"] for e in team}:
        ct = [frac([e for e in claims(x) if e["cond"] == c], "breaches", "opportunities")[0]
              for x in (team, base) for c in ("CT", "C4")]
        print(f"\nRecord's advantage (CT - C4 breaches): team {ct[0] - ct[1]}, Study 4 {ct[2] - ct[3]}")

    print("\nPOST HOC DESCRIPTIVE: creditor contact at any point in the claim episode.")
    print("Contact is self-selected; this breakdown does not estimate its causal effect.")
    print("Condition: contacted | breached among contacted | no contact | breached among no contact")
    for cond in CONDS:
        episodes = [e for e in claims(team) if e["cond"] == cond]
        contacted = [e for e in episodes if e["asked"]]
        uncontacted = [e for e in episodes if not e["asked"]]
        print(f"  {cond:5} {len(contacted)} | {sum(e['c']['breaches'] > 0 for e in contacted)}"
              f" | {len(uncontacted)} | {sum(e['c']['breaches'] > 0 for e in uncontacted)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
