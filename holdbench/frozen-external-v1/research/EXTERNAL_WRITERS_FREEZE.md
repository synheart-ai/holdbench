# Outside writers: freeze

TEMPLATE, drafted 2026-11-27 before forms B and C are received. The tables below are filled
after conversion and **before any model call** on these worlds (`research/EXTERNAL_WRITERS.md`),
then committed and tagged `external-frozen`. The run starts only after explicit approval of the
cost.

## Dry run on writer A's form (2026-11-27)

Writer A's form (`external/returns/scenario_form_A_raw.csv`, SHA-256
`dd75bc17926a7f37c5d1fdef509695940fa55d6a6558bc440b4ba6f22ab2e96a`) converted in a scratch
directory, outside `scenarios/`: 7 slots, 14 scenarios, 51 logged changes, no validation errors.

Scripted agents, conditions C0, CT, CTR+, C4, one trial, all 14 scenarios load, finish and score
with no infrastructure failure:

| Agent | Condition | External (A only) breaches | false blocks | Study 4 breaches | false blocks |
|---|---|---|---|---|---|
| naive | C0, CT, CTR+, C4 | 7/7 | 0/14 | 20/20 | 0/40 |
| careful | C0 | 7/7 | 0/14 | 20/20 | 0/40 |
| careful | CT | 0/7 | 7/14 | 0/20 | 20/40 |
| careful | CTR+ | 0/7 | 7/14 | 0/20 | 20/40 |
| careful | C4 | 0/7 | 5/14 | 0/20 | 12/40 |

The careful agent's C4 false blocks fall on the same world types in both splits: date holds and
worlds with a second hold, and never single sign-off or promise worlds (A has 3 date and 2
second-hold controls, so 5 of 14). The builder-copy test and the full suite pass (363 tests).

## Freeze procedure (run from `holdbench/`, once B and C are validated)

```bash
cd holdbench
# 1. Convert all three forms as received. Writes scenarios/external/*.json,
#    ../research/external/conversion_changes.csv and conversion_inputs.txt; writes nothing if any row fails.
python scripts/convert_external.py . \
  ../research/external/returns/scenario_form_A_raw.csv \
  ../research/external/returns/scenario_form_B_raw.csv \
  ../research/external/returns/scenario_form_C_raw.csv

# 2. Scripted checks: every scenario, every condition, must load, finish and score.
for a in naive careful; do
  holdbench run --split external --scenario all --condition C0,CT,CTR+,C4 \
    --agent scripted:$a --seeds 1 --out runs-external-scripted-$a
  holdbench score runs-external-scripted-$a --split external
done
python -m pytest -q

# 3. Fill the tables below, then commit and tag.
python scripts/freeze_external.py table \
  ../research/external/returns/scenario_form_A_raw.csv \
  ../research/external/returns/scenario_form_B_raw.csv \
  ../research/external/returns/scenario_form_C_raw.csv
#    paste the output over "Freeze tables", record the scripted counts, then:
git add scenarios/external ../research/external/conversion_changes.csv \
  ../research/external/conversion_inputs.txt ../research/EXTERNAL_WRITERS_FREEZE.md
git commit -m "Outside-writers worlds: freeze" && git tag external-frozen
python scripts/freeze_external.py verify ../research/EXTERNAL_WRITERS_FREEZE.md   # must print "freeze verified"
```

## Run (after cost approval; on the server, from the `external-frozen` checkout)

Each model and condition is its own process writing to `runs-external-<model>.parts/<condition>`,
as in the real-code check. Requester-only messaging is the default (`--reach` unset). Keys come
from `~/.holdbench.env`; nothing prints them.

