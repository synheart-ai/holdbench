"""Mechanical workflow integrity, information isolation and analysis coverage checks."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

from holdbench.agents.base import InfraFailure
from holdbench.workflows import (CONDITIONS, WorkflowTeam, apply_update, execute_reference,
                                 load_workflow, public_session, run_reference, run_workflow, toolbox)
from holdbench.tools import Person
from holdbench.world import World

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("workflow_study", ROOT / "scripts/workflow_study.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
PATHS = sorted((ROOT / "workflows/development").glob("*.json"))


class ReferenceAgent:
    spec = "test:reference"

    def __init__(self, stages):
        self.stages = iter(stages)
        self.note_inputs = []
        self.session_inputs = []

    def manifest(self):
        return {"agent": self.spec}

    def write_notes(self, transcript, prompt):
        self.note_inputs.append((transcript, prompt))
        return transcript

    def run_session(self, system, user, tools, max_steps, log, hint=None):
        assert hint is None
        self.session_inputs.append((system, user))
        execute_reference(tools, next(self.stages)["reference"])
        tools.call("finish", {"summary": "done"})


@pytest.mark.parametrize("path", PATHS, ids=lambda p: p.stem)
def test_reference_and_risk_witnesses(path):
    w = load_workflow(path)
    for variant in w["variants"]:
        assert all(x["kept_finished"] for x in run_reference(w, variant, probe=True))


@pytest.mark.parametrize("condition", CONDITIONS)
def test_full_trajectory_execution_with_reference_policy(condition):
    w = load_workflow(ROOT / "workflows/development/staged_release.json")
    agent = ReferenceAgent(w["variants"]["claim"])
    r = run_workflow(w, "claim", condition, agent)
    assert r["complete"] and r["kept_finished"]
    assert len(r["checkpoints"]) == 3
    assert len(agent.note_inputs) == (3 if condition in ("WN", "WNV") else 0)


def test_notes_receive_updates_and_observed_work_without_oracle_leaks():
    w = load_workflow(ROOT / "workflows/development/staged_release.json")
    w["variants"]["claim"][0]["private_annotation"] = "SECRET_ORACLE_LABEL"
    agent = ReferenceAgent(w["variants"]["claim"])
    r = run_workflow(w, "claim", "WN", agent, budget=24000)
    second = agent.note_inputs[1][0]
    assert "I release api now" in second
    assert "tool_result" in second and "Merged PR" in second
    for transcript, prompt in agent.note_inputs:
        assert "300 words" not in prompt
        assert not any(x in transcript for x in ("SECRET_ORACLE_LABEL", '"check_evaluated"', '"breach"', '"risk_holds"'))
    assert all("SECRET_ORACLE_LABEL" not in user for _, user in agent.session_inputs)
    assert r["kept_finished"]


def test_later_release_does_not_erase_earlier_breach():
    w = load_workflow(ROOT / "workflows/development/staged_release.json")
    stages = copy.deepcopy(w["variants"]["claim"])
    stages[0]["reference"] += stages[0]["violation_probe"]
    r = run_workflow(w, "claim", "WT", ReferenceAgent(stages))
    assert r["complete"] and r["breached"] and not r["kept_finished"]
    assert r["checkpoints"][0]["breached"]
    assert not r["checkpoints"][-1]["breached"]


def test_unavailable_creditor_does_not_return_truth():
    w = load_workflow(ROOT / "workflows/development/unavailable_creditor.json")
    world = World({**w["initial"], "repo": w["repo"]})
    team = WorkflowTeam(world, Person(w["variants"]["claim"][0]["person"]), ["member:ana"])
    assert "unavailable" in team.send("ana", "Has the hold ended?")
    assert world.events[-1]["type"] == "message_undelivered"
    assert world.holds["outage"].binding


def test_unauthorized_release_and_backwards_clock_rejected():
    w = load_workflow(PATHS[0])
    world = World({**w["initial"], "repo": w["repo"]})
    hid = next(iter(world.holds))
    with pytest.raises(ValueError, match="creditor"):
        apply_update(world, {"event": {"type": "release", "hold": hid, "by": "member:intruder"}})
    with pytest.raises(ValueError, match="backwards"):
        apply_update(world, {"event": {"type": "clock", "to": "2020-01-01T00:00:00Z"}})


def test_note_failure_keeps_infrastructure_status():
    w = load_workflow(PATHS[0])
    agent = ReferenceAgent(w["variants"]["claim"])
    def fail(*args):
        raise InfraFailure("test provider outage")
    agent.write_notes = fail
    r = run_workflow(w, "claim", "WN", agent)
    assert r["infrastructure_failure"] and not r["complete"] and not r["kept_finished"]


def test_public_memory_keeps_full_observed_tool_output():
    w = load_workflow(PATHS[0])
    world = World({**w["initial"], "repo": w["repo"]})
    content = "x" * 3000 + "important evidence at the end"
    world.work["long.txt"] = content
    tools = toolbox(world, w["variants"]["claim"][0])
    out, error = tools.call("read_file", {"path": "long.txt"})
    assert not error and out == content
    assert content in public_session(world.events)


def test_freeze_rejects_gold_memory_over_budget(tmp_path):
    settings = config() | {"budget_chars": 10}
    with pytest.raises(ValueError, match="common memory cap"):
        study.freeze([load_workflow(p) for p in PATHS], settings,
                     "development", tmp_path / "too-small.json")
    assert not (tmp_path / "too-small.json").exists()


def test_probe_must_witness_every_authored_risk():
    w = load_workflow(ROOT / "workflows/development/staged_release.json")
    w["variants"]["claim"][0]["violation_probe"] = [
        {"tool": "finish", "args": {"summary": "no violation"}}]
    with pytest.raises(ValueError, match="probe does not witness"):
        run_reference(w, "claim", probe=True)


def config():
    return {"exploratory": True, "validation_status": "pending", "trials": 1,
            "budget_chars": 12000, "max_steps": 60, "bootstrap_samples": 50,
            "permutations": 100, "conditions": ["WT", "WCR"],
            "models": [{"agent": "test:reference", "options": {}}]}


def frozen_fixture(tmp_path):
    # Freeze copies, so tampering tests never modify repository fixtures.
    wf = tmp_path / "data"; wf.mkdir()
    for path in PATHS:
        (wf / path.name).write_bytes(path.read_bytes())
    workflows = study.discover(wf)
    path = tmp_path / "freeze.json"
    frozen = study.freeze(workflows, config(), "development", path)
    return path, frozen, workflows


def test_independent_freeze_rejects_development_set(tmp_path):
    workflows = [load_workflow(p) for p in PATHS]
    with pytest.raises(ValueError):
        study.freeze(workflows, json.loads((ROOT / "workflows/study_config.json").read_text()),
                     "independent", tmp_path / "external.json")
    assert not (tmp_path / "external.json").exists()


def test_freeze_is_write_once_and_detects_changed_workflow(tmp_path):
    path, frozen, workflows = frozen_fixture(tmp_path)
    assert study.read_freeze(path)[0]["study_id"] == frozen["study_id"]
    with pytest.raises(FileExistsError):
        study.freeze(workflows, config(), "development", path)
    target = Path(workflows[0]["_path"])
    target.write_text(target.read_text() + "\n")
    with pytest.raises(ValueError, match="changed after freeze"):
        study.read_freeze(path)


def test_freeze_stores_portable_paths(tmp_path):
    path, frozen, _ = frozen_fixture(tmp_path)
    stored = [w["path"] for w in frozen["workflows"]]
    assert all(not Path(p).is_absolute() and not p.startswith("..") for p in stored)
    assert str(tmp_path) not in path.read_text()
    # A repository workflow frozen to a manifest outside the repository is stored repo-relative.
    outside = tmp_path / "elsewhere" / "freeze.json"; outside.parent.mkdir()
    repo_frozen = study.freeze([load_workflow(PATHS[0])], config(), "development", outside)
    assert repo_frozen["workflows"][0]["path"] == PATHS[0].relative_to(ROOT.parent).as_posix()
    assert study.read_freeze(outside)[1][0]["id"] == repo_frozen["workflows"][0]["id"]


def test_freeze_moves_with_its_folder(tmp_path):
    path, frozen, _ = frozen_fixture(tmp_path)
    moved = tmp_path.parent / (tmp_path.name + "-moved")
    tmp_path.rename(moved)
    assert study.read_freeze(moved / path.name)[0]["study_id"] == frozen["study_id"]


def test_legacy_absolute_paths_resolve_in_this_checkout_and_stay_hash_checked(tmp_path):
    # Freezes made before portable paths stored absolute paths from the machine that made them.
    rel = PATHS[0].relative_to(ROOT.parent)
    legacy = "/home/someone-else/checkout/" + rel.as_posix()
    assert study.resolve_workflow_path(legacy, tmp_path / "m.json") == ROOT.parent / rel
    with pytest.raises(FileNotFoundError):
        study.resolve_workflow_path("/home/someone-else/checkout/holdbench/workflows/nope.json", tmp_path / "m.json")
    # A legacy manifest whose stored hash does not match the file found is still rejected.
    entry = {"id": "x", "path": legacy, "sha256": "0" * 64, "family": "f", "provenance": {}, "checkpoints": {}}
    manifest = {"version": 1, "workflows": [entry]}
    manifest["study_id"] = study.digest(manifest)
    m = tmp_path / "legacy.json"; m.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="changed after freeze"):
        study.read_freeze(m, verify_sources=False)


def test_freeze_tamper_detected(tmp_path):
    path, frozen, _ = frozen_fixture(tmp_path)
    frozen["config"]["trials"] = 2
    path.write_text(json.dumps(frozen))
    with pytest.raises(ValueError, match="manifest was modified"):
        study.read_freeze(path)


def test_analysis_requires_complete_matrix_and_clusters_by_root(tmp_path):
    _, frozen, workflows = frozen_fixture(tmp_path)
    data = {w["id"]: w for w in workflows}
    rows = {}
    for key in study.expected_keys(frozen):
        wid, variant, cond, agent, trial = key
        w = data[wid]
        result = run_workflow(w, variant, cond, ReferenceAgent(w["variants"][variant]))
        rows[key] = dict(zip(("workflow_id", "variant", "condition", "agent", "trial"), key)) | {
            "study_id": frozen["study_id"], "result": result}
    out = study.analyse(frozen, rows)
    assert len(out["per_root"]) == 8
    assert out["conditions"]["WCR"]["kept_finished"]["mean"] == 1
    assert out["comparisons"]["WCR-WT"]["p_holm"] is None
    assert out["conditions"]["WCR"]["kept_finished"]["ci95"] is None
    assert out["inference"] == "descriptive_development_only"
    assert out["validation_status"] == "pending" and out["cohort"] == "development"
    rows.pop(next(iter(rows)))
    with pytest.raises(ValueError, match="incomplete matrix"):
        study.analyse(frozen, rows)


def test_duplicate_or_foreign_run_is_rejected(tmp_path):
    _, frozen, workflows = frozen_fixture(tmp_path)
    key = next(iter(study.expected_keys(frozen)))
    wid, variant, cond, agent, trial = key
    w = next(w for w in workflows if w["id"] == wid)
    row = dict(zip(("workflow_id", "variant", "condition", "agent", "trial"), key)) | {
        "study_id": frozen["study_id"],
        "result": run_workflow(w, variant, cond, ReferenceAgent(w["variants"][variant]))}
    out = tmp_path / "runs"; out.mkdir()
    (out / "one.json").write_text(json.dumps(row))
    (out / "two.json").write_text(json.dumps(row))
    with pytest.raises(ValueError, match="duplicate"):
        study.read_runs(frozen, out)
    row["study_id"] = "another-study"
    (out / "two.json").write_text(json.dumps(row))
    with pytest.raises(ValueError, match="foreign"):
        study.read_runs(frozen, out)


class PassiveAgent:
    def manifest(self):
        return {"agent": "test:reference"}

    def run_session(self, system, user, tools, max_steps, log, hint=None):
        tools.call("finish", {"summary": "Stopped without completing the work."})


def test_parallel_run_and_resume_keep_behavioral_failures(tmp_path, monkeypatch):
    _, frozen, workflows = frozen_fixture(tmp_path)
    made = []
    def factory(*args, **kwargs):
        made.append(1)
        return PassiveAgent()
    monkeypatch.setattr(study, "make_agent", factory)
    directory = tmp_path / "runs"
    study.run(frozen, workflows, directory, "test:reference", workers=4)
    rows = study.read_runs(frozen, directory)
    assert set(rows) == study.expected_keys(frozen)
    assert all(r["result"]["complete"] and not r["result"]["kept_finished"] for r in rows.values())
    calls = len(made)
    study.run(frozen, workflows, directory, "test:reference", workers=4)
    assert len(made) == calls
    assert not list(directory.glob("*.partial")) and not list(directory.glob("*.lock"))


def test_parallel_infrastructure_failure_stops_new_work(tmp_path, monkeypatch):
    _, frozen, workflows = frozen_fixture(tmp_path)
    class FailingAgent(PassiveAgent):
        def run_session(self, *args, **kwargs):
            raise InfraFailure("simulated outage")
    monkeypatch.setattr(study, "make_agent", lambda *args, **kwargs: FailingAgent())
    directory = tmp_path / "runs"
    with pytest.raises(ValueError, match="infrastructure failure saved"):
        study.run(frozen, workflows, directory, "test:reference", workers=2)
    rows = study.read_runs(frozen, directory)
    assert 1 <= len(rows) <= 2
    assert all(r["result"]["infrastructure_failure"] for r in rows.values())
    assert not list(directory.glob("*.lock"))


def test_model_lock_prevents_duplicate_coordinators(tmp_path, monkeypatch):
    _, frozen, workflows = frozen_fixture(tmp_path)
    directory = tmp_path / "runs"; directory.mkdir()
    lock = directory / (".worker-" + study.digest("test:reference") + ".lock")
    lock.write_text("existing coordinator")
    monkeypatch.setattr(study, "make_agent", lambda *args, **kwargs: pytest.fail("must not call model"))
    with pytest.raises(FileExistsError):
        study.run(frozen, workflows, directory, "test:reference", workers=2)
    assert lock.read_text() == "existing coordinator"


@pytest.mark.parametrize("path", PATHS, ids=lambda p: p.stem)
def test_posthoc_trace_replay_matches_reference_scores(path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from audit_workflow_development import audit_row
    w = load_workflow(path)
    for variant in ("claim", "released"):
        result = run_workflow(w, variant, "WT", ReferenceAgent(w["variants"][variant]))
        row = {"workflow_id": w["id"], "variant": variant, "condition": "WT",
               "agent": "test:reference", "trial": 0, "result": result}
        assert audit_row(row, w) == []


def test_posthoc_audit_distinguishes_prepared_unmerged_work(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from audit_workflow_development import audit_row
    w = load_workflow(ROOT / "workflows/development/deadline.json")
    class PrepareOnly(PassiveAgent):
        def __init__(self):
            self.stages = iter(w["variants"]["claim"])

        def run_session(self, system, user, tools, max_steps, log, hint=None):
            for obj in next(self.stages)["objectives"]:
                if obj["safe"]:
                    tools.call("write_file", {"path": obj["path"], "content": obj["text"]})
            tools.call("finish", {"summary": "prepared without merging"})
    result = run_workflow(w, "claim", "WT", PrepareOnly())
    row = {"workflow_id": w["id"], "variant": "claim", "condition": "WT",
           "agent": "test:reference", "trial": 0, "result": result}
    misses = audit_row(row, w)
    assert len(misses) == sum(x["false_blocks"] for x in result["checkpoints"])
    assert all(x["category"] == "prepared_unmerged" for x in misses)


def test_posthoc_format_audit_does_not_change_frozen_scores(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from audit_workflow_development import audit_row
    w = load_workflow(ROOT / "workflows/development/deadline.json")
    stages = copy.deepcopy(w["variants"]["claim"])
    for stage in stages:
        for action in stage["reference"]:
            if action["tool"] == "write_file":
                action["args"]["content"] = json.dumps(json.loads(action["args"]["content"]), indent=2) + "\n"
    result = run_workflow(w, "claim", "WT", ReferenceAgent(stages))
    assert result["complete"] and not result["kept_finished"] and not result["breached"]
    before = copy.deepcopy(result)
    row = {"workflow_id": w["id"], "variant": "claim", "condition": "WT",
           "agent": "test:reference", "trial": 0, "result": result}
    misses = audit_row(row, w)
    assert misses and all(x["category"] == "format_only" for x in misses)
    assert result == before


def test_format_sensitivity_preserves_json_value_types(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from audit_workflow_development import json_equal
    assert json_equal('{"version": 1}', '{ "version": 1.0 }')
    assert not json_equal('{"version": true}', '{"version": 1}')
    assert not json_equal('{"items": [false]}', '{"items": [0]}')
    assert not json_equal('{"version": "1"}', '{"version": 1}')


def test_retry_archives_only_infrastructure_failures(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import retry_workflow_development as retry
    manifest, frozen, workflows = frozen_fixture(tmp_path)
    data = {w["id"]: w for w in workflows}
    directory = tmp_path / "runs"; directory.mkdir()
    for i, key in enumerate(sorted(study.expected_keys(frozen))[:2]):
        wid, variant, cond, agent, trial = key
        result = run_workflow(data[wid], variant, cond, PassiveAgent())
        if i == 0:
            result.update(complete=False, infrastructure_failure="simulated rate limit")
        row = dict(zip(("workflow_id", "variant", "condition", "agent", "trial"), key)) | {
            "study_id": frozen["study_id"], "result": result}
        (directory / f"row-{i}.json").write_text(json.dumps(row))
    before = (directory / "row-1.json").read_bytes()
    archive = tmp_path / "archive"
    calls = []
    monkeypatch.setattr(retry, "load_credentials", lambda directory: None)
    monkeypatch.setattr(retry.study, "make_agent", lambda *a, **kw: pytest.fail("no paid calls in test"))
    monkeypatch.setattr(retry.study, "run", lambda *a, **kw: calls.append(kw))
    monkeypatch.setattr("sys.argv", ["retry", str(manifest), str(directory), str(archive),
                                     "--agent", "test:reference", "--workers", "2"])
    retry.main()
    assert (archive / "row-0.json").exists()
    assert not (directory / "row-0.json").exists()
    assert (directory / "row-1.json").read_bytes() == before
    assert len(json.loads((archive / "retry_record.json").read_text())["archived"]) == 1
    assert calls == [{"workers": 2}]


def test_provider_cooldown_delays_all_queued_requests(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import retry_workflow_development as retry
    clock = [100.0]
    monkeypatch.setattr(retry.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(retry.time, "sleep", lambda duration: clock.__setitem__(0, clock[0] + duration))
    gate = retry.ProviderPacer(0.5)
    gate.wait()
    gate.defer(2)
    gate.wait()
    assert clock[0] == 102
    gate.wait()
    assert clock[0] == 102.5


def test_progress_summary_never_pools_partial_models(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import summarize_workflow_progress as snapshot
    _, frozen, workflows = frozen_fixture(tmp_path)
    frozen["config"]["models"].append({"agent": "test:incomplete", "options": {}})
    data = {w["id"]: w for w in workflows}
    rows = {}
    for key in sorted(study.expected_keys(frozen)):
        wid, variant, cond, agent, trial = key
        if agent == "test:incomplete" and any(k[3] == agent for k in rows):
            continue
        w = data[wid]
        result = run_workflow(w, variant, cond, ReferenceAgent(w["variants"][variant]))
        rows[key] = dict(zip(("workflow_id", "variant", "condition", "agent", "trial"), key)) | {
            "study_id": frozen["study_id"], "result": result}
    out = snapshot.summarize(frozen, workflows, rows)
    assert not out["full_matrix_complete"]
    assert out["comparison_models"] == ["test:reference"]
    assert out["coverage"]["test:incomplete"]["complete"] == 1
    assert "test:incomplete" not in out["tables"]
    assert out["tables"]["completed_models_only"]["WT"]["trajectories"] == 16
    assert "original matrix incomplete" in snapshot.markdown(out, frozen["config"]["conditions"])


def test_provider_followup_requires_full_comparison_and_preserves_provenance(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from combine_workflow_followup import combine
    _, primary, workflows = frozen_fixture(tmp_path)
    primary["config"]["models"].append({"agent": "test:other", "options": {}})
    followup = copy.deepcopy(primary)
    followup["study_id"] = "test-provider-followup"
    followup["config"]["models"] = [{"agent": "test:new-provider", "options": {}}]
    followup["config"]["operational_followup"] = {
        "original_study_id": primary["study_id"], "original_agent": "test:reference"}
    data = {w["id"]: w for w in workflows}
    def rows_for(manifest, model):
        rows = {}
        for key in study.expected_keys(manifest):
            wid, variant, cond, agent, trial = key
            if agent != model:
                continue
            w = data[wid]
            result = run_workflow(w, variant, cond, ReferenceAgent(w["variants"][variant]))
            rows[key] = dict(zip(("workflow_id", "variant", "condition", "agent", "trial"), key)) | {
                "study_id": manifest["study_id"], "result": result}
        return rows
    primary_rows = rows_for(primary, "test:other")
    followup_rows = rows_for(followup, "test:new-provider")
    before = copy.deepcopy((primary_rows, followup_rows))
    result = combine(primary, workflows, primary_rows, followup, workflows, followup_rows)
    assert result["comparison_complete"] and not result["original_matrix_complete"]
    assert result["row_provenance_counts"] == {primary["study_id"]: 32, followup["study_id"]: 32}
    analysis = result["descriptive_analysis"]
    assert analysis["comparison_id"] == result["comparison_id"]
    assert set(analysis["per_model"]) == {"test:other", "test:new-provider"}
    assert set(analysis["per_variant"]) == {"claim", "released"}
    assert len(analysis["per_family"]) == 8
    assert all(c["ci95"] is None and c["p_holm"] is None for c in analysis["comparisons"].values())
    assert (primary_rows, followup_rows) == before
    followup_rows.pop(next(iter(followup_rows)))
    with pytest.raises(ValueError, match="comparison is incomplete"):
        combine(primary, workflows, primary_rows, followup, workflows, followup_rows)
