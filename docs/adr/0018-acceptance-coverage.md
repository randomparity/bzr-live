# 0018. Require reviewed coverage for acceptance runs

## Status

Accepted (2026-12-26)

## Context

An exploratory verification can succeed while reporting an unverifiable claim.
Issue #165 needs evidence that the smoke and canonical fixtures still exercise
the reviewed checks, including after smoke checkpoint restoration.

## Decision

`verify --acceptance` requires a completed report at a reviewed scenario digest
and boundary. Its executed count must meet the floor and both finding counts
must be zero. Retain ordinary verification and [ADR 0015](0015-unreadable-declared-value-fails-the-run.md) refusals.

## Consequences

Adding checks can pass without changing a floor. Changing scenario content
requires reviewing its digest alongside the counts. Equal totals cannot prove
bug membership (#166).

## Considered & rejected

- **Keep today's exit status.** verified: `src/bzr_live/verify/runner.py` at
  f72d0f8 bases a completed run's status on divergences alone.
- **Fail exploratory runs too.** verified: #165 explicitly preserves their behavior.
- **Parse human summaries in each caller.** judgment: duplicating the policy in
  shell and runbook commands would make it too easy for them to disagree.
