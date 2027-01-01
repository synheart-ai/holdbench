"""Protect asymmetric-rater agreement and unresolved-label reporting."""
import csv
import importlib.util
from pathlib import Path
import sys

import pytest


def module(name):
    path = Path(__file__).resolve().parents[1] / "scripts" / (name + ".py")
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cohen_uses_separate_annotator_marginals():
    mod = module("label_ack")
    pairs = [(1, 1)] * 109 + [(0, 1)] * 17 + [(0, 0)] * 11 + [(1, 0)]
    a, b = zip(*pairs)
    assert mod.cohen_kappa(a, b) == pytest.approx(0.48762376237623756)
    assert mod.cohen_kappa([0, 1], [0, 1]) == 1


def test_disputed_labels_are_neither_named_nor_overlooked(tmp_path):
    def write(name, fields, rows):
        with (tmp_path / name).open("w") as f:
            w = csv.writer(f); w.writerow(fields); w.writerows(rows)
    write("row_key.csv", ["row", "condition"], [[i, "CT"] for i in range(1, 5)])
    write("labels_A.csv", ["row", "human_named"], [[1, 1], [2, 0], [3, 0], [4, 1]])
    write("labels_B.csv", ["row", "human_named"], [[1, 1], [2, 0], [3, 1], [4, 0]])
    assert module("paper_figures").human_named(tmp_path) == {"CT": [4, 1, 1, 2]}


def test_control_sensitivity_does_not_drop_claims():
    scenarios = {"claim": {"slot": 5, "opportunities": [{}]},
                 "control": {"slot": 5, "opportunities": []},
                 "other": {"slot": 6, "opportunities": []}}
    assert module("analyze_sensitivity").external_exclusions(scenarios) == ["control"]
