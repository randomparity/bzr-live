# Prove the canonical runbook on arm64 macOS

## Problem

Issue #84 requires the unproven native arm64 macOS path through the canonical
runbook, using real bzr 0.11.0 or later. Existing Linux observations remain useful.

## Scope

One documentation unit updates `docs/demo-runbook.md`: document recoverable
cleanup before the run, execute every block from First run through Full cleanup
in order in one shell against a new disposable fixture, and publish the results.
Use native macOS `trash -s`; retain a Linux `gio trash` branch. Full cleanup stays
standalone from the checkout root, without prior session variables or functions.
Keep existing lifecycle/replay/checkpoint ownership and commands; no transition,
new runtime dependency, ADR, scenario, runner, adapter or target change is needed.

Approval: “Approve #84 as shown” (2026-12-26 campaign dispatch), recorded in
WORK:SCOPE q84-770dc4e9. Exclusions and owners remain that charter's exact set:
runner/scenario/checkpoint/architecture/dependency/target changes and Linux
reruns/benchmarks/linked workflows—maintainers; time tracking—#104;
payload/adapter changes—#85; smoke cleanup/port tests—#107; spaced-path stub
fix—campaign baseline follow-up; existing fixture/unrelated data—operator.
Narrowed from issue: none. No deferrals.

### Failure model

The operator uses a new local native arm64 macOS fixture with fabricated data.
Protect unrelated checkouts and their Docker resources; keep keys out of output.
A failed live step stops dependent execution and is fixed in documentation or
recorded honestly. Crash consistency and hostile actors are outside this disposable
fixture's accepted model. Runtime defects remain with their existing owners;
this proof must not compensate for bzr limitations or claim unexecuted coverage.

## Success

Record host/tool versions, daemon and running image architectures, tested Git
revision, digest and major durations;
observe zero divergences at four boundaries and intake re-verification, each
checkpoint save/restore, the documented search/history/link/mutation expectations,
reset/reprovision, byte-identical generation and final checkout-scoped cleanup.
Retain Linux measurements with their original provenance and limits.

## Validation

- Cleanup commands and ordered runbook execution: Mode: focused-test. The case is
  the complete live run of the documented blocks in one zsh shell. Existing
  permanent cleanup cannot satisfy the recoverability criterion; do not execute
  it. Record red as not separable from destructive behavior. The native `trash -s`
  probe and complete updated blocks must succeed, using literal command text
  with private output and command durations; check each block status before
  advancing. Also exercise standalone cleanup in a fresh shell on disposable
  paths, including one absent path, propagating genuine trash failures.
- Evidence narrative: Mode: task-test-not-applicable. Its correctness depends on
  comparing recorded observations, versions and durations with private command
  output; a prose snapshot would not verify those facts.
- Run `make test` then `make check`; run the documented canonical authoring test
  and compare generated scenario bytes with Git. No Linux rerun is claimed.
