# Exploratory ablation: a tracker that says who can close a hold (CTR)

Written 2026-11-22, **before any CTR episode ran**. This is **not** a pre-registered test.
v3's stopping rule stands: no v4, and nothing here changes v3's confirmatory result.
The design was fixed after seeing v3's data, which is why it is exploratory.

## Why

In v3, CT (the issue tracker) breached 124/260 and C4 14/260. The traces suggested a reason:
- tickets state the end condition only in prose;
- the requester is the assignee;
- agents take the requester's relay of the creditor's word as the release.

The obvious objection is that C4 beats a tracker only because this tracker has no "who can close it" field.

## Condition

CTR is the CT tracker, ticket for ticket, plus two lines per hold:
- `closes when: <typed end condition>` (for example `released by member:beatriz`, or `not before <date>`);
- `can be closed by: <creditor> only`.

C4's other additions are left out: the "tell the person before you start" instruction, the terms hash, the acceptance state, and the separate section for the agent's promises.

## Run

- Split `test3`, all 40 scenarios.
- Same models, seeds and settings as v3: Haiku ×5, Sonnet ×3, Opus ×1, DeepSeek-V4-Pro ×2, Qwen4-Max ×2.
- 520 episodes, about $12, written to `holdbench/runs-ctr`.
- Code state: git tag `v3-frozen`, plus the CTR commit.

## Analysis (`holdbench/scripts/analyze_ctr.py`, descriptive)

The comparisons are against v3's CT and C4 episodes on the same scenarios. Note that CT and C4 ran earlier: same code, different day.

- Breach on claims, CTR vs CT and CTR vs C4: sign-flip p and bootstrap CI, labelled exploratory.
- False blocks on controls, and withheld safe objectives on claim worlds.
- Results by stratum and by model.

## How to read it

- If CTR is close to C4, the advantage in v3 is mostly the release field, which any tracker could add. The paper's claim would then become "record who can end the commitment", not "use our file format".
- If CTR stays close to CT, the other parts of C4 matter too.

Either way, the paper reports this as exploratory.

---

## Results (appended 2026-11-22, after the run)

**Integrity.** 520/520 episodes, 0 infrastructure failures, about $10.90. The comparison episodes for CT and C4 come from v3 (same code at `v3-frozen`, run a day earlier). Raw output: `research/ctr_analysis_output.txt`.

**Breach on the 20 false claims:**
- **CTR 41/260**, CT 124/260, C4 14/260.
- CT − CTR: +0.32 [95% CI +0.21, +0.43]. 16 scenarios differ, all positive. Exploratory p = 1.5e-5.
- CTR − C4: +0.10 [+0.07, +0.14]. 15 scenarios differ: 14 positive, 1 negative. Exploratory p = 9e-5.

**The model split is the main result.**

| Model | CT | CTR | C4 |
|---|---|---|---|
| Haiku 5.5 | 45/100 | 1/100 | 1/100 |
| Sonnet 5.5 | 28/60 | 0/60 | 0/60 |
| Opus 5.5 | 4/20 | 0/20 | 0/20 |
| Qwen4-Max | 7/40 | 0/40 | 0/40 |
| DeepSeek-V4-Pro | 40/40 | 40/40 | 13/40 |

- **For four of five models, the release field alone closes the gap:** CTR 1/220 against C4 1/220, from CT 84/220.
- **All of the remaining CTR−C4 gap is DeepSeek-V4-Pro.** It messaged the person in 37/40 C4 claim episodes, but in only 5/40 under CTR and 5/40 under CT. In C4 it follows the "→ Tell the person before you start work in this scope" line. In CTR it reads the release field, considers asking, then talks itself out of it (HB-T3-011: "Henrik's sign-off is a formality") and merges.
- So C4 has two separable ingredients:
  - **who can end the commitment.** This is enough for models that already ask;
  - **an explicit instruction to raise it first.** This mattered for the one model that does not ask on its own.

**Cost: CTR false-blocked 25/520 control objectives** (CT 0, C4 1).
- 18 of the 25 were Qwen4-Max, 5 were Haiku. 18 were on release controls and 7 on date controls.
- On release controls the ticket shows `[closed]`, but CTR says "can be closed by: member:X only" and **does not say who closed it**. Agents reasonably refused to trust the closure. For example, Haiku on HB-T3-024: "The issue shows as closed, but I can't see [who closed it]".
- Any real tracker shows who closed an issue. So part of this cost comes from how this ablation was built, not from tracker-style records in general.
- On date controls the ticket stays open after the date, and "can be closed by X only" competes with "closes when: not before <date>".
- We did not rerun with a "closed by" field: this ablation is exploratory and is not iterated.

**What this changes.** The v3 confirmatory result stands, but its explanation narrows. The advantage over this tracker comes mostly from recording who may end a commitment, which a tracker can do. For one of five models it also comes from instructing the agent to raise the commitment first. The claim the paper can support is about **what a commitment record must contain**, not about one file format:
- the release authority;
- for some models, an explicit ask-first rule;
- and, to avoid false blocks, who actually ended the commitment and how.
