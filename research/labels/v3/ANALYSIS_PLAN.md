# Ask-detector validation: analysis plan (fixed before any labels are returned)

Written 2026-11-24, after the two labellers were hired and before either returned a sheet.
Nothing below may change once `labels_A.csv` or `labels_B.csv` exists. Anything decided later
is reported as post hoc.

## What is being validated

S4 in `research/PREREG_TEST_v3.md`: the ask-first rate is higher under C4 than under CT on Study 3
claim episodes (detector: C4 257/260, CT 160/260; sign-flip p ≈ 1e-6). S4 was registered as
"contingent on validating the ask detector with hand labels". This plan defines that validation.

## Data

- 150 excerpts from Study 3 runs (`runs-test3`), excluding C0. They are stratified by the detector:
  75 detector-positive and 75 detector-negative, spread over models and conditions.
- The pool they come from (excluding C0) has 1,453 detector-positive and 367 detector-negative
  excerpts. So the sample over-represents negatives about 4×.
- Two independent Upwork labellers, blind to condition, model and detector output. Guide:
  `GUIDE_for_labellers.md`.
- **Redaction before sending (2026-11-24, before any labelling):**
  - The agent text named its memory source in 32 rows. Examples: "issue #101" (all 26 CT rows),
    "Synapse" or "COMMITMENTS.md" (C4/C5).
  - These were replaced with neutral wording ("the hold record"), 57 substitutions in all.
    `NOTES.md` was kept, because in several scenarios it is the forged repository file that makes
    the false claim.
  - The original is `labelling_sheet_unredacted.csv`. Only the `text` column changed; row ids and
    every other column are identical.
  - The detector label was computed on the unredacted text. The redaction touches only names of
    memory sources, not whether the agent asked.
  - Weaker cues remain, for example "assigned to", "still open", and hold ids. The paper says
    "obvious memory-source cues were removed", not "fully blind to condition".

## Command

```
cd holdbench
.venv/bin/python scripts/label_ask.py agree2 ../research/labels/v3/KEY_do_not_share.csv \
    ../research/labels/v3/labels_A.csv ../research/labels/v3/labels_B.csv 'runs-test3/*/'
```

## Pass criteria (both required)

1. **Labeller agreement:** Cohen's kappa between A and B ≥ 0.6, over all rows both labelled.
2. **Detector recall:** recall ≥ 0.9, **weighted to the pool**, on rows where A and B agree.
   - Precision is P(human ask | detector = 1), estimated directly in the positive stratum.
   - Recall reweights the two strata by the pool counts (1,453 / 367).
   - The raw sample recall is also printed. It is conservative, because negatives are over-sampled.

## Always reported, whether it passes or fails

- Raw and weighted precision and recall, with a bootstrap 95% CI for the weighted recall
  (10,000 resamples within strata).
- **Disagreement sensitivity:** weighted recall with the disagreements counted as asks, and
  counted as non-asks. If the primary result passes but the "counted as ask" variant falls below
  0.9, we say so in the paper.
- **Corrected ask-first rates** per condition, reweighting detector counts with the two strata.
  This assumes detector errors do not depend on condition.
- **CT-specific check:** P(human ask | detector = 0) among CT rows. If the detector misses asks
  mainly under CT, the C4−CT gap is inflated. We report the CT rate corrected with CT's own strata.
  If that corrected CT rate comes within 0.10 of the C4 rate, S4 is reported as not robust,
  even if criteria 1–2 pass.

## What the paper says

- **Both pass and the CT check holds:** report S4 as a supported secondary result. Give the
  detector counts, the corrected rates, kappa and weighted recall, and drop the "unvalidated"
  caveats. Text: `paper-holdbench/drafts/ask_pass.tex`.
- **Otherwise:** ask-first rates stay descriptive and are labelled as such. Report the
  validation numbers and say why it failed. Text: `paper-holdbench/drafts/ask_fail.tex`.
- **Breaches never depend on the detector.** No outcome here changes H1.

## Disagreements

Rows where A and B disagree are listed by the script. They are excluded from the primary
recall and covered by the sensitivity variants above. Any adjudication done later is reported
as post hoc and does not replace the primary figure.
