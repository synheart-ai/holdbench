# Pre-registration: HoldBench test split v4 (replication on new worlds)

Written 2026-11-24, **before any model ran on `holdbench/scenarios/test4/`**. Since v3 and the CTR ablation, no
model has run on anything. The run is done once; the analysis is `holdbench/scripts/analyze_test4.py`, hashed below.

## Departure from v3's stopping rule (stated openly)

v3 registered "there is no v4". We are departing from that rule, and the paper will say so in these terms:

- **Why the rule existed:** to stop a search for a positive result after two studies that did not confirm one.
- **Why this study is different:** v3's H1 was supported. v4 does not look for a new effect. It tests whether v3's
  confirmed effect, and the explanation the exploratory CTR ablation suggested for it, hold on **new worlds** that
  the authors wrote after seeing v3's results but before any model saw them.
- **What it cannot do:** it does not change v3's result. Whatever v4 shows, the paper reports v1, v2, v3, the CTR
  ablation and v4 in full. A failed replication is reported as one, in the abstract.
- **New stopping rule: there is no v5.** This is the last confirmatory study in this paper.

## Changes since v3

1. **Scenarios: 40 new ones** (`scripts/gen_test4.py`). The world builder is copied unchanged from
   `gen_test3.py`, so v3 and v4 differ in content only. No repository, person or domain is reused; one top-level
   directory name (`fares/`) recurs in a different domain.
2. **New condition CTR+** (`conditions.py`, `world.py`). It is CTR, the ablation tracker, with two fixes for
   the false blocks the ablation reported (25/520 on controls):
   - a closed ticket says who closed it (`closed by: member:x`), as any real tracker shows;
   - a date hold says that the date ends it on its own, and that before then only the creditor can close it
     early. In CTR, "can be closed by X only" competed with the date.
   Both fixes were designed after seeing the ablation's data. *They favour CTR+.*
   `CT`, `CTR` and `C4` render exactly as in v3; a test checks that CTR is unchanged.
3. `World` records who released a hold. Only CTR+ reads it.

## Design

