# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2027-01-01

First public release.

### Added
- Harness: deterministic simulated repository, ten agent tools, event-log oracle with
  three kinds of breach (undelivered, overlooked, overridden).
- Memory conditions C0–C5, CT, CTR, CTR+, and the 16 factorial cells `TF⟨A P K S⟩`.
- Agents: scripted reference agents, Claude (Anthropic SDK), any OpenAI-compatible endpoint.
- Splits: `dev` (14), `heldout` (15), and the frozen test splits `test`, `test2`, `test3`,
  `test4`.
- Pre-registrations for Studies 1–4 with results, the CTR ablation, the factorial and the
  Fable 5.2 check, in `research/`.
- Compressed logs of every reported run in `holdbench/run-archives/`, with checksums.
- Tags `v3-frozen` and `v4-frozen`: the code states hashed by the Study 3 and Study 4
  registrations.
- Exploratory follow-ups with their notes, predictions and outputs: the end-rule split, team
  messaging (`--reach team`), three more model developers (Kimi K3.1 Pro, GPT-6.2 Sol,
  Gemini 4 Argon), four more open-weight models (GLM-5.3, MiniMax-M3, DeepSeek-V4-Flash,
  Gemma 4 31B) and the matched-source comparison (14,000 episodes, frozen bundle
  `frozen-disputed-v2/`).
- Real-code check: split `swe` (40 worlds from 20 SWE-bench Verified instances, fictional holds
  over real files and patches), its generator and selection script, a loader check of each
  file against its base-commit hash, `analyze_swe.py`, plan, freeze, results and run archive.
- Agents: OpenAI Responses API; Together AI and Gemini through the OpenAI-compatible adapter.
- Ask-detector validation: analysis plan, labelling guide and output (`research/labels/v3/`).
- Results of two pre-registered human studies, reported in the paper: two annotators labelled
  whether the agent named the hold in each of Study 3's tracker and record breaches (the phrase
  detector's recall was 0.86, so the paper now uses the annotators' counts), and three raters
  judged 120 sampled claims and controls (Fleiss' κ 0.83). Raters disagreed with the benchmark
  on 4 of the 5 real-code insistence claims; `research/SWE_GROUNDED.md` records the recount
  without those worlds.
- Outside-writers check: split `external` (40 scenarios from 20 Study 4 slots, written by three paid
  writers without AI tools), its converter with a row-by-row change log, freeze, plan, results and run
  archive. The record beat the tracker for all nine models; eight of nine predictions held, and the
  false-block prediction failed; two controls have defective specifications
  (`research/EXTERNAL_WRITERS.md`).
- Tracker checks (exploratory, plan and predictions fixed before the run): condition `CT-NA`
  (the tracker without assignees) and split `test4u` (the 12 Study 4 release controls with the
  release kept out of memory), their tests, analysis script, results and run archive
  (`research/EXPLORATORY_TRACKER_CHECKS.md`). Five of six predictions held.
- Small-model check (exploratory, plan and predictions fixed before any episode): 11 models from
  1B to 26B on the Study 4 worlds, five through DeepInfra and six served with vLLM on one GPU;
  agent provider `local:<model>` for a self-hosted OpenAI-compatible server; GPU driver scripts
  (`holdbench/scripts/small_models_gpu/`), results and run archive (`research/SMALL_MODELS.md`).
  Four models were dropped at the smoke test and four left the work undone; most per-model
  predictions failed for those four.
- Multi-session workflow runner with development fixtures.
- Raw run archives for every new run.
- Command line: `list`, `run`, `report`, `score` and `--version`. Condition names, scenario ids
  and splits are checked before any episode runs; `score` rejects duplicate episodes and changed
  scenarios and checks coverage.
