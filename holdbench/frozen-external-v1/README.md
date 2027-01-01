# Frozen outside-writers analysis

Exact files hashed at the pre-run freeze (2026-12-01), preserved before reporting corrections.
The original analyzer still carries the then-current pending-validation label. Current reporting
and completed validation results live in the top-level scripts and research directories.
No scenarios, model outcomes, or registered analysis are changed by those reporting updates.

From `holdbench/`, verify the original source and scenario hashes, optionally checking run manifests:

```bash
python frozen-external-v1/holdbench/scripts/freeze_external.py verify \
  frozen-external-v1/research/EXTERNAL_WRITERS_FREEZE.md runs-external
```

This is an integrity snapshot of the files enumerated in the freeze, not a separate installable
harness. Use the released harness and analysis scripts to replay and report the archived runs.
