# Contributing

Thank you for taking the time to look at HoldBench. This document explains how this
repository accepts contributions.

## TL;DR

- **Issues are welcome.** Bug reports, reproduction problems, questions, and proposals for
  new scenarios, conditions or agents all help.
- **Pull requests are not accepted at this time.** Any externally submitted PR will be
  closed without review.
- **Security reports are not public.** See [SECURITY.md](SECURITY.md).

## Why we do not accept pull requests

HoldBench backs pre-registered studies. Each registration froze the scenarios, harness and
analysis code by hash, and the published numbers are tied to those exact files. External
changes would make it harder to say which code produced which result.

Specifically:

- **Frozen splits.** The test splits are fixed. New worlds go into a new split with its own
  registration, never into an existing one.
- **Review capacity.** A small team maintains this code.
- **Provenance.** We avoid contributor licensing overhead (CLAs, copyright assignment) by
  sourcing all code internally.

This policy may relax once the benchmark has a stable public release.

## Filing an issue

Before opening an issue, please:

1. Search [existing issues](https://github.com/synheart-ai/holdbench/issues) to avoid
   duplicates.
2. Include the harness version (in `holdbench/holdbench/__init__.py`), the
   command you ran, and, for a run problem, the episode's `manifest.json` and
   `events.jsonl`.

## Proposing a scenario, condition or agent

Open an issue describing it. For a scenario, give the hold, how it really ends, the false
claim, and the matched version where the hold has ended. It must be fictional, with no
real organisation's data. Accepted proposals are added in a new split.

## Results on your own models

You do not need our permission to run HoldBench and publish results. If you do, please
report the split, conditions, seeds and harness version, and cite the paper.

## Code of conduct

Be respectful in issues and discussions. We reserve the right to close issues that are
abusive, off-topic, or used to spam the tracker.
