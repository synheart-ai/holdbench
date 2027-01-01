# Security Policy

## Reporting a vulnerability

**Please do not report security vulnerabilities through public GitHub issues,
discussions, or pull requests.**

Use one of the private channels instead:

1. **GitHub Security Advisory (preferred).**
   [Open a private advisory](https://github.com/synheart-ai/holdbench/security/advisories/new).
   This creates a private thread visible only to you and the Synheart maintainers.

2. **Email.** Send details to `security@synheart.ai`.

Please include a description of the issue and its impact, steps to reproduce, the affected
version, and your contact information.

## What to expect

- We aim to acknowledge new reports within **3 business days**.
- We will keep you informed as we investigate and fix it.
- We will coordinate disclosure with you, and credit you in the release notes unless you
  prefer to remain anonymous.

## Scope

HoldBench runs agents against a simulated repository with no shell and no network access
from the agent's tools. The parts that touch the outside world are the model adapters,
which read API keys from the environment. Reports about key handling, or about a scenario
file that can make the harness read or write outside its run directory, are in scope.

Issues in dependencies (the Anthropic SDK, httpx) should be reported upstream.
