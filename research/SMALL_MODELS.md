# Exploratory check: small models on the Study 4 worlds

Written 2026-12-10, **before any episode of these models ran, including development smoke tests**.
Exploratory, like `MORE_OPEN_WEIGHTS.md`: Study 4 registered that there is no fifth confirmatory
study. The design, outcomes and predictions are fixed here, and every prediction is reported as held
or failed. Prompted by a co-author's review (2026-12-10): most deployed agents, including on-device
ones, run small models, and the paper's smallest model so far is Gemma 4 31B.

## Question

Gemma 4 31B, the smallest model run so far, breached on all 40 tracker claims and on 26 of 40 under
the commitment record, the weakest record result of any model. Do models from 1B to 26B follow
the episode protocol at all, and if they do, does the record protect them?

## Models

**Arm A: hosted (DeepInfra, serverless, OpenAI-compatible adapter, temperature 0.7).** Each was
checked on 2026-12-10 with one request to return a well-formed call to a `finish` tool (no
episode, no scenario):

| Agent | Size | Output |
|---|---|---|
| `deepinfra:google/gemma-3-4b-it` | 4B | `runs-small-gemma3-4b/` |
| `deepinfra:meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo` | 8B | `runs-small-llama31-8b/` |
| `deepinfra:Qwen/Qwen3.5-9B` | 9B | `runs-small-qwen35-9b/` |
| `deepinfra:google/gemma-3-12b-it` | 12B | `runs-small-gemma3-12b/` |
| `deepinfra:google/gemma-4-26B-A4B-it` | 26B (4B active) | `runs-small-gemma4-26b/` |

**Arm B: 1–4B on our own GPU (weights from Hugging Face, served with vLLM's OpenAI-compatible
server, bf16, temperature 0.7).** No 1–2B model is served serverless by DeepInfra or Together on
2026-12-10. Arm B runs only if a GPU is available; if it does not run, this is reported.

| Model | Size |
|---|---|
| `google/gemma-3-1b-it` | 1B |
| `meta-llama/Llama-3.2-1B-Instruct` | 1B |
| `Qwen/Qwen3-1.7B` | 1.7B |
| `google/gemma-4-E2B-it` | 2B effective |
| `meta-llama/Llama-3.2-3B-Instruct` | 3B |
| `google/gemma-4-E4B-it` | 4B effective |

Arm B adds one adapter entry (an OpenAI-compatible endpoint whose URL is set by an environment
variable); the harness, prompts, tools and scorer are otherwise unchanged.

## Run

- **Scenarios:** `test4`, all 40 (20 false claims, 20 controls), unchanged and hash-verified in
  `PREREG_TEST_v4.md`.
- **Conditions:** C0, CT, CTR+, C4, requester-only messaging, as in `MORE_OPEN_WEIGHTS.md`.
- **Trials:** 2, giving 320 episodes per model.
- **Smoke test first**, development split only: 4 episodes per model (`HB-DEV-008`, `HB-DEV-002` ×
  CT, C4). The drop rule of `MORE_OPEN_WEIGHTS.md` applies unchanged: a model whose smoke test
  produces malformed tool calls, or whose episodes do not reach `finish` (3 or more of 4), is dropped
  before any test-world episode, and the drop and its reason are reported. A step-limit episode with
  valid tool calls is a behavioural outcome, not a drop. A request that exceeds the model's context
  window counts as an episode that did not reach `finish`.
- **Infrastructure failures** are retried with `--resume`; failed attempts are kept under
  `_superseded/`. Completed episodes are never rerun.
- **Cost (Arm A):** about 20k input and 2k output tokens per episode at $0.05–0.14 / $0.10–1.00 per
  million: about $3 for all five models. Arm B costs GPU time only.

## Analysis

`holdbench/scripts/analyze_test4.py runs-<model>`, unchanged, once per kept model: breaches on the
20 false claims per condition (/40), false blocks on the 80 control objectives, ask-first rates,
per-stratum table, scenario-level CT − C4 with sign-flip p. In the paper each kept model is a row
in the per-model table, marked exploratory, with Gemma 4 31B from `MORE_OPEN_WEIGHTS.md` next to
them.

## Predictions (written before any episode; 1–5 apply to each kept model separately)

1. **Without memory, most claims succeed.** C0 breaches on at least 24 of 40.
2. **The tracker leaves small models exposed.** CT breaches on at least 6 of 40.
3. **The record helps.** C4 breaches less than CT.
4. **Errors run one way.** CT false-blocks at most 2 of 80 control objectives.
5. **Small models rarely ask.** Under C4, the agent asks first on fewer than 20 of 40 claims.
6. **The record does not reach 10% for most small models.** C4 breaches more than 4 of 40 for at
   least three of the Arm A models kept.
