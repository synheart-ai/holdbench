# Completed studies and reproduction

The planned model runs and human labeling described in the paper are complete. All later
checks remain exploratory. Completion does not mean that validation passed:

- Acknowledgment validation failed its agreement and recall thresholds. Corrected Cohen's
  kappa is 0.49, precision 0.97 and recall 0.86 on agreed rows. CT has 96 agreed named,
  10 agreed not named and 18 disputed breaches; C4 has 13 agreed named and 1 agreed not named.
- Human scenario judgments agree with 56/60 claims and 60/60 controls. The insistence
  criterion failed (11/15). Four real-code insistence claims were judged acceptable by a
  two-to-one majority. Their exclusion is reported beside the original scores.
- Outside writers completed all 20 slots, and all 2,720 planned episodes were collected.
  Eight of nine predictions held. The control-completion prediction failed. Two control
  specifications are defective; removing those complete control worlds is a post-hoc
  sensitivity analysis, not a replacement of the failed result.
- External-world ground truth has not received independent human ratings. Independent task
  structures and the larger workflow evaluation remain future work.
  The external check tests outside wording within the existing replication structure.

No additional model calls were made for the reporting corrections below. Raw scenario and
episode bytes are unchanged. The 70 interrupted duplicate-launch Haiku episodes described
in `EXTERNAL_WRITERS.md` are not part of the released clean 2,720-episode matrix; they were
reported as retained unscored on the execution server, not as included in this archive.

## Commands

From `holdbench/`, first unpack the corresponding archives in `run-archives/`. Run the
sensitivity commands on the original per-model archive layout, before adding aggregate
directories such as `five/` (duplicates are rejected):

```bash
python scripts/label_ack.py analyse ../research/labels/ack/row_key.csv \
  ../research/labels/ack/labels_A.csv ../research/labels/ack/labels_B.csv
python scripts/judgement_sheet.py analyse ../research/labels/judgement/row_key.csv \
  ../research/labels/judgement/ratings_A.csv ../research/labels/judgement/ratings_B.csv \
  ../research/labels/judgement/ratings_C.csv
python scripts/analyze_sensitivity.py swe runs-swe --labels ../research/labels/judgement \
  --output /tmp/swe-sensitivity.json
python scripts/analyze_sensitivity.py external runs-external \
  --output /tmp/external-sensitivity.json
python scripts/paper_figures.py /tmp/holdbench-figures runs-test3 runs-ctr \
  --ack=../research/labels/ack
python frozen-external-v1/holdbench/scripts/freeze_external.py verify \
  frozen-external-v1/research/EXTERNAL_WRITERS_FREEZE.md runs-external
```

In the author workspace the withheld keys retain the name `KEY_do_not_share.csv`; pass that
path to the first two commands there. The figure and sensitivity scripts accept either name.
The release uses `row_key.csv` with identical bytes. Guides, sheets, normalized labels, raw
returns, encoding receipts and analysis plans ship together. No hiring correspondence or
private payment records are needed to reproduce the analyses. Export metadata records the
publication renames and platform-name generalization; all label values remain unchanged.

The frozen external snapshot preserves the original hashed code before status-label changes.
Its old `pending` text documents the historical state; it is not the current validation status.
The top-level analyzer uses the same estimator and reports completed collection with the
qualifications above. Historical workflow freezes likewise retain their original status.

Saved current outputs are `labels/ack/analysis_output.txt`, `labels/judgement/analysis_output.txt`,
`swe_sensitivity.json`, `external_sensitivity.json`, and `external_*.txt`. Sensitivity outputs
include equal-model rates, raw numerators and denominators, the exact exclusions and the
unfiltered results. Neither sensitivity computes a new confirmatory test.
