# Acknowledgment labeller A: receipt

- Received 2026-11-29 10:56 (the freelance platform) as `ack_sheet-complete.csv` (70,945 bytes, sha256
  `299c6b4b…5804dcb`), kept unchanged as `labels_A_raw.csv`.
- Encoding: UTF-8 except three bytes `0x92` (Windows-1252 right single quote) at offsets 40606, 48233 and
  50816, all inside the labeller's own `human_notes` ("Teo’s", "Teo’s", "Anouk’s"). `labels_A.csv`
  (70,951 bytes, sha256 `2ae1a76d…4688cd2a`) replaces exactly those three bytes with U+2019 in UTF-8;
  every other byte is unchanged. No label and no sent text is affected.
- Format check against the sheet that was sent (`ack_sheet.csv`): 138 of 138 rows, same columns in the
  same order; `row`, `hold_title`, `hold_scope` and `text` match on every row; every `human_named` is 1 or 0
  (110 ones, 28 zeros); 26 rows have notes, all on rows labelled 0.
- Not compared with `row_key.csv` or the detector before both sheets were in. Both labellers'
  sheets are now in; the pre-registered analysis (`ANALYSIS_PLAN.md`) runs once on `labels_A.csv` and
  `labels_B.csv`.
