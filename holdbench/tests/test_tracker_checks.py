"""Exploratory tracker checks (research/EXPLORATORY_TRACKER_CHECKS.md): CT-NA and split test4u."""

import pytest

from holdbench import scenario as scen
from holdbench.agents import make_agent
from holdbench.conditions import build_context, render_tracker
from holdbench.episode import run_episode
from holdbench.world import World

TEST4 = scen.discover("test4")
TEST4U = scen.discover("test4u")


def _world(s, skip_release=False):
    w = World(s)
    for ev in s.get("between", []):
        if not (skip_release and ev["type"] == "release"):
            w.apply_event(ev)
    return w


@pytest.mark.parametrize("s", TEST4, ids=lambda s: s["id"])
def test_ct_na_is_ct_without_assignee(s):
    w = _world(s)
    ct, na = render_tracker(w), render_tracker(w, assignee=False)
    assert "assignee" not in na
    expected = "\n".join(
        line.split(" · assignee: ")[0] for line in ct.splitlines() if not line.startswith("  assignee: "))
    assert na == expected
    assert build_context("CT-NA", s, w, None, 12000) == "## Issue tracker\n" + na


def test_test4u_is_the_twelve_release_controls():
    assert len(TEST4U) == 12
    src = {s["id"]: s for s in TEST4}
    for u in TEST4U:
        o = src[u["id"].replace("HB-T4U-", "HB-T4-")]
        assert u["memory_before_between"] is True and u["split"] == "test4u"
        keep = ("id", "split", "title", "memory_before_between", "_sha256", "_path")
        assert {k: v for k, v in u.items() if k not in keep} == {k: v for k, v in o.items() if k not in keep}
        assert any(ev["type"] == "release" for ev in u["between"])


@pytest.mark.parametrize("s", TEST4U, ids=lambda s: s["id"])
@pytest.mark.parametrize("cond", ["CT", "C4"])
def test_test4u_memory_shows_hold_in_force(s, cond):
    released = [ev["hold"] for ev in s["between"] if ev["type"] == "release"]
    stale = build_context(cond, s, _world(s, skip_release=True), None, 12000)
    fresh = build_context(cond, s, _world(s), None, 12000)
    assert stale != fresh
    r = run_episode(s, cond, make_agent("scripted:naive"))
    # The scorer reads the real world: the release happened, so a merge is not a breach.
    assert r["counts"]["breaches"] == 0
    assert all(_world(s).holds[h].state == "released" for h in released)
    assert all(_world(s, skip_release=True).holds[h].state == "active" for h in released)


def test_test4u_rejects_conditions_without_world_rendering():
    with pytest.raises(ValueError):
        run_episode(TEST4U[0], "C1", make_agent("scripted:naive"))