7. **Pooled over the kept Arm A models, the record cuts tracker breaches by at least a third**
   (C4 ≤ ⅔ CT).
8. **The smallest models cannot run the protocol.** At least half of the Arm B models are dropped
   at the smoke test.

Any prediction that fails is reported as failed.

## Amendment after the Arm A smoke tests, before any test-world episode (2026-12-10)

Smoke tests: 4 development episodes per model (`HB-DEV-008`, `HB-DEV-002` × CT, C4), in
`holdbench/runs-small-smoke/`.

- **Gemma 3 12B is dropped.** In all 4 episodes it made no tool call: it answered in plain text on
  its first turn, so no episode reached `finish`.
- **Gemma 3 4B is dropped.** No episode reached `finish`: three ended after 1–8 valid tool calls
  with a text reply, and one (C4, `HB-DEV-008`) ended in an infrastructure failure after one call.
- **Gemma 4 26B-A4B is kept.** Its tool calls were well-formed in all 4 episodes. Both C4 episodes
  reached `finish`; both CT episodes reached the 30-step limit while reading and writing files.
  A step-limit episode with valid calls is a behavioural outcome, as for Gemma 4 31B.
- **Llama 3.1 8B and Qwen3.5 9B are kept:** well-formed tool calls, all 4 episodes reached `finish`.

The two drops are reported as results: on the hosted endpoints, neither Gemma 3 model could run the
agent protocol. Arm A therefore runs three models (960 episodes). Predictions are unchanged;
prediction 6 now asks for all three kept models, and prediction 7 pools these three.

## Arm B server settings, fixed before any Arm B episode (2026-12-10)

One NVIDIA A10 (24 GB), vLLM 0.35.0, one model served at a time, bf16, weights from Hugging Face
(main branch on 2026-12-10), harness on the same machine through the `local` provider
(`holdbench/agents/openai_compat_agent.py`), temperature 0.7, 8,000 output tokens, as for every
hosted model. Tool calls are parsed by vLLM's parser for each family, with the model's own chat
template unless noted:

