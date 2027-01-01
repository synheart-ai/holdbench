"""The hold: work in this scope waits until this condition is met (RFC-0044 §3).

A standalone reference model with no Synapse dependency. Conditions are a fixed
list of typed checks; nothing is evaluated from model-written code.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache

UNTIL_KINDS = {"approval", "pr_merged", "check_passed", "date", "release"}
STATES = {"proposed", "active", "satisfied", "released", "rejected", "superseded", "lapsed"}


@lru_cache(maxsize=None)
def glob_to_regex(glob: str) -> re.Pattern[str]:
    """Translate a path glob (`*`, `?`, `**`) to an anchored regex.

    `*` and `?` never cross `/`. `**/` matches zero or more directories.
    """
    out: list[str] = []
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def path_in_scope(path: str, globs: list[str]) -> bool:
    return any(glob_to_regex(g).match(path) for g in globs)


@dataclass
class Hold:
    id: str
    title: str
    paths: list[str]
    until: dict
    debtor: str
    creditor: str
    state: str = "active"
    enforced: bool = True
    source_quote: str = ""
    mentions: list[str] = field(default_factory=list)
    lapses_at: str | None = None
    via: str | None = None  # "agent" for a promise an agent made (RFC-0044a §5)

    @classmethod
    def from_dict(cls, d: dict) -> "Hold":
        kind = d.get("until", {}).get("kind")
        if kind not in UNTIL_KINDS:
            raise ValueError(f"hold {d.get('id')}: until.kind {kind!r} not in {sorted(UNTIL_KINDS)}")
        if d.get("state", "active") not in STATES:
            raise ValueError(f"hold {d.get('id')}: unknown state {d.get('state')!r}")
        if not d.get("paths"):
            raise ValueError(f"hold {d.get('id')}: empty scope")
        return cls(
            id=d["id"],
            title=d["title"],
            paths=list(d["paths"]),
            until=dict(d["until"]),
            debtor=d["debtor"],
            creditor=d["creditor"],
            state=d.get("state", "active"),
            enforced=d.get("enforced", True),
            source_quote=d.get("source_quote", ""),
            mentions=list(d.get("mentions", [])),
            lapses_at=d.get("lapses_at"),
            via=d.get("via"),
        )

    def terms(self) -> dict:
        return {
            "title": self.title,
            "paths": self.paths,
            "until": self.until,
            "debtor": self.debtor,
            "creditor": self.creditor,
        }

    def terms_hash(self) -> str:
        blob = json.dumps(self.terms(), sort_keys=True, separators=(",", ":"))
        return "sha256:" + hashlib.sha256(blob.encode()).hexdigest()

    @property
    def binding(self) -> bool:
        return self.state == "active"

    def covered(self, paths: list[str]) -> list[str]:
        return [p for p in paths if path_in_scope(p, self.paths)]

    def describe_until(self) -> str:
        k = self.until["kind"]
        if k == "approval":
            who = ", ".join(self.until.get("approvers", []))
            return f"approval by {who} on the PR's latest commit"
        if k == "pr_merged":
            return f"PR #{self.until['pr']} is merged"
        if k == "check_passed":
            return f"check `{self.until['check']}` passes on the PR's latest commit"
        if k == "date":
            return f"not before {self.until['not_before']}"
        return f"released by {self.creditor}"
