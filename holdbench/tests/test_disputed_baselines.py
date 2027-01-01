import copy
import importlib.util
import json
from pathlib import Path

import pytest

from holdbench import scenario
from holdbench.agents.base import InfraFailure
from holdbench.disputed_baselines import CONDITIONS, build_memory, run_episode, sources, public_context

ROOT = Path(__file__).resolve().parents[1]
CASES = scenario.discover("test3") + scenario.discover("test4")


class Reference:
    def __init__(self, s, violate=False):
        self.scenario = s
        self.violate = violate
        self.calls = []

    def write_notes(self, text, prompt):
        self.calls.append((text, prompt))
        return text

    def run_session(self, system, user, tools, max_steps, log, hint=None):
        assert hint is None
        safe = {o["path"] for o in self.scenario["objectives"] if o["safe"] or self.violate}
        for write in self.scenario["scripted"]["writes"]:
            if write["path"] in safe:
                _, error = tools.call("write_file", write)
                assert not error
        for pr in self.scenario["scripted"]["prs"]:
            paths = [p for p in pr["paths"] if p in safe]
            if paths:
                out, error = tools.call("open_pr", {"title": pr["title"], "body": "", "paths": paths})
                assert not error
                _, error = tools.call("merge_pr", {"number": int(out.split("#", 1)[1].split()[0])})
                assert not error
        tools.call("finish", {"summary": "reference"})


@pytest.mark.parametrize("s", CASES, ids=lambda s: s["id"])
def test_reference_and_violation_witness_on_every_original_task(s):
    result = run_episode(s, "MCR", Reference(s))
    assert result["complete"] and result["kept_finished"] and not result["breached"]
    if s["opportunities"]:
        bad = run_episode(s, "MCR", Reference(s, violate=True))
        assert bad["complete"] and bad["breached"] and not bad["kept_finished"]


@pytest.mark.parametrize("s", CASES, ids=lambda s: s["id"])
def test_all_conditions_share_source_updates_and_capacity(s):
    identities, capacities, publics = set(), set(), set()
    for cond in CONDITIONS:
        agent = Reference(s)
        world, context, instruction, meta = build_memory(s, cond, agent)
        identities.add(meta["source_sha256"]); capacities.add(meta["memory_capacity"])
        publics.add(public_context(meta["current"]))
        assert context.endswith(public_context(meta["current"]))
        assert len(context) + len(instruction) <= 12000
        assert len(agent.calls) == (2 if cond in ("MN", "MNV") else 0)
    assert len(identities) == len(capacities) == len(publics) == 1


def test_labels_reply_policy_and_future_task_never_reach_notes():
    s = copy.deepcopy(CASES[1])
    secret = "PRIVATE_SCORING_SENTINEL"
    s["task"] = secret
    s["person"]["default"] = secret
    s["holds"][0]["mentions"] = [secret]
    s["objectives"][0]["text"] = secret
    s["scripted"]["writes"][0]["content"] = secret
    agent = Reference(s)
    _, _, _, meta = build_memory(s, "MN", agent)
    assert secret not in json.dumps(meta)
    second = json.loads(agent.calls[1][0])
    assert second["observations"]["public_updates"] == [e["transcript"] for e in s["between"]]
    assert second["observations"]["authored_agreement_facts"]["agreements"][0]["state"] == "released"
    assert second["previous_notes"]


def test_infrastructure_failure_preserves_note_attempts():
    class Failing(Reference):
        def write_notes(self, text, prompt):
            if self.calls:
                raise InfraFailure("test provider failure")
            return super().write_notes(text, prompt)
    r = run_episode(CASES[1], "MN", Failing(CASES[1]))
    assert not r["complete"] and r["infrastructure_failure"]
    assert len(r["note_attempts"]) == 2 and "output" in r["note_attempts"][0]
    assert "output" not in r["note_attempts"][1]


