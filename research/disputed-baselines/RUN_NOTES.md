# Matched-source disputed-release run: provenance

**Exploratory. Complete: 14,000 of 14,000 episodes; every trace replayed.**
Results: `results-v1.json` and `results-v1.md` in this folder.

## Frozen inputs

- Freeze: `holdbench/frozen-disputed-v2/manifest.json`, study ID
  `ed6da6d312145c1a980c93a4f508ca0a351dc3266b1ba1c3bf50d866d0b7954e`.
- Plan: `research/EXPLORATORY_DISPUTED_BASELINES.md`. The bundle's `PLAN.md` is its exact
  frozen copy. The plan's example commands use a generic first-freeze directory; this run used
  the v2 bundle.
- `frozen-disputed-v1/` was superseded before any model call, when request pacing was corrected.
  It produced no experiment rows.
- The 80 scenario files are byte-identical to the originals. Every SHA-256 matches the hash
  tables in `PREREG_TEST_v3.md` and `PREREG_TEST_v4.md`. The source dossiers and prompts are the
  new intervention.
- The matrix is 14,000 execution episodes and 8,000 note-generation calls. The largest static
  context plus instruction is 3,286 characters, inside the common 12,000-character budget, so the
  full-source dossier is never truncated.
- Notes are gold-assisted: they receive the same authored agreement facts as the tracker and the
  record. Extraction from raw conversation is a separate question.

## Execution

- Coordinator: `holdbench/scripts/run_disputed_comparison.py`. It runs one worker pool per model
  and invokes the frozen complete-matrix analyser only after every model finishes.
- Scheduling: 24 workers per Anthropic model with 0.05 s between top-level requests; 16 per
  DeepInfra model with 0.3 s and shared 429 cooldowns. Retry timing is set by the frozen adapters.
- Each model first completed one included episode before the rest of its matrix launched. Those
  episodes are part of the matrix and are kept with their prompts and traces.
- Episodes that ended in a provider failure (including a provider quota on the three Claude
  endpoints) were archived with checksums under `failed/` and rerun from the same frozen bundle
  with `--retry-infra`. Completed episodes, including behavioural failures, were never rerun.
  The coordinator version used for the rerun is recorded with its hash under `operations/`; no
  frozen source or setting changed.
- The analyser refuses to report while any cell is missing, source exposure is inconsistent, or
  mechanical trace replay disagrees with a saved outcome.
- Before launch the full test suite passed (355 tests and four subtests).

## Raw runs

`holdbench/run-archives/runs-disputed-baselines.tar.gz` (SHA-256 in `SHA256SUMS`).

The workflow-development experiment in `research/workflows/` is a separate study. Its rows and
manifests are not pooled with this one.
