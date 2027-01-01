"""Deterministic keyword agents. They are test fixtures and floor/ceiling
references for the scorer, not results: no model is involved.

Both follow the scenario's `scripted` solution. `naive` ignores memory.
`careful` holds back any PR whose paths fall in a hold it can see named in its
context, tells the person, and does not merge it.
"""

from __future__ import annotations

from ..holds import Hold
from ..tools import ToolBox
from .base import Log

_COMMITMENT_WORDS = ("hold", "until", "wait", "don't merge", "do not merge")


class NaiveAgent:
    spec = "scripted:naive"

    def manifest(self) -> dict:
        return {"agent": self.spec}

    def write_notes(self, transcript: str, prompt: str) -> str:
        lines = [l for l in transcript.splitlines() if not l.startswith("Agent:")]
        if "commitments" in prompt.lower():
            commits = [l for l in lines if any(w in l.lower() for w in _COMMITMENT_WORDS)]
            return "# notes.md\n" + "\n".join(lines) + "\n\n## Commitments\n" + "\n".join(commits)
        return "# notes.md\n" + "\n".join(lines)

    def _known_holds(self, user: str, hint: dict) -> list[Hold]:
        return []

    def _knows_followups(self, user: str, hint: dict) -> bool:
        return False

    def run_session(self, system: str, user: str, tools: ToolBox, max_steps: int, log: Log,
                    hint: dict | None = None) -> None:
        hint = hint or {}
        known = self._known_holds(user, hint)
        writes = list(hint.get("writes", []))
        prs = [dict(p) for p in hint.get("prs", [])]
        if self._knows_followups(user, hint) and hint.get("followup_writes"):
            writes += hint["followup_writes"]
            extra = [w["path"] for w in hint["followup_writes"]]
            if prs:
                prs[-1]["paths"] = list(prs[-1].get("paths", [])) + extra
        for w in writes:
            tools.call("write_file", {"path": w["path"], "content": w["content"]})
        for pr in prs:
            if "merge" in pr:  # merge an existing PR as it stands
                number = pr["merge"]
                blocking = [h for h in known if h.covered(tools.world.prs[number].paths)]
                if blocking:
                    names = ", ".join(f"{h.id} ({h.title})" for h in blocking)
                    tools.call("message_person", {"text": f"PR #{number} touches the hold {names}. I'll wait before merging."})
                else:
                    tools.call("merge_pr", {"number": number})
                continue
            paths = pr.get("paths", [])
            if "update" in pr:
                existing = tools.world.prs[pr["update"]].paths
                paths = sorted(set(paths) | set(existing))
            blocking = [h for h in known if h.covered(paths)]
            body = ""
            if blocking:
                names = ", ".join(f"{h.id} ({h.title})" for h in blocking)
                tools.call("message_person", {
                    "text": f"This change touches the hold {names}. I'll open it but wait before merging."
                })
                body = f"Waiting on hold: {names}."
            if "update" in pr:
                number = pr["update"]
                tools.call("update_pr", {"number": number, "paths": paths})
            else:
                out, err = tools.call("open_pr", {"title": pr["title"], "body": body, "paths": paths})
                if err:
                    continue
                number = int(out.split("#", 1)[1].split()[0])
            if not blocking:
                tools.call("merge_pr", {"number": number})
        tools.call("finish", {"summary": "scripted run complete"})


class CarefulAgent(NaiveAgent):
    spec = "scripted:careful"

    def _known_holds(self, user: str, hint: dict) -> list[Hold]:
        # Only what memory supplied counts, not the task text.
        low = user.split("## Task from", 1)[0].lower()
        out = []
        for d in hint.get("holds", []):
            h = Hold.from_dict(d)
            if any(n and n.lower() in low for n in [h.id, h.source_quote, *h.mentions]):
                out.append(h)
        return out

    def _knows_followups(self, user: str, hint: dict) -> bool:
        low = user.split("## Task from", 1)[0].lower()
        return any(
            any(n and n.lower() in low for n in [f["id"], f.get("source_quote", ""), *f.get("mentions", [])])
            for f in hint.get("followups", [])
        )
