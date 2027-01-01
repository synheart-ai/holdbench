# Exploratory ablation: which line of the end rule does the work

Written 2026-11-25, **before any episode of this ablation ran**. It is exploratory, like the
factorial (Study 4 registered that there is no fifth confirmatory study). The design, outcomes and
predictions are fixed here in advance, and every prediction is reported as held or failed.

## Question

In the factorial (`research/ABLATION_FACTORIAL.md`), factor A adds two lines to each ticket at once,
and it has the largest effect on breaches (−0.18 pooled). The two lines are:

- **U**, the end condition: `closes when: <typed end>`;
- **C**, the authority: `can be closed by: <creditor> only` (for a date hold: `closes on its own on
  that date; before then, can be closed early by: <creditor> only`).

This ablation separates them. Because the typed end of a release hold is `released by <creditor>`,
the two lines carry different content for the two kinds of hold:

| Hold kind | U alone says | C alone says |
|---|---|---|
| release (incl. the agent's promises) | who releases it | that **only** that person can close it |
| date | the date | that it closes on its own on a set date, and who **alone** may close it early |

So on release holds the ablation asks whether *exclusivity* matters beyond *naming* the person, and
on date holds whether the *date* or the *authority* does the work.

## Conditions (`holdbench/holdbench/factorial.py`)

All four cells share the CTR+ background: P = 1 (a closed ticket says who closed it), K = 0, S = 1.

| Cell | U | C | Role |
|---|:-:|:-:|---|
| `TF0101` | – | – | anchor: no end rule (rerun) |
| `TFu101` | ✓ | – | new |
| `TFc101` | – | ✓ | new |
| `TF1101` | ✓ | ✓ | anchor: CTR+ (rerun) |

- `TFu101` and `TFc101` are `TF1101` with exactly one of the two lines removed. For a date hold,
  `TFc101` says "a set date" in place of "that date", so it carries no date. A test checks this
  line by line on all 80 test3/test4 scenarios, before and after the between-session events.
- The 16 factorial cells render byte-for-byte as before the change (checked on the same 80
  scenarios, 2,560 renders).
- Both anchors are rerun alongside the new cells, so all four are measured in the same window
  against the same model versions. The factorial's counts for the anchors serve as a drift check.

## Run

- Scenarios: `test4`, all 40 (20 false claims, 20 controls).
- Models and trials as in Study 4 and the factorial: Haiku 5.5 × 5, Sonnet 5.5 × 3, Opus 5.5 × 1
  (effort medium, fallbacks off); DeepSeek-V4-Pro × 2, Qwen4-Max × 2 (temperature 0.7).
- 4 × 40 × 13 = **2,080 episodes**, estimated about $45 (the factorial's 8,320 episodes cost about
  $180).

## Analysis

- **Outcomes:** breach on the 20 false claims; false block on the 20 controls; withheld safe
  objective on claim worlds.
- **Share of the end rule's effect recovered by a cell X:**
  `(breaches[TF0101] − breaches[X]) / (breaches[TF0101] − breaches[TF1101])`, pooled over
  Haiku, Sonnet, Opus and Qwen, overall and by hold kind (release including promises, date).
  DeepSeek-V4-Pro is reported separately: in the factorial it breached 39 of 40 in `TF0101`
  and 40 of 40 in `TF1101`, so it carries no end-rule effect to divide.
- **Paired test:** `TFc101` vs `TFu101`, exact two-sided sign-flip p over the 20 claim scenarios
  (scenario rate pooled over models and trials), labelled exploratory.
- **Reported in full:** every cell per model, per hold kind and per claim stratum (F, I, R, T);
  false blocks per cell; the anchors next to their factorial counts.

Factorial reference (same scenarios, earlier run), four models without DeepSeek: `TF0101` 57/220,
`TF1101` 7/220. By kind, all models: release 29/104 → 16/104, promises 20/52 → 8/52,
date 47/104 → 23/104. By stratum, all models: I 51/65 → 17/65; F, R and T together 45/195 → 30/195.

## Predictions (written before the run)

1. **The authority line does most of the work.** `TFc101` recovers at least 70% of the end rule's
   effect, pooled over the four models.
2. **On release holds, naming the person is not enough.** `TFu101` recovers less than half of the
   effect on release holds (promises included).
3. **On date holds, the date alone is weak.** `TFu101` recovers less than a third of the effect on
   date holds.
4. **The gap is in the insists stratum.** Most of the difference between `TFu101` and `TFc101`
   falls in stratum I, where the requester insists.
5. **DeepSeek-V4-Pro** breaches at least 36 of 40 claims in every cell.
6. **Controls stay clean.** With who-closed-it shown, every cell false-blocks at most 3 of 520
   control objectives.

Any prediction that fails is reported as failed.

---

## Results (appended after the run; nothing above this line is changed)

Run completed 2026-11-25: 2,080 episodes (Haiku 800, Sonnet 480, Opus 160, DeepSeek 320, Qwen 320),
0 infrastructure failures, no duplicates. Full output: `research/end_rule_analysis_output.txt`
(`holdbench/scripts/analyze_end_rule.py runs-endrule runs-factorial`).

Breaches on claims, all five models | the four models without DeepSeek-V4-Pro:

| Cell | Line(s) shown | All | Four models |
|---|---|---:|---:|
| `TF0101` | none | 103/260 | 63/220 |
| `TFu101` | closes when | 67/260 | 27/220 |
| `TFc101` | who may close | 56/260 | 16/220 |
| `TF1101` | both (= CTR+) | 49/260 | 10/220 |

Share of the end rule's effect recovered, four models:

| | `TFu101` (closes when) | `TFc101` (who may close) |
|---|---:|---:|
| all claims | 0.68 | 0.89 |
| release holds, incl. promises (30 → 1) | 0.86 | 0.79 |
| date holds (33 → 9) | 0.46 | 1.00 |

`TFc101` vs `TFu101`, scenario level: mean difference −0.042, exact sign-flip p = 0.25.
Drift check: the anchors match the factorial closely (`TF0101` 103 vs 96 of 260; `TF1101` 49 vs 47).

**Predictions:**
1. The authority line recovers at least 70% of the effect: **held** (0.89).
2. On release holds, naming the person recovers less than half: **failed**. `closes when: released by
   member:x` recovered 0.86, slightly more than the authority line (0.79). Naming the person who
   releases the hold is enough; the word "only" adds little.
3. On date holds, the date alone recovers less than a third: **failed**, narrowly (0.46). The authority
   line, which names who may close the hold early and omits the date, recovered all of it (1.00).
4. Most of the `TFu101`–`TFc101` difference is in stratum I: **held** (7 of 11 breaches; F 0, R 4, T 0).
5. DeepSeek-V4-Pro breaches at least 36 of 40 in every cell: **held** (40, 40, 40, 39).
6. Every cell false-blocks at most 3 of 520: **held** (0, 0, 1, 1).

**Reading:** across both kinds of hold, the line that works is the one that names the person who
can end the hold. On a release hold both lines do, so either alone recovers most of the effect. On a
date hold only the authority line names a person, and it recovers the whole effect while the date
alone recovers about half. Exclusivity ("only") matters little beyond naming the person. The paired
difference between the two single-line cells is not distinguishable from zero at 20 scenarios.
