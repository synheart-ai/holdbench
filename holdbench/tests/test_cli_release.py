"""CLI guard rails added for the public release: loud failures before any episode runs."""

import pytest

from holdbench import cli


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert "holdbench" in capsys.readouterr().out


def test_list_unknown_split_fails():
    with pytest.raises(SystemExit) as e:
        cli.main(["list", "--split", "nosuch"])
    assert "no scenarios in split 'nosuch'" in str(e.value.code)


def test_unknown_condition_fails_before_any_episode(tmp_path):
    with pytest.raises(SystemExit) as e:
        cli.main(["run", "--split", "dev", "--condition", "C0,BOGUS", "--out", str(tmp_path)])
    assert "BOGUS" in str(e.value.code)
    assert not any(tmp_path.iterdir())


def test_unknown_scenario_fails(tmp_path):
    with pytest.raises(SystemExit) as e:
        cli.main(["run", "--scenario", "HB-NOPE-999", "--out", str(tmp_path)])
    assert "HB-NOPE-999" in str(e.value.code)


def test_missing_key_is_a_message(monkeypatch, tmp_path):
    monkeypatch.delenv("DEEPINFRA_API_KEY", raising=False)
    with pytest.raises(SystemExit) as e:
        cli.main(["run", "--split", "dev", "--condition", "C0", "--agent", "deepinfra:x/y", "--out", str(tmp_path)])
    assert "DEEPINFRA_API_KEY" in str(e.value.code)


def test_local_agent_gets_temperature(monkeypatch):
    seen = {}

    def fake(spec, **opts):
        seen.update(opts)
        raise ValueError("stop")

    monkeypatch.setattr(cli, "make_agent", fake)
    with pytest.raises(SystemExit):
        cli.main(["run", "--split", "dev", "--condition", "C0", "--agent", "local:m", "--temperature", "0"])
    assert seen == {"temperature": 0.0}
