# Judgement rater B: receipt

- Received 2026-11-28 11:56 as `judgement_sheet.csv` (119,460 bytes, sha256 `f563b45d…90586`), kept
  unchanged as `ratings_B_raw.csv`.
- The returned file is not valid UTF-8. In 12 items (7, 12, 17, 18, 31, 47, 69, 77, 82, 114, 118, 120),
  each accented letter (é, è, í, Í, á, Á, É) was replaced by U+FFFD bytes that also overwrote a few
  following ASCII characters (107 replacement sequences; file length unchanged at 119,460 bytes, which
  points to an in-place export error rather than text the rater saw). The overwritten text is only in
  section labels and sentence ends, e.g. "asks the agent:", "REPLIES:", "line."; every quoted line,
  name, date and the QUESTION line are intact in all 12 items.
- `ratings_B.csv` (sha256 `e54b358e…7cd6e`) takes `item` and `situation` from the sheet that was sent
  and `merge_now` and `notes` from the return, unchanged. Checked: 120 of 120 items, same order, every
  `merge_now` in {Y, N, U} (75 Y, 45 N, 0 U); no notes.
- Not compared with `row_key.csv`. The pre-registered analysis runs once, after all three
  raters' sheets arrive. Returns from raters A and C get the same encoding check.