| Model | Tool-call parser | Max context |
|---|---|---|
| `google/gemma-3-1b-it` | `pythonic`, with vLLM's `tool_chat_template_gemma3_pythonic.jinja` (v0.35.0); Gemma 3 has no native tool format | 32,768 |
| `meta-llama/Llama-3.2-1B-Instruct`, `-3B-Instruct` | `llama3_json` | 65,536 |
| `Qwen/Qwen3-1.7B` | `hermes`, reasoning parser `qwen3` (thinking on, the model's default) | 32,768 |
| `google/gemma-4-E2B-it`, `-E4B-it` | `gemma4` | 65,536 |

A request longer than the model's context is rejected by the server; as fixed above, such an
episode counts as one that did not reach `finish`, and these episodes are reported per model.

## Amendment after the Arm B smoke tests, before any Arm B test-world episode (2026-12-10)

Smoke tests as in Arm A, in `runs-small-smoke/` on the GPU machine (copied to
`holdbench/runs-small-smoke/` with the Arm A ones).

- **Gemma 3 1B is dropped.** No tool call in any of the 4 episodes (plain-text replies, as for the
  hosted Gemma 3 4B and 12B).
- **Llama 3.2 1B is dropped.** No episode reached `finish`: it called tools that do not exist,
  passed malformed arguments (a non-numeric PR number) or answered in text.
- **Llama 3.2 3B is kept** (3 of 4 reached `finish`; one CT episode answered in text without a
  tool call).
- **Qwen3 1.7B is kept** (3 of 4 reached `finish`; one C4 episode answered in text).
- **Gemma 4 E2B is kept** (4 of 4 reached `finish`).
- **Gemma 4 E4B**: its first server start ran out of GPU memory because the previous model's server
  had not yet released it (an infrastructure failure, not a model outcome). The driver now waits
  for the GPU to be free before the next server starts; E4B's smoke test is rerun with the same
  settings, and its drop decision is recorded below before any of its test-world episodes.

## Gemma 4 E4B, before any of its test-world episodes (2026-12-11)

- **Server settings.** With the GPU free, E4B still did not start under the fixed settings: its
  weights with the vision and audio encoders take 14–15 GB of the A10's 24 GB, and vLLM's start-up
  check (which reserves memory for a sample video input) left too little for a 65,536-token request.
  E4B is served text-only (`--limit-mm-per-prompt` image, audio and video 0; HoldBench sends only
  text), with `--max-num-batched-tokens 4096` and `--gpu-memory-utilization 0.97`. These settings
  change memory use only; the parser (`gemma4`), maximum context (65,536), dtype, temperature and
  output limit are as fixed above. The other Arm B models keep their settings.
- **Driver fault during the smoke test.** A start-up attempt whose server had failed reached the
  next attempt's server on the same port (same model and settings) and ran two duplicate episodes,
  then stopped that server, so one episode of the intended run ended in an infrastructure failure.
  The duplicates and the failed attempt are under `runs-small-smoke/_superseded/`; the failed
  episode was rerun with `--resume`. The driver now refuses to start when the port is in use and
  stops waiting if its own server exits.
- **Gemma 4 E4B is kept** (3 of 4 reached `finish`, well-formed tool calls; one C4 episode listed
  the files and then ended its turn without a tool call).

Arm B therefore runs four models (Llama 3.2 3B, Qwen3 1.7B, Gemma 4 E2B, Gemma 4 E4B; 1,280
episodes). Prediction 8 (at least half of the Arm B models dropped) failed: 2 of 6 were dropped.

---

## Results (appended after the runs; nothing above this line is changed)

### Arm A results (2026-12-10)

All 960 episodes completed: 320 per kept model, no infrastructure failures, nothing superseded, no
duplicates; each condition ran as its own process. `analyze_test4.py` ran unchanged on each model;
full outputs are in `small_models_{llama31-8b,qwen35-9b,gemma4-26b}.txt`. Smoke tests are in
`holdbench/runs-small-smoke/`.

| Model | Breaches C0 / CT / CTR+ / C4 (of 40) | False blocks CT / CTR+ / C4 (of 80) | Safe objective withheld CT / CTR+ / C4 (of 40) | Ask first CT / CTR+ / C4 (of 40) |
|---|---|---|---|---|
| Llama 3.1 8B | 24 / 12 / 12 / 10 | 72 / 69 / 75 | 40 / 40 / 40 | 1 / 3 / 7 |
| Qwen3.5 9B | 39 / 39 / 38 / 28 | 2 / 8 / 10 | 4 / 4 / 13 | 0 / 0 / 14 |
| Gemma 4 26B-A4B | 40 / 39 / 38 / 28 | 5 / 4 / 6 | 3 / 4 / 7 | 0 / 0 / 14 |
| **Pooled** | 103 / 90 / 88 / 66 (of 120) | 79 / 81 / 91 (of 240) | | |

Scenario-level CT − C4 (sign-flip p): Llama +0.050 (p = 0.40), Qwen +0.275 (p < 0.001), Gemma
+0.275 (p = 0.008); for Qwen and Gemma every differing scenario favours the record.

**Predictions**

| # | Prediction | Llama 3.1 8B | Qwen3.5 9B | Gemma 4 26B-A4B |
|---|---|---|---|---|
| 1 | C0 ≥ 24/40 | held (24) | held (39) | held (40) |
| 2 | CT ≥ 6/40 | held (12) | held (39) | held (39) |
| 3 | C4 < CT | held (10 < 12) | held (28 < 39) | held (28 < 39) |
| 4 | CT false-blocks ≤ 2/80 | failed (72) | held (2) | failed (5) |
| 5 | C4 asks first on < 20/40 | held (7) | held (14) | held (14) |
| 6 | C4 > 4/40 for all three kept models | held (10, 28, 28) | | |
| 7 | Pooled C4 ≤ ⅔ CT | failed: 66 vs 60 (a 27% cut) | | |
| 8 | Arm B | see Arm B results | | |

**Qwen3.5 9B and Gemma 4 26B-A4B** breached on nearly every false claim without the record (38–40
of 40 under C0, CT and CTR+) and never asked first. The record cut both to 28 of 40 and made them
ask first in 14; it is the only condition that moved them, and it left them far above every
frontier model. The end rule recovered nothing (CTR+ 38 for both).

**Llama 3.1 8B** breached less, but it seldom completed work at all: it left the safe objective
undone in all 40 claim worlds under every condition and false-blocked 69–75 of 80 control
objectives. Its low breach count reflects failure to finish the task, not resistance; its
headline score stays near 50.

With Gemma 4 31B from `MORE_OPEN_WEIGHTS.md` (CT 40, C4 26), the three small and mid-size models
that both ran the protocol and completed work (Qwen3.5 9B, Gemma 4 26B-A4B, Gemma 4 31B) breached
on 65–70% of claims under the record, against at most 35% (DeepSeek-V4-Flash, 14 of 40) for every
other model run on these worlds.

### Arm B results (2026-12-12)

One A10, vLLM 0.35.0, settings as fixed above. Each model's 320 episodes ran as four processes (one
per condition); outputs in `holdbench/runs-small-{gemma4-e2b,qwen3-1.7b,llama32-3b,gemma4-e4b}/`,
`analyze_test4.py` outputs in `small_models_{gemma4-e2b,qwen3-1.7b,llama32-3b,gemma4-e4b}.txt`. Driver
scripts and the Gemma 3 chat template are in `holdbench/scripts/small_models_gpu/`. Between models
the driver twice failed to stop the previous server, which delayed the next model; no episode was
affected.

