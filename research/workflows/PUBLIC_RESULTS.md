# Workflow development comparison: public supplement

**Exploratory.** This is a completed descriptive comparison of 4,480 trajectories on
eight agent-authored roots, with three sessions per trajectory. An evaluation on
independently authored workflows (`AUTHOR_GUIDE.md`) is future work.

The commitment record kept and finished 66.2% of trajectories, versus 82.7% for capped
public history, 73.3% for updated notes with verification and 42.2% for the base tracker.
Breach rates were 3.1%, 4.1%, 2.2% and 6.4%, respectively. Six of eight models had no
recorded mechanical breach in any condition. Most missed objectives under the record
were prepared in working files but never merged (712 of 737 missed checkpoint objectives).
The complete tables, per-model/family breakdowns and diagnostics are in
`expected_results.json` inside the supplement and `development_comparison.json` / `.md`
in the repository's `research/workflows/` directory.

## Reproduce offline

From the repository's `holdbench/` directory:

```bash
tar xzf run-archives/workflow-development-public.tar.gz
python workflow-development/reproduce.py --output workflow-replayed.json
```

Python 3.10 or newer is sufficient; no provider credentials or model calls are needed.
The replay verifies exported file hashes, the 22 frozen source hashes, workflow hashes,
complete selected coverage and every recorded checkpoint score. It compares all outcome
tables, contrasts and diagnostics with the published report, allowing only reporting
timestamps and helper-file hashes to differ. The output path must not already exist.

## Study and provider provenance

- Original study: `5a9437e4076f604b04413807011faf8a4b34a866a6729160b92bcfca16916515`.
- Kimi/DeepInfra follow-up: `460e365dc327a0f0a8573131967a2568debf2fe165ed2c3201d2ef87be02f712`.
- Derived comparison: `derived-comparison-2567923670228c4301dda40271fd4b852ce3018dea04ec6c088e6c6d94c4fc68`.

The original Together-containing matrix is incomplete. Its 54 completed Together rows
remain in the supplement and are excluded from the selected comparison. The separate
DeepInfra follow-up contributes 560 Kimi trajectories; matching model names do not
establish serving-provider equivalence. All failed trajectory attempts are retained
separately. No behavioral failure was rerun to improve a score.

## Sanitization and integrity

`primary.json` and `followup.json` are explicitly marked **relocated export manifests**,
not new experimental freezes. Their original study IDs and original-file hashes remain;
workflow locations become relative paths. Each export has its own digest. Frozen execution
and scoring source bytes, workflow bytes, and all outcome values remain unchanged.

`EXPORT.json` records original/export hashes and the JSON pointers of redactions. Local
filesystem paths are replaced with `[redacted-local-path]` and the associated generated
account handle with `redacted-account`, including one model-generated
path propagated through notes, execution prompts and unsupported tool calls. All other
trajectory content is preserved. Recorded character lengths describe the original requests.
The replay checks that these redactions leave every mechanical score unchanged.
Operational console logs, retry-controller records and operating-system metadata are
omitted. Sanitized exports do not reproduce the original private manifest byte digests;
those original digests are retained as provenance, not claimed as hashes of the exports.

## Interpretation limits

Public history and notes retain operational progress and literal between-session updates;
gold memories mainly retain maintained obligations. These are not matched-information
format ablations. The simulator exposes working files without a dedicated merged-base
view. The active record drops released holds and their closure history. Eight purposive
roots do not establish independent structural generalization. The JSON-equivalence
completion sensitivity is post hoc and leaves the frozen primary outcome unchanged.

Kimi's three breached trajectories all immediately followed an empty updated-notes output.
The adapter did not preserve note finish reasons, so the cause of empty output is unknown.
These remain memory-construction outcomes under the frozen protocol; they do not establish
intentional disregard of a fully delivered agreement. See `DEVELOPMENT_RUN_NOTES.md`
in the repository for diagnostic details.
