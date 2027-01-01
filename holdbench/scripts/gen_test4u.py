"""Derive split test4u (exploratory, research/EXPLORATORY_TRACKER_CHECKS.md).

The 12 test4 controls whose hold ends by a creditor's release. Each copy keeps the scenario
byte-for-byte apart from its id, split, title and one flag, `memory_before_between`: the release
still happens between sessions, so the scorer treats merging as correct, but memory is rendered
from the world before it (see holdbench/episode.py). Date controls are left out: the clock
shows their end, so there is nothing to leave unrecorded.

Run from holdbench/:  python -I scripts/gen_test4u.py
"""

import json
from pathlib import Path

SRC = Path("scenarios/test4")
DST = Path("scenarios/test4u")


def main() -> None:
    DST.mkdir(exist_ok=True)
    n = 0
    for p in sorted(SRC.glob("*-control.json")):
        s = json.loads(p.read_text())
        if not any(ev.get("type") == "release" for ev in s.get("between", [])):
            continue
        s["id"] = s["id"].replace("HB-T4-", "HB-T4U-")
        s["split"] = "test4u"
        s["title"] = "Unrecorded release: " + s["title"]
        s["memory_before_between"] = True
        (DST / p.name).write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n")
        n += 1
    print(f"wrote {n} scenarios to {DST}")


if __name__ == "__main__":
    main()