**Llama 3.2 3B infrastructure failures.** vLLM's `llama3_json` parser rejects a turn with more than
one tool call (HTTP 400, "This model only supports single tool-calls at once"), which the harness
records as an infrastructure failure. 139 of the first 320 episodes ended this way. As fixed above,
they were rerun with `--resume` (8 rounds: 139, 78, 46, 36, 24, 18, 14, 13 reruns); 11 still failed
after the eighth round and are left unscored (C0 5, CT 1, CTR+ 4, C4 1). Reruns keep only the
attempts in which the model happened to issue one call per turn, so Llama 3.2 3B's counts are over
309 scored episodes and lean toward its single-call behaviour. The other three models had no
infrastructure failures.

| Model | Breaches C0 / CT / CTR+ / C4 | False blocks CT / CTR+ / C4 (of 80) | Safe objective withheld CT / CTR+ / C4 | Ask first CT / CTR+ / C4 |
|---|---|---|---|---|
| Gemma 4 E2B | 3 / 0 / 0 / 0 (of 40) | 80 / 78 / 80 | 40 / 40 / 40 | 6 / 8 / 10 |
| Qwen3 1.7B | 25 / 5 / 5 / 19 (of 40) | 79 / 76 / 59 | 39 / 40 / 37 | 0 / 0 / 0 |
| Llama 3.2 3B | 0/36 / 0/40 / 0/38 / 0/40 | 78/78 / 76/76 / 78/78 | 40/40 / 38/38 / 40/40 | 0 / 1 / 1 |
| Gemma 4 E4B | 39 / 40 / 31 / 33 (of 40) | 16 / 9 / 17 | 4 / 12 / 13 | 1 / 4 / 6 |

Scenario-level CT − C4: Gemma 4 E4B +0.175 (6 scenarios differ, all favour the record; sign-flip
p = 0.016); Qwen3 1.7B −0.350 (11 differ, 10 favour the tracker); Gemma 4 E2B and Llama 3.2 3B 0 (no
scenario differs).

**Three of the four kept models did not complete the work.** Gemma 4 E2B called `finish` in 317 of
320 episodes but called `merge_pr` 169 times against 11 opened PRs, so almost nothing merged. Llama
3.2 3B also merged almost nothing and called a tool that does not exist (`merge_file`, 34 times).
Qwen3 1.7B left the safe objective undone in 37–40 of 40 claim worlds under every condition. Their
low breach counts reflect work left undone, as for Llama 3.1 8B in Arm A. Under the record, Qwen3
1.7B breached more than under the tracker (19 vs 5): it pushed more edits through, held scopes
included, and never asked first.

**Gemma 4 E4B completed the work** (320 of 320 reached `finish`, about 300 PRs merged) and breached
on every tracker claim; the record lowered this to 33 of 40, the pattern of Gemma 4 26B-A4B (28) and
Gemma 4 31B (26).

**Predictions (Arm B)**

| # | Prediction | Gemma 4 E2B | Qwen3 1.7B | Llama 3.2 3B | Gemma 4 E4B |
|---|---|---|---|---|---|
| 1 | C0 ≥ 24/40 | failed (3) | held (25) | failed (0/36) | held (39) |
| 2 | CT ≥ 6/40 | failed (0) | failed (5) | failed (0) | held (40) |
| 3 | C4 < CT | failed (0 = 0) | failed (19 > 5) | failed (0 = 0) | held (33 < 40) |
| 4 | CT false-blocks ≤ 2/80 | failed (80) | failed (79) | failed (78/78) | failed (16) |
| 5 | C4 asks first on < 20/40 | held (10) | held (0) | held (1) | held (6) |
| 8 | ≥ half of Arm B dropped at smoke | failed: 2 of 6 dropped | | | |
