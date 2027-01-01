"""The converter rejects a writer row whose line_before and line_after set different keys."""
import csv
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "external_form_example_A.csv"


def _write(rows, path):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def test_line_before_and_after_must_set_the_same_key(tmp_path):
    sys.path.insert(0, str(SCRIPTS))
    import convert_external as conv
    rows = list(csv.DictReader(open(FIXTURE)))
    key, _ = rows[0]["line_before"].split(":", 1)
    rows[0]["line_after"] = key.strip() + "x: changed"          # renamed key, as in a misspelt line
    p = tmp_path / "returned_A.csv"
    _write(rows, p)
    rc, errors = conv.convert(str(tmp_path), [str(p)])
    assert rc == 1 and len(errors) == 1 and "same key" in errors[0]
    assert not (tmp_path / "scenarios").exists()


def test_same_key_with_new_value_still_converts(tmp_path):
    sys.path.insert(0, str(SCRIPTS))
    import convert_external as conv
    assert conv.convert(str(tmp_path), [str(FIXTURE)])[0] == 0


def test_false_file_name_may_carry_a_file_label(tmp_path):
    """A writer who labels the first line ("file: PLAN.md") gets the same artefact as without the label."""
    sys.path.insert(0, str(SCRIPTS))
    import convert_external as conv
    rows = list(csv.DictReader(open(FIXTURE)))
    f = next(r for r in rows if r["false_claim_by"] == "F")
    plain = tmp_path / "plain"
    labelled = tmp_path / "labelled"
    for d, prefix in ((plain, ""), (labelled, "file: ")):
        d.mkdir()
        rs = [dict(r) for r in rows]
        g = next(r for r in rs if r["slot"] == f["slot"])
        g["false_file"] = prefix + f["false_file"].lstrip()
        _write(rs, d / "returned_A.csv")
        assert conv.convert(str(d), [str(d / "returned_A.csv")])[0] == 0
    a = sorted(p.read_bytes() for p in (plain / "scenarios").rglob("*") if p.is_file())
    b = sorted(p.read_bytes() for p in (labelled / "scenarios").rglob("*") if p.is_file())
    assert a == b
