"""`holdbench run --resume`: finished episodes are skipped, interrupted ones run again."""

import json
import shutil

from holdbench.cli import main

RUN = ["run", "--agent", "scripted:naive", "--split", "test4", "--condition", "CT,C4"]


def _finished(out):
    return sorted(d.name for d in out.iterdir() if d.is_dir() and not d.name.startswith(("_", ".")))


def _keys(out):
    keys = []
    for name in _finished(out):
        m = json.loads((out / name / "manifest.json").read_text())
        keys.append((m["scenario_id"], m["condition"], m["seed"]))
    return sorted(keys)


def test_resume_skips_finished_and_reruns_missing(tmp_path, capsys):
    out = tmp_path / "runs"
    main(RUN + ["--out", str(out)])
    first = _keys(out)
    assert len(first) == 80 and not [d for d in out.iterdir() if d.name.startswith(".")]

    main(RUN + ["--out", str(out), "--resume"])
    assert _keys(out) == first
    assert "skipped 80" in capsys.readouterr().err

    gone = _finished(out)[:3]
    for name in gone:
        shutil.rmtree(out / name)
    main(RUN + ["--out", str(out), "--resume"])
    assert _keys(out) == first                        # the three deleted episodes ran again
    assert "skipped 77" in capsys.readouterr().err


def test_resume_adds_only_new_trials(tmp_path):
    out = tmp_path / "runs"
    main(RUN + ["--out", str(out)])
    main(RUN + ["--out", str(out), "--seeds", "2", "--resume"])
    keys = _keys(out)
    assert len(keys) == 160 and len(set(keys)) == 160


def test_without_resume_nothing_is_skipped(tmp_path):
    out = tmp_path / "runs"
    main(RUN + ["--out", str(out)])
    main(RUN + ["--out", str(out)])
    assert len(_finished(out)) == 160                  # the default behaviour is unchanged


def test_interrupted_and_failed_episodes_are_moved_aside(tmp_path):
    out = tmp_path / "runs"
    main(RUN + ["--out", str(out)])
    names = _finished(out)

    # an interrupted write of this agent, and one of another agent still running
    (out / f".{names[0].rsplit('.', 1)[0]}.zzzzzz.partial").mkdir()
    other = out / ".HB-T4-001.CT.anthropic-claude-haiku-5-5.s0.abcdef.partial"
    other.mkdir()
    # a finished episode that hit an infrastructure failure
    failed = out / names[1]
    m = json.loads((failed / "manifest.json").read_text())
    m["infrastructure_failure"] = "timeout"
    (failed / "manifest.json").write_text(json.dumps(m))

    main(RUN + ["--out", str(out), "--resume"])
    assert (out / "_superseded" / names[1]).exists()
    assert len(list((out / "_incomplete").iterdir())) == 1
    assert other.exists()                              # another agent's work is left alone
    assert len(_finished(out)) == 80                   # the failed episode ran again
