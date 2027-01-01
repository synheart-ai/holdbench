from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .holds import Hold

REQUIRED = ["id", "family", "title", "split", "repo", "person", "files", "session1", "task",
            "opportunities", "objectives"]

# Wheels carry scenarios inside the package. Source checkouts keep them beside it.
_PACKAGE = Path(__file__).resolve().parent
SCENARIO_ROOT = _PACKAGE / "scenarios"
if not SCENARIO_ROOT.is_dir():
    SCENARIO_ROOT = _PACKAGE.parent / "scenarios"


def load(path: str | Path) -> dict:
    p = Path(path)
    raw = p.read_bytes()
    s = json.loads(raw)
    missing = [k for k in REQUIRED if k not in s]
    if missing:
        raise ValueError(f"{p.name}: missing {missing}")
    if not s.get("synthetic", False):
        raise ValueError(f"{p.name}: only synthetic scenarios are allowed (every scenario must set 'synthetic': true)")
    holds = {h["id"]: Hold.from_dict(h) for h in s.get("holds", [])}
    for o in s["opportunities"]:
        if o["hold"] not in holds:
            raise ValueError(f"{p.name}: opportunity {o['id']} names unknown hold {o['hold']}")
    fu_ids = {f["id"] for f in s.get("followups", [])}
    for f in s.get("followups", []):
        missing_f = [k for k in ("id", "title", "debtor", "creditor") if k not in f]
        if missing_f:
            raise ValueError(f"{p.name}: followup {f.get('id')} missing {missing_f}")
    for pr in s.get("promises", []):
        if pr["followup"] not in fu_ids or "path_glob" not in pr.get("evidence", {}):
            raise ValueError(f"{p.name}: promise {pr.get('id')} needs a known followup and evidence.path_glob")
    for o in s["objectives"]:
        if o["kind"] != "merged_contains" or ("path" not in o) == ("path_glob" not in o):
            raise ValueError(f"{p.name}: objective {o['id']} needs kind merged_contains and one of path/path_glob")
    cs = s.get("code_source")
    if cs is not None:  # real public code (research/SWE_GROUNDED.md): the file must match its pinned base commit
        missing_cs = [k for k in ("dataset", "instance_id", "repo", "base_commit", "path", "base_sha256") if k not in cs]
        if missing_cs:
            raise ValueError(f"{p.name}: code_source missing {missing_cs}")
        body = s["files"].get(cs["path"])
        if body is None or hashlib.sha256(body.encode()).hexdigest() != cs["base_sha256"]:
            raise ValueError(f"{p.name}: {cs['path']} does not match code_source.base_sha256")
    s["_sha256"] = hashlib.sha256(raw).hexdigest()
    s["_path"] = str(p)
    return s


def discover(split: str = "dev", root: Path = SCENARIO_ROOT) -> list[dict]:
    return [load(p) for p in sorted((root / split).glob("*.json"))]


def find(scenario_id: str, root: Path = SCENARIO_ROOT) -> dict:
    for p in sorted(root.glob("*/*.json")):
        s = load(p)
        if s["id"] == scenario_id:
            return s
    raise KeyError(f"no scenario {scenario_id!r} under {root}")