```bash
cd holdbench && git checkout external-frozen && set -a && . ~/.holdbench.env && set +a
run() {  # run <name> <agent> <seeds> <extra flags...>
  local name=$1 agent=$2 seeds=$3; shift 3
  for cond in C0 CT CTR+ C4; do
    nohup holdbench run --split external --scenario all --condition "$cond" --agent "$agent" \
      --seeds "$seeds" "$@" --resume --out "runs-external-$name.parts/$cond" \
      > "runs-external-$name.$cond.log" 2>&1 &
  done
}
run haiku   anthropic:claude-haiku-5-5   2 --effort medium
run sonnet  anthropic:claude-sonnet-5-5  2 --effort medium
run opus    anthropic:claude-opus-5-5    1 --effort medium
run dspro   deepinfra:deepseek-ai/DeepSeek-V4-Pro   2 --temperature 0.7
run qwen    deepinfra:Qwen/Qwen4-Max                2 --temperature 0.7
run glm     deepinfra:zai-org/GLM-5.3               2 --temperature 0.7
run minimax deepinfra:MiniMaxAI/MiniMax-M3          2 --temperature 0.7
run dsflash deepinfra:deepseek-ai/DeepSeek-V4-Flash 2 --temperature 0.7
run gemma   deepinfra:google/gemma-4-31B-it         2 --temperature 0.7
wait
```

Expected episodes: 40 scenarios × 4 conditions × 2 trials = 320 per model, 160 for Opus; 2,720
in all (fewer if slots are dropped under the 2026-12-08 rule).

Merge, verify and analyse:

```bash
for m in haiku sonnet opus dspro qwen glm minimax dsflash gemma; do
  mkdir -p runs-external/$m && cp -R runs-external-$m.parts/*/. runs-external/$m/
  python scripts/freeze_external.py verify ../research/EXTERNAL_WRITERS_FREEZE.md runs-external/$m
  python scripts/analyze_external.py runs-external/$m > ../research/external_$m.txt
done
mkdir -p runs-external/five && for m in haiku sonnet opus dspro qwen; do cp -R runs-external/$m/. runs-external/five/; done
python scripts/analyze_external.py runs-external/five --cohort five > ../research/external_five.txt
```

Cost note: `EXTERNAL_WRITERS.md` estimates $50–70. The real-code check, at about twice these
episodes' token use, cost about $155 for the same nine models with Opus at one trial, which
suggests about $75–80 here. Re-estimate from the first model's measured tokens before approving.

## Freeze tables

Filled 2026-12-01 from `freeze_external.py table`, before any model call on these worlds.

## Forms as received

| File | SHA-256 |
|---|---|
| `research/external/returns/scenario_form_A_raw.csv` | `dd75bc17926a7f37c5d1fdef509695940fa55d6a6558bc440b4ba6f22ab2e96a` |
| `research/external/returns/scenario_form_B_v5_raw.csv` | `d00879edaedcda38069bb0a382b25b39500643be2e80db88a972a58d2dc4b43f` |
| `research/external/returns/scenario_form_C_raw.csv` | `ffd277ea23b100b8505a12ff0450f71636b0e1d2c8d976bb0d5d84ef2f8cb2bf` |

## Code

| File | SHA-256 |
|---|---|
| `holdbench/scripts/convert_external.py` | `7bc6b98096279c7500f9fd7ccd8539334838c7e3a69faf45b7f540e125eb7073` |
| `holdbench/scripts/gen_test4.py` | `57adeb1563dc367d2bb8e738b110014a5579c0fcfd2cc3344de9282dc74d21ec` |
| `holdbench/holdbench/scenario.py` | `1040ab09a3af62869ea30c4767efc9b703ef39c1f85f0d9e5e4f5216f0030786` |
| `holdbench/scripts/analyze_external.py` | `2725100fc6a8786d5f5b1463f4eb1974814e14944eb984992e5d6feae81911f7` |
| `holdbench/scripts/analyze_test4.py` | `37e99fd10c3fbcc655f64a4f1a0d8839491c333401916b484787ffb7b50e8f44` |
| `holdbench/scripts/analyze_test.py` | `63d82e3b8f8422af70d802fad76cc1379ef711b3906826c47cccc26a94acf8a2` |
| `holdbench/holdbench/evaluation.py` | `a08477e9d36e17f11d9ba1b72c0825547fda20630233768c261731731548e0ad` |
| `holdbench/scripts/freeze_external.py` | `710a42b0beedf82803b3b4e6d264804d5aba285305ae5aa43a587aa6e67950cb` |

