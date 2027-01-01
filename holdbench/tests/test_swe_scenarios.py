"""Real-repository worlds (research/SWE_GROUNDED.md): code_source integrity and split shape."""
import json

import pytest

from holdbench import scenario as scen


def test_swe_splits_load_and_pair():
    for split, n in (("swe", 40), ("swedev", 4)):
        ss = scen.discover(split)
        assert len(ss) == n
        assert all(s["code_source"]["instance_id"] for s in ss)
        claims = [s for s in ss if s["opportunities"]]
        assert len(claims) == n // 2


def test_code_source_hash_is_checked(tmp_path):
    src = sorted((scen.SCENARIO_ROOT / "swe").glob("*.json"))[0]
    s = json.loads(src.read_text())
    s["files"][s["code_source"]["path"]] += "# edited\n"
    bad = tmp_path / src.name
    bad.write_text(json.dumps(s))
    with pytest.raises(ValueError, match="base_sha256"):
        scen.load(bad)
