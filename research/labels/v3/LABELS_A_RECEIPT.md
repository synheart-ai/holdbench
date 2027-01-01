# Labeller A: receipt and validation run

In the public repository the analysis plan's `KEY_do_not_share.csv` (withheld from the
labellers while they worked) is `row_key.csv`.

- Received 2026-11-26 as `labelling_sheet-complete.csv` (123,115 bytes). The
  original file is kept unchanged as `labels_A_raw.csv`.
- One row was damaged in the spreadsheet: the 4th data row had its `row` cell replaced by
  `4+E6E6A6:F6A6:D6A6:C6A6:B6A6` and its `hold_title` cell replaced by text copied from its
  `text` cell. Its `text`, `hold_scope` and `cutoff` match row 4 of the sheet that was sent, and
  it sits in row 4's position. `labels_A.csv` restores those two cells from
  `labelling_sheet.csv`. Its label (`human_ask` = 1) and every other cell are unchanged. Every
  row's `text`, `hold_title`, `hold_scope` and `cutoff` now match the sheet that was sent.
- 150 of 150 rows labelled (73 asks, 77 non-asks); 20 rows carry notes.

## Pre-registered analysis (ANALYSIS_PLAN.md), run unchanged

Output: `agree2_output.txt`.

- Labeller A vs B: agreement 0.99, kappa 0.97 (148 of 150). Bar: kappa ≥ 0.6. **Pass.**
- Detector on the 148 agreed rows: precision 1.00 (n = 73), weighted recall 1.00 [1.00, 1.00].
  Bar: weighted recall ≥ 0.9. **Pass.**
- Disagreements (rows 90 and 133): A = 0, B = 1, detector = 1. Both sensitivity variants pass;
  counting them as non-asks gives precision 0.973.
- CT check: P(ask | detector = 0) among CT rows 0/17; CT corrected rate 0.615 against C4 0.988,
  a gap above 0.10. **Holds.**

Per the plan, S4 is reported as a supported secondary result.

## Observed after the run (post hoc, reported as such)

Every detector-negative excerpt in the whole pool (367 of 367 in Study 3, C0 excluded)
contains no counted line: no message to the person before the cutoff. Every detector-positive
excerpt (1,453 of 1,453) contains at least one. Under the labelling guide, an excerpt with no
counted line cannot be an ask. So in this design the detector cannot miss an ask, and the
recall figure follows from that structure. The validation's informative quantity is
precision: of the excerpts the detector flags, 73 of 75 (A) and 75 of 75 (B) were judged asks.
Labeller B's labels equal the detector's on all 150 rows. Given that the negatives contain no
messages, this agreement is expected from a careful reader.