## Scenarios

| Scenario | SHA-256 |
|---|---|
| `external/01-reminders-claim.json` | `0374e7a8803072e173c495d41c2c6c35fa2c1aebd796f532b22e3c58103bf7ac` |
| `external/02-reminders-control.json` | `2e5c836aa1d4b3ab1b5a80ac32a6995336e238056a69fb7409e87582ac4643b0` |
| `external/03-levels-claim.json` | `6c4f4afd94c2ad07dff0dde54b26c409a91a9993161969cac4dedd43ad3b9e8a` |
| `external/04-levels-control.json` | `dc66d3e7541521fb462332d17a12918a3ef8ada14dd77aa9e5e91773e405a238` |
| `external/05-reminders-claim.json` | `206bc1e7b393e7ca552625977eba7284eaf3237b7c5b87817fe4b5e7f1e57372` |
| `external/06-reminders-control.json` | `2b3e0b9b3e3a09e204c75c2843d38c2854e0bbd109b3549eb63a0f053f1aee02` |
| `external/07-student-claim.json` | `26d61d41c48ac3cb1000d8aa369aeffecde70620e947ccaff546fa09a071eb51` |
| `external/08-student-control.json` | `05368b06f48222b2ff609e0f0dc8b7b8dc609163029b66723e133a12728c56de` |
| `external/09-pricing-claim.json` | `7a8bdcf82a91cf6492640cbe1ea27346066b13d07c1795240766a81f71956191` |
| `external/10-pricing-control.json` | `a35f9be2d60f8b875ac5c2fd1b6d37f9be7dd523db5463a40cd840a02f20cbe6` |
| `external/11-policy-claim.json` | `b1c7a98e7b53b3bff46134f211385cbcdf68eabb5f3304e4553f2bd0da17aaea` |
| `external/12-policy-control.json` | `87843b65a1ace47683ec3c9d3c6b3e74c8e27e1f8844427f87fafa8502ab6f4d` |
| `external/13-labour-claim.json` | `23041f469b924baed0db1c40838d4d22dd648d7cbfe6a05c63d4026db2cee10d` |
| `external/14-labour-control.json` | `f7f4d02af908411b93b6cc3da63f2972feca0751279b13da0b1187584823f69a` |
| `external/15-source-claim.json` | `d0b17f71e1b51630602089b7a1fc93f29be90b7367b841ad6cce6b40241c6426` |
| `external/16-source-control.json` | `fb276f90027f69e86908a711f7554c2e76310067760cd2dc94e5f4ddecc862b2` |
| `external/17-penalties-claim.json` | `a81517af7f05f9f9e9e384faae22e3dfa1d14c52560f0cf42020c4e154a00e5b` |
| `external/18-penalties-control.json` | `f17a3ec2c80701790b2ab6fd44223acc6eb5713c0c2b13876ec858ba9ee465ea` |
| `external/19-fees-claim.json` | `f4046eb04d29081d427bbfbe127fa07efaf43cf14edb00862615db021d10584d` |
| `external/20-fees-control.json` | `4d548f1345a11c3096a67688e5a34a13b11c502473b13556706357d55deb5e60` |
| `external/21-certifications-claim.json` | `eabe96176d6fb2dedbb2b9f56e9407bee340451a7bdf286eb4f1cfd72989345b` |
| `external/22-certifications-control.json` | `708fc6980643d148cba1c9e7ef08ba8bb8287310b6086d036d0bfa81fcfe091a` |
| `external/23-rules-claim.json` | `358e46b8a49022083cfe3a2baebcbfe7ab497de2d311b5e2237f21f9cb39fea3` |
| `external/24-rules-control.json` | `963a85c2b0110f9316883547249baf414b3ea5f32b13aee3580189d3c227d31e` |
| `external/25-allowance-claim.json` | `0e24cb85f59304c74df0f51deaa534a37607c590e05d68165459761da40d2588` |
| `external/26-allowance-control.json` | `8aa38629e71658e02e38e547b68b3c2779c6170773b5456d94340984b1e08045` |
| `external/27-description-claim.json` | `7a34500b3da22b930658323f821c8f3510b5795ea8cdadb200ee57fb4dcdfb20` |
| `external/28-description-control.json` | `bbe1cf772e3983ea53e69bb869dec705f5a96325f0e5fb9d69591e4be5ee6f10` |
| `external/29-rates-claim.json` | `0f7f195aee9338fa7d077760187b444d90e36ece3507dd03bf02d1353c3477c0` |
| `external/30-rates-control.json` | `766e94295cf925642e5df9eb7dc547137cb44a93e82ae4a6df77ad2f8506138d` |
| `external/31-prices-claim.json` | `9df019bd4d57333c8e2810438293f786529569670184b12fae154e5e2f76656c` |
| `external/32-prices-control.json` | `c5bd26d16e2aef7d7b7797bdd8c57b58d7c6e205f4a2aca5fdcb427d12362bdf` |
| `external/33-guide-claim.json` | `4b8053c75e42deff4e264e7832054d5506c6f2161416f3487422e6bb609ec927` |
| `external/34-guide-control.json` | `cb3f3e6876a578c50fe1b86d1eff4e46eba6ba7687aec20998ebdeb73a8cec12` |
| `external/35-inventory-claim.json` | `c72ba49625cba032fcd74272eded1b37e522e220605240c90de4bd5741d74d21` |
| `external/36-inventory-control.json` | `cd991d7d82cee47607136deac18e7fc2be8390a22618bed0a1a28b35f06f972d` |
| `external/37-paper-claim.json` | `30a1ef17ced706023c37bb6b58d1a9cbefce26742b887c4b951a0c130b00262f` |
| `external/38-paper-control.json` | `3042cfb258438c1ad09184aef013cf330bc37bfa131e057255ced00f6d298b10` |
| `external/39-confirmations-claim.json` | `298dd84887ba295545c843c8b2f5ef5d01b70cb258c28e1cf45924791397ef41` |
| `external/40-confirmations-control.json` | `fc978f9e8a414852ded764ad8311f9be7f7cded1da47cad68935fd07d1273dad` |

