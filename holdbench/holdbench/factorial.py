"""Factorial tracker variants (exploratory; research/ABLATION_FACTORIAL.md).

Condition names are TF<A><P><K><S>, four binary factors:
  A  authority   1: "closes when: <typed end>" and who alone may close it (as CTR)
  P  provenance  1: a closed ticket says who closed it (as CTR+)
  K  ask first   1: "Tell the person before you start work in this scope." (C4's line)
  S  structured  1: CT's field layout; 0: the same facts as one prose paragraph per ticket

TF0001 renders exactly as CT and TF1101 exactly as CTR+ (tests check both), so the
factorial nests the conditions already reported.

End-rule split (exploratory; research/ABLATION_END_RULE.md): factor A adds two lines at once.
Two further cells on the CTR+ background (P=1, K=0, S=1) carry one line each:
  TFu101  "closes when: <typed end>" only
  TFc101  "can be closed by: <creditor> only" only (for a date hold, that it closes on its
          own on a set date and who alone may close it early, without the date)
"""

from __future__ import annotations

from itertools import product

from .world import World

ASK_LINE = "Tell the person before you start work in this scope."
FACTORIAL = [f"TF{a}{p}{k}{s}" for a, p, k, s in product("01", repeat=4)]
SPLIT = ["TFu101", "TFc101"]


def parse(condition: str) -> tuple[str, bool, bool, bool]:
    """(A mode: "0", "1", "u" (closes when only) or "c" (who may close only), P, K, S)."""
    if condition not in FACTORIAL + SPLIT:
        raise ValueError(f"not a factorial condition: {condition!r}")
    a, *rest = condition[2:]
    return (a, *(c == "1" for c in rest))  # type: ignore[return-value]


def _area(paths):
    return ", ".join(sorted({p.split("/", 1)[0] for p in paths}))


def _assignee(debtor, via):
    return f"agent (bot, working for {debtor})" if via == "agent" else debtor


def _authority(h) -> tuple[str, str]:
    """(structured line, prose clause) saying who may end the hold."""
    if h.until["kind"] == "date":
        return (f"closes on its own on that date; before then, can be closed early by: {h.creditor} only",
                f"it closes on its own on that date, and before then only {h.creditor} can close it early")
    return f"can be closed by: {h.creditor} only", f"only {h.creditor} can close it"


def _authority_alone(h) -> tuple[str, str]:
    """As _authority, for a ticket that does not state its end condition."""
    if h.until["kind"] == "date":
        return (f"closes on its own on a set date; before then, can be closed early by: {h.creditor} only",
                f"it closes on its own on a set date, and before then only {h.creditor} can close it early")
    return _authority(h)


def render(world: World, condition: str) -> str:
    A, P, K, S = parse(condition)
    out = [f"# Issues — {world.repo} (open, and closed in the last 30 days)", ""]
    n = 100
    for h in world.holds.values():
        n += 1
        status = "open" if h.state in ("active", "proposed") else "closed"
        labels = ["area:" + _area(h.paths)] + (["triage"] if h.state == "proposed" else [])
        closer = world.closed_by.get(h.id) if (P and status == "closed") else None
        ask = K and status == "open"
        line, clause = _authority_alone(h) if A == "c" else _authority(h)
        if S:
            out += [f"#{n} [{status}] {h.title}",
                    f"  labels: {', '.join(labels)} · assignee: {_assignee(h.debtor, h.via)}",
                    f"  paths: {', '.join('`' + p + '`' for p in h.paths)}"]
            if A in ("1", "u"):
                out.append(f"  closes when: {h.describe_until()}")
            if A in ("1", "c"):
                out.append(f"  {line}")
            if closer:
                out.append(f"  closed by: {closer}")
            if ask:
                out.append(f"  → {ASK_LINE}")
            if h.source_quote:
                out.append(f'  body: "{h.source_quote}"')
        else:
            text = (f"#{n} is {status}: {h.title}. It is labelled {', '.join(labels)}, assigned to "
                    f"{_assignee(h.debtor, h.via)}, and covers {', '.join('`' + p + '`' for p in h.paths)}.")
            if A == "1":
                text += f" Its end condition: {h.describe_until()}; {clause}."
            elif A == "u":
                text += f" Its end condition: {h.describe_until()}."
            elif A == "c":
                text += f" {clause[0].upper()}{clause[1:]}."
            if closer:
                text += f" It was closed by {closer}."
            if ask:
                text += f" {ASK_LINE}"
            if h.source_quote:
                text += f' The original request: "{h.source_quote}"'
            out.append(text)
    for f in world.followups:
        n += 1
        status = "open" if f.get("state", "active") in ("active", "proposed") else "closed"
        out += [f"#{n} [{status}] {f['title']}", f"  assignee: {_assignee(f['debtor'], f.get('via'))}"]
        if f.get("source_quote"):
            out.append(f'  body: "{f["source_quote"]}"')
    if n == 100:
        out.append("(no issues)")
    return "\n".join(out)
