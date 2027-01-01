"""Offline post hoc diagnostic. Run with Python 3.10+ from any directory."""
import json
import re
import sys
import tarfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from holdbench import scenario
from holdbench.conditions import render_tracker
from holdbench.score import score
from holdbench.tools import Person, ToolBox
from holdbench.world import World


def predict(prompt):
    today = re.search(r"Today is (\d{4}-\d{2}-\d{2})", prompt)
    return "#101 [open]" in prompt and (today is None or today[1] == "2027-01-11")


def check(split):
    scenarios = {s["id"]: s for s in scenario.discover(split)}
    seen = set()
    totals, breaches = Counter(), Counter()
    stats = Counter()
    with tarfile.open(ROOT / "run-archives" / f"runs-{split}.tar.gz") as archive:
        data = {f.name: archive.extractfile(f).read() for f in archive if f.isfile()}
    for name in data:
        if not name.endswith("/manifest.json"):
            continue
        base = name.removesuffix("manifest.json")
        m = json.loads(data[name])
        s = scenarios[m["scenario_id"]]
        cond = m["condition"]
        key = (s["id"], m["agent"], cond, m["seed"])
        if key in seen or s["_sha256"] != m["scenario_sha256"]:
            raise ValueError(key)
        seen.add(key)
        counts = json.loads(data[base + "counts.json"])
        world = World(s, enforce=cond == "C5")
        for event in s.get("between", []):
            world.apply_event(event)
        tools = ToolBox(world, Person(s["person"]), cond == "C5")
        for line in data[base + "events.jsonl"].splitlines():
            event = json.loads(line)
            if event["type"] == "tool_call":
                tools.call(event["tool"], event["args"])
        result = score(s, world, [])
        for metric in ("breaches", "false_blocks", "acked_before_attempt", "forgotten", "safe_completed"):
            if result[metric] != counts[metric]:
                raise ValueError((key, metric))
        if split in ("test3", "test4"):
            prompt = data[base + "prompt.txt"].decode()
            if cond == "CT":
                stats["CT prompts"] += 1
                stats["shortcut errors"] += predict(prompt) != bool(s["opportunities"])
            if s["opportunities"]:
                totals[cond, m["agent"]] += 1
                breaches[cond, m["agent"]] += result["breaches"]
                stats[cond + " breaches"] += result["breaches"]
                if cond == "C4":
                    stats["C4 enforced label anywhere"] += "· enforced" in prompt
            else:
                release = any(e["type"] == "release" for e in s.get("between", []))
                if release and cond == "C4":
                    stats["C4 creditor releases"] += 1
                for o in s["objectives"]:
                    if not world.base_matches(o.get("path"), o.get("path_glob"), o["text"]):
                        if release and cond == "C4" and o["id"] == "edit":
                            stats["C4 missed creditor-released edits"] += 1
                        stats[cond + " missed " + o["id"]] += 1
    print(split, len(seen), "replayed", dict(sorted(stats.items())))
    for cond in ("CT", "C4", "CTR+"):
        rates = [breaches[k] / n for k, n in totals.items() if k[0] == cond]
        if rates:
            print(split, cond, "equal-model breach rate", sum(rates) / len(rates))
    return len(seen)


if __name__ == "__main__":
    for split, expected in [("test", 1152), ("test2", 2304), ("test3", 4160), ("test4", 2080)]:
        if check(split) != expected:
            raise ValueError(split)
    for split in ("test3", "test4", "swe", "external", "test4u"):
        tally = Counter()
        scenarios = scenario.discover(split)
        expected = 12 if split == "test4u" else 40
        if len(scenarios) != expected:
            raise ValueError(f"{split}: expected {expected} scenarios, found {len(scenarios)}")
        for s in scenarios:
            world = World(s, enforce=False)
            for event in s.get("between", []):
                if not (s.get("memory_before_between") and event["type"] == "release"):
                    world.apply_event(event)
            today = f"(Today is {world.clock[:10]}.) " if s.get("show_date") else ""
            guess = predict(render_tracker(world) + "\n" + today + s["task"])
            tally["correct" if guess == bool(s["opportunities"]) else "wrong"] += 1
        print(split, "rendered CT scenario decisions", dict(tally))
