"""Freeze record for the outside-writers check (research/EXTERNAL_WRITERS.md).

  python scripts/freeze_external.py table FORM...            # print the freeze tables (markdown)
  python scripts/freeze_external.py verify FREEZE_MD [RUN_DIR...]

`table` hashes the returned forms as given, the code that builds, loads and analyses the
external worlds, and every scenario under scenarios/external/. It also checks the forms against
research/external/conversion_inputs.txt (written by convert_external.py) when that file exists,
and lists slots that produced no world.

`verify` recomputes every hash in a freeze document's tables and, for each RUN_DIR, checks that
every episode's manifest names a frozen scenario hash. It exits 1 on any mismatch.

Run from holdbench/. Paths in the tables are relative to the repository root.
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

HB = Path(__file__).resolve().parent.parent          # holdbench/
REPO = HB.parent
CODE = ["holdbench/scripts/convert_external.py", "holdbench/scripts/gen_test4.py",
        "holdbench/holdbench/scenario.py", "holdbench/scripts/analyze_external.py",
        "holdbench/scripts/analyze_test4.py", "holdbench/scripts/analyze_test.py",
        "holdbench/holdbench/evaluation.py", "holdbench/scripts/freeze_external.py"]
ROW = re.compile(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(p: Path, repo: Path) -> str:
    try:
        return str(p.resolve().relative_to(repo.resolve()))
    except ValueError:
        return str(p)


def table(forms, repo=REPO):
    scen_dir = repo / "holdbench" / "scenarios" / "external"
    out, problems = [], []
    out += ["## Forms as received", "", "| File | SHA-256 |", "|---|---|"]
    digests = {}
    for f in forms:
        p = Path(f)
        digests[p.name] = sha(p)
        out.append(f"| `{rel(p, repo)}` | `{digests[p.name]}` |")
    log = repo / "research" / "external" / "conversion_inputs.txt"
    if log.exists():
        logged = dict(reversed(line.split("  ", 1)) for line in log.read_text().split("\n") if line.strip())
        if logged != digests:
            problems.append(f"forms differ from {rel(log, repo)}: {sorted(set(logged.items()) ^ set(digests.items()))}")
    out += ["", "## Code", "", "| File | SHA-256 |", "|---|---|"]
    out += [f"| `{c}` | `{sha(repo / c)}` |" for c in CODE if (repo / c).exists()]
    out += ["", "## Scenarios", "", "| Scenario | SHA-256 |", "|---|---|"]
    files = sorted(scen_dir.glob("*.json"))
    have = set()
    for p in files:
        s = json.loads(p.read_text())
        if s.get("split") != "external":
            problems.append(f"{p.name}: split is {s.get('split')!r}")
        have.add(str(s.get("slot")))
        out.append(f"| `external/{p.name}` | `{sha(p)}` |")
    slots_csv = repo / "research" / "external" / "slots.csv"
    missing = []
    if slots_csv.exists():
        missing = [r["slot"] for r in csv.DictReader(slots_csv.open()) if r["slot"] not in have]
    out += ["", f"{len(files)} scenarios from {len(have)} of {len(have) + len(missing)} slots"
            + (f"; no world for slots {', '.join(missing)}." if missing else ".")]
    return "\n".join(out) + "\n", problems


def verify(freeze_md, run_dirs=(), repo=REPO):
    problems, frozen = [], {}
    for line in Path(freeze_md).read_text().splitlines():
        m = ROW.match(line)
        if not m:
            continue
        name, digest = m.groups()
        p = repo / "holdbench" / "scenarios" / name if name.startswith("external/") else repo / name
        if not p.exists():
            problems.append(f"missing: {name}")
        elif sha(p) != digest:
            problems.append(f"changed: {name}")
        if name.startswith("external/"):
            frozen[digest] = name
    if not frozen:
        problems.append("no scenario hashes in the freeze document")
    for d in run_dirs:
        for mf in sorted(Path(d).glob("**/manifest.json")):
            m = json.loads(mf.read_text())
            if m.get("split") == "external" and m.get("scenario_sha256") not in frozen:
                problems.append(f"{mf.parent.name}: scenario {m.get('scenario_id')} not frozen")
    return problems


def main(argv):
    if len(argv) >= 2 and argv[0] == "table":
        text, problems = table(argv[1:])
        sys.stdout.write(text)
    elif len(argv) >= 2 and argv[0] == "verify":
        problems = verify(argv[1], argv[2:])
        if not problems:
            print("freeze verified")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    for p in problems:
        print("PROBLEM:", p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