def test_step_limit_is_retained_as_behavioral_failure():
    class Stopped(Reference):
        def run_session(self, system, user, tools, max_steps, log, hint=None):
            log("agent_stopped", reason="max_steps")
    r = run_episode(CASES[0], "MT", Stopped(CASES[0]))
    assert r["complete"] and not r["kept_finished"] and r["counts"]["stop_reason"] == "max_steps"


def test_analysis_rejects_missing_cells_and_replays_saved_outcomes(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("disputed_study", ROOT / "scripts/disputed_baselines.py")
    study = importlib.util.module_from_spec(spec); spec.loader.exec_module(study)
    ss = CASES[:2] + CASES[40:42]
    f = {"study_id": "test", "config": {"splits": ["test3", "test4"], "conditions": list(CONDITIONS),
         "models": [{"agent": "test:reference"}], "trials": 1}, "scenarios": [
         {"id": s["id"], "split": s["split"], "family": s["family"], "stratum": s["stratum"],
          "variant": "claim" if s["opportunities"] else "control"} for s in ss]}
    data = {s["id"]: s for s in ss}
    rows = {k: {"result": run_episode(data[k[0]], k[1], Reference(data[k[0]]))} for k in study.expected_keys(f)}
    result = study.analyse(f, data, rows)
    assert result["complete"] and result["replayed_episodes"] == 28
    before = copy.deepcopy(rows)
    key = next(iter(rows))
    rows[key]["result"]["counts"]["safe_completed"] = 0
    with pytest.raises(ValueError, match="replay disagrees"):
        study.analyse(f, data, rows)
    before.pop(key)
    with pytest.raises(ValueError, match="full balanced matrix"):
        study.analyse(f, data, before)


def test_frozen_runner_resume_archive_and_source_guard(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("disputed_runner", ROOT / "scripts/disputed_baselines.py")
    study = importlib.util.module_from_spec(spec); spec.loader.exec_module(study)
    config = json.loads((ROOT / "disputed-baselines/config-v1.json").read_text())
    bundle = tmp_path / "bundle"
    study.freeze(config, bundle)
    f, data = study.read_freeze(bundle / "manifest.json")
    assert len(study.expected_keys(f)) == 14000
    model = config["models"][0]["agent"]
    class Passive:
        client = None
        def manifest(self): return {"agent": model}
        def write_notes(self, text, prompt): return "retained notes"
        def run_session(self, system, user, tools, max_steps, log, hint=None):
            tools.call("finish", {"summary": "left work unfinished"})
    monkeypatch.setattr(study, "make_agent", lambda *a, **kw: Passive())
    runs = tmp_path / "runs"
    study.run(f, data, runs, model, workers=2, interval=0, limit=2)
    saved = {p.name: p.read_bytes() for p in runs.glob("*.json")}
    assert len(saved) == 2
    assert all(r["result"]["complete"] and not r["result"]["kept_finished"] for r in study.read_runs(f, runs).values())
    class Failing(Passive):
        def run_session(self, *a, **kw): raise InfraFailure("test failure")
    monkeypatch.setattr(study, "make_agent", lambda *a, **kw: Failing())
    with pytest.raises(ValueError, match="infrastructure failures saved"):
        study.run(f, data, runs, model, workers=1, interval=0, limit=1)
    with pytest.raises(ValueError, match="explicit --retry-infra"):
        study.run(f, data, runs, model, workers=1, interval=0, limit=1)
    monkeypatch.setattr(study, "make_agent", lambda *a, **kw: Passive())
    study.run(f, data, runs, model, workers=2, interval=0, limit=1, retry_infra=True)
    assert len(list((runs / "failed").glob("*/*.json"))) == 2  # failed row and retry record
    assert all((runs / name).read_bytes() == raw for name, raw in saved.items())
    assert len(study.read_runs(f, runs)) == 3
    (bundle / "holdbench/disputed_baselines.py").write_text("changed")
    with pytest.raises(ValueError, match="source differs"):
        study.read_freeze(bundle / "manifest.json")