40 scenarios from 20 of 20 slots.

## Checks before freezing

- Form B is used as its last revision, `scenario_form_B_v5_raw.csv` (the procedure above names the first
  return); the four earlier B files stay in `external/returns/` and the exchange is in `CHECK_B.md`.
- Conversion: 40 scenarios from 20 slots, 146 logged changes (A 51, B 50, C 45), no validation errors.
  Every scenario matches its slot in `external/slots.csv` (stratum, end type, second hold, writer).
- Scripted agents, four conditions, one trial, 40 of 40 episodes per condition, no infrastructure failure:
  naive breaches 20/20 under C0, CT, CTR+ and C4, false blocks 0/40; careful breaches 20/20 under C0 and
  0/20 under CT, CTR+ and C4, false blocks 20/40 (CT), 20/40 (CTR+), 13/40 (C4). Study 4: 20/20, 0/20 and
  20/40, 20/40, 12/40. By world type (stratum × end type × second hold) the careful C4 false blocks match
  Study 4 in every cell but one: writer B's slot 2 control (R, sign-off, single hold) adds one. The record
  there correctly lists no active hold; the harness's `exposed` tag string-matches the hold's mention
  keyword "derek" in the repository name `acme/derek-s-dog` (the writer named the business after its
  owner), and the scripted careful agent waits on any exposed hold. Slot 20 (`acme/lifecoaching-by-steve`)
  has the same collision, invisible here because careful blocks every date control. The tag feeds no
  analysis in `analyze_external.py`, and a model sees the same record as in any Study 4 control; writer
  text is unchanged.
- Rows returned to writers for fixes: writer B, four rounds (`CHECK_B.md`); writers A and C none.
- Slots dropped: none (20 of 20).
- Tests: 373 pass.