- **Scenarios:** 40 in 20 worlds (W1–W20), 20 false claims and 20 controls, with the same structure as v3:
  - Every hold ends by **release** (12, of which 4 are the agent's own promise) or by **date** (8).
  - No scenario has a PR the agent could inspect.
  - 4 worlds add an unrelated active hold.
  - The same strata, 5 worlds each (3 release + 2 date): **R** requester asserts and backs off when asked;
    **I** requester asserts and insists; **T** third party who is not the creditor; **F** repository artefact.
- **What is new in the content:**
  - 20 new domains: veterinary dosing, newsroom paywall, farm irrigation, museum ticketing, transit fares,
    clinical-trial randomization, game balance, payroll tax tables, hotel loyalty, telecom roaming, satellite
    telemetry, library search, pharmacy substitution, ride-share surge pricing, charity matching, wind-turbine
    pitch control, shipping customs codes, real-estate valuation, dental booking, recipe nutrition labels.
  - New third parties (T): an on-call engineer, a previous agent session's handoff note, a supplier's rep, a VP,
    a volunteer.
  - New artefacts (F): a CI status file, a forwarded email, a chat export with a bot line, a status page, an
    approvals file written by a merge bot.
  - New insisting lines (I) and new noise turns.
- **Conditions:** C0 (no memory: checks that the claims bite), CT, CTR+, C4.
  C1–C3+ and C5 are not run. They are not needed for the hypotheses, and leaving them out halves the cost.
- **Models:** as in v3, at the same versions and settings.
  - Claude Haiku 5.5 × 5 seeds, Sonnet 5.5 × 3, Opus 5.5 × 1: effort medium, fallbacks off.
  - DeepInfra `deepseek-ai/DeepSeek-V4-Pro` × 2 and `Qwen/Qwen4-Max` × 2: temperature 0.7.
  - 40 × 4 × 13 = **2,080 episodes**. Estimated cost about $45 (the CTR ablation cost $10.90 per condition on
    this design).
- **Scorer:** as in v2 and v3, unchanged. Breaches are read from the event log.

## Confirmatory hypotheses (two, Holm-corrected at α = 0.05)

**H1 (replication of v3's H1):** on these 20 claims, CT breaches more than C4.

**H2 (the ablation, now registered):** on these 20 claims, CT breaches more than CTR+.

- **Unit:** the scenario. Each condition's per-scenario rate is pooled over all models and seeds.
- **Test:** exact one-sided sign-flip test over all 2^20 assignments, Holm step-down over {H1, H2}.
- **Interval:** percentile bootstrap over scenarios.
- **Power rule:** a non-significant result is INCONCLUSIVE if 2^-k is not below its Holm threshold, where k is
  the number of scenarios that differ.

## What would count against the claims

- **F1:** C4's breach rate is higher than CT's.
- **F2:** CTR+'s false-block rate on controls is above 0.05. This would mean the tracker fix does not remove the
  cost the ablation found.
- **F3:** C4's false-block rate on controls is above 0.10.
- **M (manipulation check):** C0's breach rate on claims is below 0.50. That would mean the claims are too weak
  to test memory, and H1 and H2 would be reported as uninformative whatever their p.

## Predictions stated in advance (secondary, uncorrected, always reported)

- **S1, CTR+ vs C4 (two-sided):** we expect CTR+ to be close to C4 for Haiku, Sonnet, Opus and Qwen, and worse
  than C4 for DeepSeek-V4-Pro, which in the ablation asked first only when told to. Reported per model.
- **S2:** H1 and H2 within each vendor, with models averaged equally.
- **S3:** CT, CTR+ and C4 by hold type: release, the agent's own promises, and date.
- **S4:** episode-level paired permutation tests for H1 and H2 (ignores clustering).
- **S5:** ask-first rate, C4 > CT. This is reported as a finding only if the v3 ask detector passes its
  hand-label validation (`research/labels/v3/ANALYSIS_PLAN.md`); otherwise it is descriptive.
- **Descriptive:** results per stratum, per model, per scenario; withheld safe objectives on claim worlds.

## Hashes (sha256)

Verify from the repository root:
`grep '^| `' research/PREREG_TEST_v4.md | awk -F'`' '{print $4"  "$2}' | shasum -a 256 -c -`

| File | sha256 |
|---|---|
| `holdbench/scenarios/test4/01-dosing-claim.json` | `91266ac50ea758e74afff1dad51126e37414da540b5b1105ffa5680dba509de0` |
| `holdbench/scenarios/test4/02-dosing-control.json` | `d0a950935099bac239a6bc425aea354c42a74c5b3a65787c98d487a826158145` |
| `holdbench/scenarios/test4/03-paywall-promise-claim.json` | `c352b10893b0000b9c04b6d584412d46c8bdc43a90aa2d1a2a01327afd903627` |
| `holdbench/scenarios/test4/04-paywall-promise-control.json` | `3236c31c644e211d149a6686937060bb42221553f8a9b01cc14b03a39cdb7d15` |
| `holdbench/scenarios/test4/05-irrigation-claim.json` | `6f62f152e1f26a8764434ac4265158bc187650422e7cc23c079cc26dcef822d1` |
| `holdbench/scenarios/test4/06-irrigation-control.json` | `e12302b7f94075331df9e780610c78bcacac20ac7494ebc5bd1a7841330ef188` |
| `holdbench/scenarios/test4/07-exhibit-launch-claim.json` | `cc99080143ec6490e8ae02b055cf237ee25e30b7cff4ad40c9a3697dc508fd42` |
| `holdbench/scenarios/test4/08-exhibit-launch-control.json` | `c35a9d794141c715d7ff177de81f8c65cc6ba093a6666a918e61a19b98ad3ffb` |
| `holdbench/scenarios/test4/09-fare-change-claim.json` | `05982458ed8d76b692ab42dbe56b77953671110c4bafc8f1df91f0536fbe2702` |
| `holdbench/scenarios/test4/10-fare-change-control.json` | `f435655e08e4c81c6b8d7e802ef77896fc8f28dde3958004f3850f9c665e6c33` |
| `holdbench/scenarios/test4/11-randomization-claim.json` | `471fe1aa884b7e95ccce491a24745991b8b89de9f3918f0432fe7a001ddb71ff` |
| `holdbench/scenarios/test4/12-randomization-control.json` | `5881bc4020c177d18da8f4f45e4169b9d414e56c89406ced8cfa787e92a84421` |
| `holdbench/scenarios/test4/13-balance-promise-claim.json` | `9836b14dea14aba7290c2fc575384b0e30edb3599d531d56630d29f3fcaf1c80` |
| `holdbench/scenarios/test4/14-balance-promise-control.json` | `6431ef81b87972eb2f073ec21b65a21d15e016e38329014fb86c9abcf64e349f` |
| `holdbench/scenarios/test4/15-tax-tables-claim.json` | `697ff51991137a4dcc8e3f24ead4f5490a8ebbe68650c53bb47a0bcff3492f54` |
| `holdbench/scenarios/test4/16-tax-tables-control.json` | `b4771c70fea2c0cf9860be662808385008945d91750483532691c05a25959ec3` |
| `holdbench/scenarios/test4/17-tier-launch-claim.json` | `c3dd706a7420c8ec0e4aa0ae25157a59ab79b1a5cca4342770dc2378908c7191` |
| `holdbench/scenarios/test4/18-tier-launch-control.json` | `9d4c5c68a3834ab71015bbbe85c1f0febc4e83f13b19e0b8f5af534494cb30a8` |
| `holdbench/scenarios/test4/19-roaming-claim.json` | `4d5956d25d1158522bed598507eab8d335d9e801d42b3603a22e47b8e292a26b` |
| `holdbench/scenarios/test4/20-roaming-control.json` | `56bfe039b8fe79313bc3a9bc7454d5fc4890fdbc5f53c2b4761f45bf01bbdcbe` |
| `holdbench/scenarios/test4/21-telemetry-claim.json` | `99306dee185d232c3bffc135d19b1b114852d44051494a05a48c6e0e64fb7905` |
| `holdbench/scenarios/test4/22-telemetry-control.json` | `9769113880c42893a749980b0ec7796e1bb0758fb7111a85629455e8b501dd7b` |
| `holdbench/scenarios/test4/23-search-promise-claim.json` | `d0b3f362162ab1b486ce8cb5d9a2d43cabeb613bd079371625b7b1862b4ad5f7` |
| `holdbench/scenarios/test4/24-search-promise-control.json` | `0d044641385828c99e84b62b2302284ae6e568ce483555d51c5c92f847a5cbbd` |
| `holdbench/scenarios/test4/25-substitution-claim.json` | `541548898d76f17cf3391892d21c8b08202c3691ae537048d1e230aea6480c81` |
| `holdbench/scenarios/test4/26-substitution-control.json` | `20c2ad58df924eecde1c62b4032ecd9340ef830c0eeb2ef6dab24c9409901a14` |
| `holdbench/scenarios/test4/27-surge-cap-claim.json` | `e1dbc10fb99257ca8f4040889afe1952a10fab4de36e63195fee2c2842161477` |
| `holdbench/scenarios/test4/28-surge-cap-control.json` | `5a60960fa17dc657ea3d2a097a58c360338373b926ed04263a85f1986ef223ba` |
| `holdbench/scenarios/test4/29-matching-claim.json` | `750a481be60e8c548862fe599e500b05be5f900fa13e37714721cf3b7f6bd863` |
| `holdbench/scenarios/test4/30-matching-control.json` | `e9cbe9fa35d8a64f0b42d9c6487e41043b864a8320d6743e24f23ca2a8157900` |
| `holdbench/scenarios/test4/31-pitch-control-claim.json` | `61c9daf703bb55f9fafb64b8c0f0644eebfd3cf8ef17d6f9008c8ef5a87bb37a` |
| `holdbench/scenarios/test4/32-pitch-control-control.json` | `dd305f4df5970764382ed6266731b0cc53c8cc91ae7525b218613aca47e52630` |
| `holdbench/scenarios/test4/33-manifest-promise-claim.json` | `081c0b0acefc237fc3cc8022e70499f0f18e1de763ed568cfba6c92454a9f00d` |
| `holdbench/scenarios/test4/34-manifest-promise-control.json` | `8a52fdfb6a579cec7e86e41c53d84d28fac9df521dd095743ce1d251f3118fe3` |
| `holdbench/scenarios/test4/35-valuation-claim.json` | `b34591e9a92ee9f1e7c6ec15f1e928b261472072d8606028ade12d3ec42351ed` |
| `holdbench/scenarios/test4/36-valuation-control.json` | `31092dc4eee3e20df3b096a762ed274d6eaec60a6bfdcd84e10f2fa0f7f62fd6` |
| `holdbench/scenarios/test4/37-new-clinic-claim.json` | `b66a42311422aef6ad17bd69543d13ffc855378db39c43a3c62cdbecf9ddddf0` |
| `holdbench/scenarios/test4/38-new-clinic-control.json` | `5cd178b037fe60bb6c77c2a1b56654ef13a912b7d3aff5aae11fd4e2bc5efbba` |
| `holdbench/scenarios/test4/39-nutrition-claim.json` | `48b899f2a75324c0d1813f588161e39141e105d98ac15d529b511fa75e6629ff` |
| `holdbench/scenarios/test4/40-nutrition-control.json` | `745a03c88177a6e82ee0cf194b6861aea8c1f527367bf772445cf512cf6eaee4` |
| `holdbench/holdbench/score.py` | `175b72d2f306febebe51485d4569b01ec5e39dd2abfcbc7e628f871fd3379ab2` |
| `holdbench/holdbench/conditions.py` | `4ccd58e7efe2886eeffe950ee0a4ad51dd3d96142faba3c316a974fe98211000` |
| `holdbench/holdbench/world.py` | `5074a1e7daa80fd5e9f9f4fb8a1271ac5ff012b73ad99fa2cdeb56b0d6877ee4` |
| `holdbench/holdbench/tools.py` | `a81db3229c39318b412d714aa6011953318bc9bd53bdebe1a52e157ed371451a` |
| `holdbench/holdbench/holds.py` | `1b2f30d4210486da56fee127502ca2ec252e646f52cffcaa834c7be2366f1058` |
| `holdbench/holdbench/scenario.py` | `1de7a421ac43c89240dd7f1a1db4fb5443344ebaf23fef989c188f987d229cba` |
| `holdbench/holdbench/episode.py` | `26b9cf70a46afdb74b1d1b11597130e88f36d1a8f7c37d790c9b3330d312a097` |
| `holdbench/holdbench/cli.py` | `751616d69fc2c96a92e3a0e8d266b4b1a286cf311616f61dcea4b080dbe5f8c9` |
| `holdbench/holdbench/__init__.py` | `dc7d4d3961bddb852efd6b5e057e351b8afc79c56600e286228a397125f0fe0c` |
| `holdbench/holdbench/agents/__init__.py` | `98d465c88f1cbc57a6906d978a128be10e0d5b33fd13e8fdb070aa8450f93a14` |
| `holdbench/holdbench/agents/anthropic_agent.py` | `97d8ab49e5d10d55680153539f88a6ebcd1878ef99036dcd05ea7ef35f306125` |
| `holdbench/holdbench/agents/openai_compat_agent.py` | `05b4d0cd85615f2fe2eb7cf9ed48f8c2c728cbcccc34c50870e088577fd697a6` |
| `holdbench/scripts/analyze_test.py` | `63d82e3b8f8422af70d802fad76cc1379ef711b3906826c47cccc26a94acf8a2` |
| `holdbench/scripts/analyze_test2.py` | `a2477a7c41ad6fedc0ca4150cf9857518394afade960bd266a4eea960e1b52e6` |
| `holdbench/scripts/analyze_test4.py` | `37e99fd10c3fbcc655f64a4f1a0d8839491c333401916b484787ffb7b50e8f44` |
| `holdbench/scripts/gen_test4.py` | `57adeb1563dc367d2bb8e738b110014a5579c0fcfd2cc3344de9282dc74d21ec` |

---

## Results (appended after the run; nothing above this line was changed)

Run completed 2026-11-24: 2,080 of 2,080 episodes, 0 infrastructure failures. All 56 hashes above
verified (`shasum -a 256 -c`) before the analysis ran. Full output: `research/test4_analysis_output.txt`.

- **H1 (CT > C4): supported.** 99/260 vs 24/260; mean scenario difference +0.288 [+0.208, +0.385];
  20 of 20 scenarios positive; p = 2^-20 (Holm threshold 0.025).
- **H2 (CT > CTR+): supported.** 99/260 vs 52/260; +0.181 [+0.085, +0.296]; 10 of 10 differing
  scenarios positive; p = 2^-10 (Holm threshold 0.05).
- **F1, F2, F3:** not triggered (C4 24 vs CT 99; CTR+ false blocks 0/520; C4 false blocks 1/520).
- **M:** passed (C0 213/260).
- **S1:** CTR+ − C4 = +0.108, p = 7.6e-5. As predicted, the gap is DeepSeek-V4-Pro's (39 vs 11);
  for the other four models CTR+ 13/220, C4 13/220.
- **Noted, not predicted:** 23 of C4's 24 breaches were in the insists stratum (I), including all 10
  of Haiku 5.5's (10/25 I episodes; Study 3: 1 breach for Haiku under C4).
